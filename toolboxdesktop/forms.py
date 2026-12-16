"""The tool window: review files, set options, then run with progress in the same window."""
from pathlib import Path
from fnmatch import fnmatch

from PySide6.QtCore import Qt, QTimer, QRectF, QSize, Signal
from PySide6.QtGui import QImageReader, QPixmap, QPainter, QPainterPath
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLayout, QLineEdit, QComboBox, QMessageBox,
                               QScrollArea, QWidget, QFrame, QStackedWidget, QButtonGroup)
from toolboxcli.data.catalog import find_tool
from toolboxcli.core.runners import RUNNERS, Step, Progress, Log, Done
from toolboxcli.core.platform import OUTPUT_ROOT, unique_path
from .common import (label, button, error, configure_dialog, ElidedLabel, JobPanel, title_case, SelectBox,
                     open_file, open_files, open_folder, show_toast, main_window)
from .catalog import action_label, running_label
from .cards import icon_chip, tone_pill, sharp_pixmap
from .icons import icon
from .style import TONES, palette
from . import motion

PATH_KINDS = ("file", "files", "folder")
PRESETS = {
    ("compress_images", "target_kb"): ("50", "100", "200", "500"),
    ("resize_pdf", "target_kb"): ("200", "500", "1000", "2000"),
    ("pdf_to_jpg", "dpi"): ("150", "200", "300"),
}
# Report-style tools keep their window open so the results can be read.
KEEP_OPEN = {"find_duplicates"}
MAX_CHIPS = 60


def readable_size(size):
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:,.0f} {unit}" if unit in ("B", "KB") else f"{size:,.2f} {unit}"
        size /= 1024


def thumbnail(path, width=44, height=None, radius=11):
    """A fast, rounded preview cropped to fill; JPEG decoding is scaled down while reading."""
    height = height or width
    w, h = width * 2, height * 2
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    source = reader.size()
    if source.isValid():
        reader.setScaledSize(source.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding))
    image = reader.read()
    if image.isNull():
        return None
    image = image.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    image = image.copy((image.width() - w) // 2, (image.height() - h) // 2, w, h)
    pix = QPixmap(w, h)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, w, h), radius * 2, radius * 2)
    painter.setClipPath(clip)
    painter.drawImage(0, 0, image)
    painter.end()
    pix.setDevicePixelRatio(2)
    return pix


class FileTile(QFrame):
    """One selected file: a large preview with its name and size underneath."""
    WIDTH, PREVIEW_HEIGHT = 168, 118

    def __init__(self, path, tone, on_remove=None):
        super().__init__()
        self.path = Path(path)
        self.setObjectName("fileChip")
        self.setFixedWidth(self.WIDTH)
        self.setToolTip(str(self.path))
        column = QVBoxLayout(self)
        column.setContentsMargins(8, 8, 8, 10)
        column.setSpacing(6)
        inner = self.WIDTH - 16
        self.thumb = label("", "iconChip")
        self.thumb.setFixedSize(inner, self.PREVIEW_HEIGHT)
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb.setProperty("tone", tone)
        kind = "folder" if self.path.is_dir() else ("file" if self.path.suffix.lower() == ".pdf" else "image")
        self.thumb.setPixmap(sharp_pixmap(icon(kind, 72, palette()[tone], 2.2), 36))
        column.addWidget(self.thumb)
        name = ElidedLabel(self.path.name or str(self.path))
        name.setObjectName("fieldLabel")
        name.setContentsMargins(4, 2, 4, 0)
        column.addWidget(name)
        if self.path.is_dir():
            meta = str(self.path.parent)
        else:
            try:
                meta = f"{readable_size(self.path.stat().st_size)}  ·  {self.path.suffix.lstrip('.').upper()}"
            except OSError:
                meta = self.path.suffix.lstrip(".").upper()
        detail = ElidedLabel(meta)
        detail.setObjectName("muted")
        detail.setContentsMargins(4, 0, 4, 0)
        column.addWidget(detail)
        self.remove_button = None
        if on_remove:
            # Floats over the preview's top-right corner.
            remove = button("✕", lambda: on_remove(str(self.path)))
            remove.setParent(self)
            remove.setObjectName("tileRemove")
            remove.setFixedSize(28, 28)
            remove.setToolTip("Remove From List")
            remove.move(self.WIDTH - 8 - 28 - 6, 8 + 6)
            remove.raise_()
            self.remove_button = remove

    def load_thumbnail(self):
        pix = thumbnail(self.path, self.thumb.width(), self.thumb.height(), 10)
        if pix is not None:
            self.thumb.setPixmap(pix)
            self.thumb.setStyleSheet("background: transparent;")


class DropArea(QFrame):
    """A dashed area that opens the file picker when clicked; drops are handled by the tool window."""
    clicked = Signal()

    def __init__(self, name):
        super().__init__()
        self.setObjectName(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # Reachable with Tab, but not focused (and outlined) as soon as the window opens.
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setProperty("dragging", False)

    def set_dragging(self, active):
        self.setProperty("dragging", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit()
            event.accept()
        else:
            super().keyPressEvent(event)


class AddTile(DropArea):
    """Sits after the selected files: click it, or drop onto the window, to add or change files."""
    def __init__(self, text, tone, height):
        super().__init__("addTile")
        self.setFixedSize(FileTile.WIDTH, height)
        self.setAccessibleName(text)
        column = QVBoxLayout(self)
        column.setContentsMargins(10, 10, 10, 10)
        column.setSpacing(6)
        column.addStretch()
        mark = icon_chip("plus", tone, 44, 22)
        column.addWidget(mark, 0, Qt.AlignmentFlag.AlignHCenter)
        title = label(text, "fieldLabel")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(title)
        hint = label("Click or drop here", "muted")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(hint)
        column.addStretch()
        for child in (mark, title, hint):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


class FileGrid(QWidget):
    """Lays file tiles out in as many columns as the width allows."""
    SPACING = 12

    def __init__(self):
        super().__init__()
        self.setObjectName("transparent")
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(self.SPACING)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        # The grid must not pin its widest arrangement as a minimum, or columns never shrink.
        self.grid.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.tiles = []
        self.footer = None
        self.columns = 0

    def set_tiles(self, tiles, footer=None):
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.tiles, self.footer = list(tiles), footer
        self.columns = 0
        self.reflow()

    def column_count(self):
        width = self.width() if self.width() > 0 else 4 * (FileTile.WIDTH + self.SPACING)
        return max(1, (width + self.SPACING) // (FileTile.WIDTH + self.SPACING))

    def reflow(self):
        columns = self.column_count()
        if columns == self.columns:
            return
        self.columns = columns
        for widget in self.tiles + ([self.footer] if self.footer else []):
            self.grid.removeWidget(widget)
        # A full row spreads its spare width evenly between tiles; a short list stays on the left.
        justify = len(self.tiles) >= columns
        cell = Qt.AlignmentFlag.AlignHCenter if justify else Qt.AlignmentFlag.AlignLeft
        for index, tile in enumerate(self.tiles):
            self.grid.addWidget(tile, index // columns, index % columns, cell)
            tile.show()
        for column in range(max(columns, self.grid.columnCount())):
            self.grid.setColumnStretch(column, 1 if justify and column < columns else 0)
        if not justify:
            self.grid.setColumnStretch(columns, 1)
        if self.footer:
            rows = (len(self.tiles) + columns - 1) // columns
            self.grid.addWidget(self.footer, rows, 0, 1, columns)
            self.footer.show()
        self.updateGeometry()

    def content_height(self):
        if not self.tiles:
            return 0
        columns = max(1, self.columns or self.column_count())
        rows = (len(self.tiles) + columns - 1) // columns
        height = rows * self.tiles[0].sizeHint().height() + (rows - 1) * self.SPACING
        if self.footer:
            height += self.SPACING + self.footer.sizeHint().height()
        return height

    def minimumSizeHint(self):
        return QSize(FileTile.WIDTH, self.content_height())

    def sizeHint(self):
        columns = max(1, self.columns or self.column_count())
        return QSize(columns * (FileTile.WIDTH + self.SPACING) - self.SPACING, self.content_height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.reflow()


class ToolForm(QDialog):
    def __init__(self, parent, tool, selected=None):
        super().__init__(parent)
        self.tool = find_tool(tool.key)
        self.desktop_tool = tool
        self.tone = TONES.get(tool.category, "blue")
        self.setWindowTitle(tool.label)
        configure_dialog(self, 860, 700, (600, 520))
        self.setAcceptDrops(True)
        self.paths = {}
        self.fields = {}
        self.result_folder = None
        self.chips = []
        self.pending_thumbnails = []
        self.summary = []
        self.path_spec = next((s for s in self.tool.inputs if s.kind in PATH_KINDS), None)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.pages = QStackedWidget()
        root.addWidget(self.pages)
        self.form_page = self.build_form_page(tool)
        self.job_page = self.build_job_page(tool)
        self.pages.addWidget(self.form_page)
        self.pages.addWidget(self.job_page)
        self.thumb_timer = QTimer(self)
        self.thumb_timer.setInterval(0)
        self.thumb_timer.timeout.connect(self.next_thumbnail)
        self.prefill(selected or [])
        self.refresh_files()
        self.rule.play()

    # ── Layout ────────────────────────────────────────────────────────
    def build_form_page(self, tool):
        page = QWidget()
        page.setObjectName("dialogPage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(18)
        header = QHBoxLayout()
        header.setSpacing(18)
        header.addWidget(icon_chip(tool.icon, self.tone, 60, 32), 0, Qt.AlignmentFlag.AlignTop)
        heading = QVBoxLayout()
        heading.setSpacing(4)
        heading.addWidget(label(tool.label, "title"))
        heading.addWidget(label(tool.description, "subtitle", True))
        heading.addSpacing(4)
        self.rule = motion.ColorRule(72, 4)
        heading.addWidget(self.rule, 0, Qt.AlignmentFlag.AlignLeft)
        header.addLayout(heading, 1)
        layout.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("transparent")
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(0, 0, 6, 0)
        self.body.setSpacing(16)
        scroll.setWidget(body)
        if self.path_spec:
            self.body.addWidget(self.build_files_card())
        options = [s for s in self.tool.inputs if s.kind not in PATH_KINDS]
        if options:
            self.body.addWidget(self.build_options_card(options))
        self.body.addStretch()
        layout.addWidget(scroll, 1)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        output = main_window(self.parent())
        destination = getattr(output, "output_root", "") if output is not None else ""
        note = ElidedLabel(f"New files are saved to  {destination}" if destination else "Results are saved as new files in your output folder.")
        note.setObjectName("muted")
        note.setToolTip(str(destination))
        footer.addWidget(note, 1)
        cancel = button("Cancel", self.reject)
        cancel.setObjectName("quiet")
        cancel.setFixedHeight(44)
        footer.addWidget(cancel)
        self.run_button = button(action_label(self.tool.key), self.start)
        self.run_button.setObjectName("hero")
        self.run_button.setMinimumHeight(48)
        self.run_button.setMinimumWidth(240)
        self.run_button.setDefault(True)
        footer.addWidget(self.run_button)
        layout.addLayout(footer)
        return page

    def build_files_card(self):
        spec = self.path_spec
        card = QFrame()
        card.setObjectName("panel")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)
        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(label("Your folder" if spec.kind == "folder" else "Your files", "section"))
        self.count_pill = tone_pill("", self.tone)
        self.count_pill.setFixedHeight(22)
        top.addWidget(self.count_pill)
        top.addStretch()
        layout.addLayout(top)
        layout.addWidget(label(title_case(spec.prompt), "muted", True))
        noun = self.file_noun()
        self.empty = DropArea("emptyFiles")
        self.empty.setAccessibleName(f"Choose {noun}")
        self.empty.clicked.connect(lambda: self.pick(spec))
        empty_layout = QVBoxLayout(self.empty)
        empty_layout.setContentsMargins(20, 22, 20, 22)
        empty_layout.setSpacing(10)
        hero = motion.HeroGraphic(72)
        self.empty_graphic = hero
        empty_layout.addWidget(hero, 0, Qt.AlignmentFlag.AlignHCenter)
        hint = label(f"Drop {'a folder' if spec.kind == 'folder' else 'your ' + noun.lower()} here, "
                     "or click to choose from your Desktop.", "muted", True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(hint)
        for child in (hero, hint):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.choose_button = button(f"Choose {noun}", lambda: self.pick(spec), True)
        self.choose_button.setMinimumWidth(180)
        empty_layout.addWidget(self.choose_button, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.empty)
        self.add_tile = None
        self.chip_box = FileGrid()
        layout.addWidget(self.chip_box)
        if self.tool.key == "rename_by_date":
            layout.addWidget(label("This tool renames the original images in the selected folder and its subfolders.", "muted", True))
        return card

    def build_options_card(self, options):
        card = QFrame()
        card.setObjectName("panel")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(10)
        layout.addWidget(label("Options", "section"))
        for spec in options:
            layout.addSpacing(4)
            layout.addWidget(label(spec.prompt, "fieldLabel", True))
            if spec.kind == "choice":
                field = SelectBox()
                for choice in spec.choices:
                    field.addItem(title_case(choice), choice)
                field.setMinimumHeight(42)
                layout.addWidget(field)
            else:
                field = QLineEdit(spec.default)
                field.setMinimumHeight(42)
                if spec.kind == "password":
                    field.setEchoMode(QLineEdit.EchoMode.Password)
                    field.setPlaceholderText("Type the password")
                layout.addWidget(field)
                presets = PRESETS.get((self.tool.key, spec.name))
                if presets:
                    layout.addLayout(self.preset_row(field, presets, "DPI" if spec.name == "dpi" else "KB"))
            self.fields[spec.name] = field
        return card

    def preset_row(self, field, presets, unit):
        row = QHBoxLayout()
        row.setSpacing(8)
        group = QButtonGroup(self)
        group.setExclusive(True)
        chips = []
        for value in presets:
            shown = f"{int(value) // 1000} MB" if unit == "KB" and int(value) >= 1000 else f"{value} {unit}"
            chip = button(shown, lambda checked=False, v=value: field.setText(v))
            chip.setObjectName("chip")
            chip.setCheckable(True)
            chip.setFixedHeight(30)
            chip.setProperty("value", value)
            group.addButton(chip)
            chips.append(chip)
            row.addWidget(chip)
        row.addStretch()

        def sync(text):
            for chip in chips:
                chip.setChecked(chip.property("value") == text.strip())
        field.textChanged.connect(sync)
        sync(field.text())
        return row

    def build_job_page(self, tool):
        page = QWidget()
        page.setObjectName("dialogPage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(12)
        self.job_panel = JobPanel(running_label(self.tool.key), glyph=tool.icon)
        self.job_panel.auto_close = self.tool.key not in KEEP_OPEN
        self.job_panel.succeeded.connect(self.job_succeeded)
        self.job_panel.failed.connect(self.job_failed)
        layout.addWidget(self.job_panel, 1)
        self.after_row = QWidget()
        self.after_row.setObjectName("transparent")
        after = QHBoxLayout(self.after_row)
        after.setContentsMargins(0, 0, 0, 0)
        after.addStretch()
        self.back_button = button("Try again", self.back_to_form)
        after.addWidget(self.back_button)
        self.done_button = button("Close", self.accept, True)
        self.done_button.setMinimumWidth(140)
        after.addWidget(self.done_button)
        after.addStretch()
        self.after_row.hide()
        layout.addWidget(self.after_row)
        return page

    # ── Files ─────────────────────────────────────────────────────────
    def patterns(self, spec):
        return [pattern for _, extensions in spec.filetypes for pattern in extensions.split()]

    def accepts(self, spec, path):
        path = Path(path)
        if spec.kind == "folder":
            return path.is_dir()
        patterns = self.patterns(spec)
        return path.is_file() and (not patterns or any(fnmatch(path.name.lower(), p.lower()) for p in patterns))

    def prefill(self, selected):
        candidates = [str(p) for p in selected]
        for spec in self.tool.inputs:
            if spec.kind == "folder" and len(candidates) == 1 and Path(candidates[0]).is_dir():
                self.set_path(spec, candidates[0])
            elif spec.kind in ("file", "files") and candidates and all(self.accepts(spec, p) for p in candidates):
                if spec.kind == "files" or len(candidates) == 1:
                    self.set_path(spec, candidates if spec.kind == "files" else candidates[0])

    def set_path(self, spec, value):
        if value:
            self.paths[spec.name] = value
        else:
            self.paths.pop(spec.name, None)

    def selected_list(self):
        if not self.path_spec:
            return []
        value = self.paths.get(self.path_spec.name)
        if not value:
            return []
        return list(value) if isinstance(value, list) else [value]

    def file_noun(self):
        spec = self.path_spec
        if spec.kind == "folder":
            return "Folder"
        pdf = "pdf" in spec.prompt.lower()
        return ("PDFs" if pdf else "Images") if spec.kind == "files" else ("PDF" if pdf else "Image")

    def pick(self, spec, add=False):
        filters = ";;".join(f"{name} ({extensions})" for name, extensions in spec.filetypes)
        if spec.kind == "folder":
            value = open_folder(self, spec.prompt)
        elif spec.kind == "files":
            value = open_files(self, spec.prompt, filters)
        else:
            value = open_file(self, spec.prompt, filters)
        if value:
            if add and spec.kind == "files":
                value = list(dict.fromkeys(self.selected_list() + [str(Path(p).resolve()) for p in value]))
            self.set_path(spec, value)
            self.refresh_files(animate=True)

    def remove_path(self, path):
        spec = self.path_spec
        remaining = [p for p in self.selected_list() if p != path]
        self.set_path(spec, remaining if spec.kind == "files" else None)
        self.refresh_files()

    def refresh_files(self, animate=False):
        spec = self.path_spec
        paths = self.selected_list()
        count = len(paths)
        self.run_button.setText(title_case(action_label(self.tool.key, count or 2)))
        if not spec:
            return
        self.thumb_timer.stop()
        self.pending_thumbnails = []
        self.chips = []
        noun = "folder" if spec.kind == "folder" else ("PDF" if "pdf" in spec.prompt.lower() else "image")
        self.count_pill.setText(f"{count} {noun.upper()}{'S' if count != 1 else ''}" if count else "NONE YET")
        self.empty.setVisible(count == 0)
        self.chip_box.setVisible(count > 0)
        for path in paths[:MAX_CHIPS]:
            chip = FileTile(path, self.tone, self.remove_path if spec.kind == "files" and count > 1 else None)
            self.chips.append(chip)
            if Path(path).is_file() and Path(path).suffix.lower() != ".pdf":
                self.pending_thumbnails.append(chip)
        more = label(f"And {count - MAX_CHIPS} more files", "muted") if count > MAX_CHIPS else None
        self.add_tile = None
        tiles = list(self.chips)
        if count:
            adding = spec.kind == "files"
            height = self.chips[0].sizeHint().height()
            self.add_tile = AddTile(f"Add More {self.file_noun()}" if adding else f"Change {self.file_noun()}", self.tone, height)
            self.add_tile.clicked.connect(lambda: self.pick(spec, add=adding))
            tiles.append(self.add_tile)
        self.chip_box.set_tiles(tiles, more)
        if animate:
            motion.stagger(self.chips, step=35, duration=260)
        if self.pending_thumbnails:
            self.thumb_timer.start()

    def next_thumbnail(self):
        if not self.pending_thumbnails:
            self.thumb_timer.stop()
            return
        chip = self.pending_thumbnails.pop(0)
        try:
            chip.load_thumbnail()
        except RuntimeError:
            pass

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if self.path_spec and self.pages.currentWidget() is self.form_page and urls and all(u.isLocalFile() for u in urls):
            event.acceptProposedAction()
            self.set_dragging(True)
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.set_dragging(False)
        event.accept()

    def set_dragging(self, active):
        if not self.path_spec:
            return
        self.empty.set_dragging(active)
        self.empty_graphic.set_dragging(active)
        if self.add_tile is not None:
            self.add_tile.set_dragging(active)

    def dropEvent(self, event):
        self.set_dragging(False)
        spec = self.path_spec
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        usable = [str(Path(p).resolve()) for p in paths if self.accepts(spec, p)]
        if not usable:
            error(self, "These files don't work with this tool. " + spec.prompt + ".")
            return
        if spec.kind == "files":
            value = list(dict.fromkeys(self.selected_list() + usable))
        else:
            value = usable[0]
        self.set_path(spec, value)
        self.refresh_files(animate=True)
        event.acceptProposedAction()

    # ── Running ───────────────────────────────────────────────────────
    def start(self):
        values = {}
        try:
            for spec in self.tool.inputs:
                if spec.kind in PATH_KINDS:
                    if not self.paths.get(spec.name):
                        raise ValueError(spec.prompt)
                    values[spec.name] = self.paths[spec.name]
                    continue
                field = self.fields[spec.name]
                values[spec.name] = field.currentData() if spec.kind == "choice" else field.text().strip()
                if spec.name in ("target_kb", "dpi"):
                    try:
                        n = int(values[spec.name])
                    except ValueError:
                        raise ValueError("Use a whole number, like 100.") from None
                    if n <= 0 or (spec.name == "dpi" and n > 600):
                        raise ValueError("Use a positive size and a DPI between 1 and 600.")
            if self.tool.key == "rename_by_date" and QMessageBox.question(
                self, "Rename Original Files?", "Rename images in this folder and all its subfolders?"
            ) != QMessageBox.StandardButton.Yes:
                return
        except ValueError as exc:
            error(self, exc)
            return
        owner = main_window(self.parent())
        output = owner.output_root if owner is not None else str(Path.home() / "Documents" / "Rahul's Toolbox")
        key = self.tool.key
        summary = self.summary
        summary.clear()

        def work(progress, message):
            token = OUTPUT_ROOT.set(Path(output))
            result = None
            try:
                if key == "resize_pdf":
                    from .operations import compress_pdf
                    folder = Path(output) / "Compressed PDF"
                    folder.mkdir(parents=True, exist_ok=True)
                    destination = unique_path(folder / Path(values["file"]).name)
                    path, before, after, reached = compress_pdf(values["file"], destination, values["target_kb"], progress)
                    message(f"{before / 1024:,.1f} KB → {after / 1024:,.1f} KB")
                    summary.append(f"{before / 1024:,.0f} KB → {after / 1024:,.0f} KB" + ("" if reached else " (smallest possible)"))
                    message("Target reached." if reached else "Saved the smallest result. This document could not reach the requested target.")
                    return folder
                for event in RUNNERS[key](**values):
                    if isinstance(event, Progress):
                        progress(event.done, event.total)
                    elif isinstance(event, (Step, Log)):
                        message(event.text)
                    elif isinstance(event, Done):
                        message(event.summary)
                        summary.append(event.summary)
                        result = event.folder
            finally:
                OUTPUT_ROOT.reset(token)
            return result

        self.after_row.hide()
        self.job_panel.title = running_label(key, len(self.selected_list()) or 1)
        self.pages.setCurrentWidget(self.job_page)
        motion.fade_in(self.job_panel, 240)
        self.job_panel.start(work)

    def record(self, status):
        owner = main_window(self.parent())
        if owner is not None:
            owner.record_job(self.windowTitle(), status)

    def job_succeeded(self, result):
        self.record("Completed")
        self.result_folder = result
        if self.tool.key in KEEP_OPEN:
            self.back_button.hide()
            self.done_button.setText("Done")
            self.after_row.show()
            motion.fade_in(self.after_row)
            return
        QTimer.singleShot(1700 if motion.enabled() else 500, self, self.finish)

    def finish(self):
        detail = self.summary[-1] if self.summary else ""
        show_toast(self, f"{self.desktop_tool.label} · Done", detail, self.result_folder)
        self.accept()

    def job_failed(self, message):
        self.record("Failed")
        self.back_button.show()
        self.done_button.setText("Close")
        self.after_row.show()
        motion.fade_in(self.after_row)

    def back_to_form(self):
        self.pages.setCurrentWidget(self.form_page)
        motion.fade_in(self.form_page, 220)

    def reject(self):
        if not self.job_panel.running():
            self.thumb_timer.stop()
            super().reject()

    def closeEvent(self, event):
        if self.job_panel.running():
            event.ignore()
        else:
            event.accept()
