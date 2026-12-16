from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QEvent, QTimer, QPropertyAnimation, QEasingCurve, QRect
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QFrame, QHBoxLayout,
    QVBoxLayout, QGridLayout, QLineEdit, QScrollArea, QStackedWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox, QLayout)
from .catalog import TOOLS
from .common import label, button, reveal, error, title_case, open_files, open_folder, SelectBox
from .icons import icon
from .icons import brand_icon
from .style import apply_theme, system_theme, font_family, palette
from .preferences import Preferences
from .intake import DropZone, selection_kind, recommended_keys
from .forms import ToolForm
from .pdf_editor import PdfEditor
from .duplicates import DuplicateDialog
from .cards import ToolCard, sharp_pixmap, tone_pill, set_tone, CARD_MIN_WIDTH
from .pdf_workspace import PdfWorkspace
from . import motion, sound, __version__

VERSION = __version__
MAX_COLUMNS = 5
GRID_SPACING = 14
KIND_STYLE = {"pdf": ("file", "red", "PDF WORKSPACE"), "images": ("image", "blue", "IMAGE WORKSPACE"),
              "folder": ("folder", "green", "FOLDER WORKSPACE"), "unsupported": ("alert", "yellow", "REVIEW YOUR SELECTION"),
              "none": ("upload", "blue", "START WITH A FILE")}


class MainWindow(QMainWindow):
    def __init__(self, settings_dir=None):
        super().__init__()
        self.settings = Preferences(settings_dir)
        self.theme_mode = self.settings.value("theme", "auto")
        self.motion_mode = self.settings.value("motion", "auto")
        if self.motion_mode not in ("auto", "full", "reduced"):
            self.motion_mode = "auto"
        motion.set_enabled(self.resolved_motion() == "full")
        sound.prepare(self.settings.folder.parent / "sounds", self.settings.value("sounds", True) is not False)
        self.active_theme = self.theme_mode if self.theme_mode != "auto" else system_theme(QApplication.instance())
        apply_theme(QApplication.instance(), self.active_theme)
        self.setWindowTitle("Rahul's Toolbox")
        self.setWindowIcon(brand_icon(64))
        self.resize(1280, 850)
        self.setMinimumSize(960, 640)
        self.card_widgets = []
        self.card_columns = 3
        self.output_root = self.settings.value("output", str(Path.home() / "Documents" / "Rahul's Toolbox"))
        Path(self.output_root).mkdir(parents=True, exist_ok=True)
        self.history = self.settings.value("history", [])
        self.favorites = set(self.settings.value("favorites", []))
        self.selected_paths = []
        self.category = "All tools"
        self.current_nav = None
        root = QWidget()
        self.root = root
        self.setCentralWidget(root)
        body = QHBoxLayout(root)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self.build_sidebar())
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self.build_dashboard()
        self.build_history()
        self.build_settings()
        self.toast = motion.Toast(root)
        self.refresh_brand()
        self.navigate("All tools")
        QApplication.instance().styleHints().colorSchemeChanged.connect(self.system_theme_changed)

    # ── Sidebar ──────────────────────────────────────────────────────
    def build_sidebar(self):
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(232)
        self.sidebar = sidebar
        nav = QVBoxLayout(sidebar)
        nav.setContentsMargins(16, 26, 16, 20)
        nav.setSpacing(2)
        self.brand_mark = label("")
        self.brand_mark.setFixedSize(48, 48)
        self.brand_mark.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.brand_mark.setContentsMargins(0, 0, 0, 0)
        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(8, 0, 0, 0)
        brand_row.addWidget(self.brand_mark)
        brand_row.addStretch()
        nav.addLayout(brand_row)
        nav.addSpacing(12)
        brand_title = label("Toolbox", "brand")
        brand_title.setContentsMargins(8, 0, 0, 0)
        brand_title.setFixedHeight(30)
        nav.addWidget(brand_title)
        byline = label("BY RAHUL SWARGAM", "eyebrow")
        byline.setContentsMargins(8, 0, 0, 0)
        byline.setFixedHeight(20)
        nav.addWidget(byline)
        nav.addSpacing(8)
        rule_row = QHBoxLayout()
        rule_row.setContentsMargins(8, 0, 0, 0)
        self.brand_rule = motion.ColorRule(56, 3)
        rule_row.addWidget(self.brand_rule)
        rule_row.addStretch()
        nav.addLayout(rule_row)
        nav.addSpacing(22)
        self.nav_indicator = QFrame(sidebar)
        self.nav_indicator.setObjectName("navIndicator")
        self.nav_indicator.hide()
        self.indicator_anim = QPropertyAnimation(self.nav_indicator, b"geometry", self)
        self.indicator_anim.setDuration(320)
        self.indicator_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.sidebar_section(nav, "WORKSPACE")
        self.nav_buttons = {}
        for name in ("All tools", "Favorites", "PDF Tools", "Image Tools", "File Management"):
            self.add_nav(nav, name)
        nav.addSpacing(18)
        self.sidebar_section(nav, "YOUR SPACE")
        for name in ("Recent activity", "Settings"):
            self.add_nav(nav, name)
        nav.addStretch(1)
        nav.addSpacing(24)
        for text, style, height in (("LOCAL BY DESIGN", "accentEyebrow", 20), ("Your Files Stay With You.", "muted", 24),
                                    (f"Desktop Edition  /  {VERSION}", "muted", 22)):
            item = label(text, style)
            item.setContentsMargins(8, 0, 0, 0)
            item.setFixedHeight(height)
            nav.addWidget(item)
        self.nav_indicator.lower()
        return sidebar

    def add_nav(self, layout, name):
        item = button(name, lambda checked=False, n=name: self.navigate(n))
        item.setObjectName("nav")
        item.setCheckable(True)
        item.setFixedHeight(40)
        layout.addWidget(item)
        self.nav_buttons[name] = item

    def sidebar_section(self, layout, text):
        heading = label(text, "eyebrow")
        heading.setContentsMargins(16, 0, 0, 0)
        heading.setFixedHeight(24)
        layout.addWidget(heading)

    def move_indicator(self, animate=True):
        target = self.nav_buttons.get(self.current_nav)
        if target is None or not target.isVisible():
            return
        rect = target.geometry()
        if animate and motion.enabled() and self.nav_indicator.isVisible():
            self.indicator_anim.stop()
            self.indicator_anim.setStartValue(self.nav_indicator.geometry())
            self.indicator_anim.setEndValue(rect)
            self.indicator_anim.start()
        else:
            self.indicator_anim.stop()
            self.nav_indicator.setGeometry(rect)
        self.nav_indicator.show()
        self.nav_indicator.lower()

    # ── Pages ────────────────────────────────────────────────────────
    def page(self):
        widget = QWidget()
        widget.setObjectName("page")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(32, 22, 28, 18)
        layout.setSpacing(16)
        self.stack.addWidget(widget)
        return widget, layout

    def build_dashboard(self):
        self.dashboard, layout = self.page()
        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(label("WORKSPACE  /  OVERVIEW", "eyebrow"))
        top.addStretch()
        self.theme_badge = label("", "badge")
        self.theme_badge.setFixedHeight(34)
        self.theme_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top.addWidget(self.theme_badge)
        output_button = button("Output folder  ↗", lambda: reveal(self.output_root))
        output_button.setFixedHeight(36)
        top.addWidget(output_button)
        layout.addLayout(top)
        heading = QVBoxLayout()
        heading.setSpacing(8)
        self.title = label("Your files. Your next move.", "title")
        heading.addWidget(self.title)
        self.title_rule = motion.ColorRule(88, 4)
        heading.addWidget(self.title_rule, 0, Qt.AlignmentFlag.AlignLeft)
        heading.addWidget(label(title_case("One considered workspace for documents, images and everything in between."), "subtitle", True))
        layout.addLayout(heading)

        self.dropzone = DropZone()
        self.dropzone.filesDropped.connect(self.ingest_paths)
        hero = QHBoxLayout(self.dropzone)
        hero.setContentsMargins(22, 16, 24, 16)
        hero.setSpacing(18)
        self.hero_graphic = motion.HeroGraphic(88)
        self.dropzone.draggingChanged.connect(self.hero_graphic.set_dragging)
        hero.addWidget(self.hero_graphic, 0, Qt.AlignmentFlag.AlignVCenter)
        content = QVBoxLayout()
        content.setSpacing(5)
        content.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.upload_eyebrow = label("START WITH A FILE", "accentEyebrow")
        self.upload_heading = label("Drop it here. Take it further.", "section", True)
        self.upload_detail = label("PDFs, images or a folder. We'll show you what you can do.", "muted", True)
        self.upload_text = QWidget()
        self.upload_text.setObjectName("transparent")
        text_layout = QVBoxLayout(self.upload_text)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(5)
        for widget in (self.upload_eyebrow, self.upload_heading, self.upload_detail):
            text_layout.addWidget(widget)
        content.addWidget(self.upload_text)
        actions = QVBoxLayout()
        actions.setSpacing(8)
        actions.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.choose_files_button = button("Choose files  +", self.choose_files, True)
        self.choose_folder_button = button("Choose folder", self.choose_folder)
        for action in (self.choose_files_button, self.choose_folder_button):
            action.setFixedSize(156, 40)
            actions.addWidget(action)
        self.clear_button = button("Clear selection", self.clear_selection)
        self.clear_button.setObjectName("quiet")
        self.clear_button.setFixedSize(156, 30)
        self.clear_button.hide()
        actions.addWidget(self.clear_button)
        hero.addLayout(content, 1)
        hero.addLayout(actions)
        layout.addWidget(self.dropzone)

        section = QHBoxLayout()
        section.setSpacing(12)
        self.tools_heading = label("The right tool, right here.", "section")
        section.addWidget(self.tools_heading)
        self.tool_count = tone_pill(f"{len(TOOLS)} TOOLS", "blue")
        self.tool_count.setFixedHeight(22)
        section.addWidget(self.tool_count)
        section.addStretch()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search Your Toolbox…")
        self.search.setFixedHeight(40)
        self.search.setMinimumWidth(190)
        self.search.setMaximumWidth(300)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.populate)
        section.addWidget(self.search)
        layout.addLayout(section)
        self.tools_scroll = QScrollArea()
        self.tools_scroll.setWidgetResizable(True)
        self.tools_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tools_scroll.viewport().installEventFilter(self)
        self.cards = QWidget()
        self.cards.setObjectName("transparent")
        self.grid = QGridLayout(self.cards)
        self.grid.setContentsMargins(2, 2, 12, 10)
        self.grid.setSpacing(GRID_SPACING)
        self.grid.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.tools_scroll.setWidget(self.cards)
        layout.addWidget(self.tools_scroll, 1)
        footer = QHBoxLayout()
        footer.addWidget(label("CHOOSE A FILE   /   PICK A TOOL   /   SAVE A COPY", "eyebrow"))
        footer.addStretch()
        footer.addWidget(label("No Cloud. No Uploads.", "muted"))
        layout.addLayout(footer)

    def choose_files(self):
        paths = open_files(self, "Choose files", "Documents & images (*.pdf *.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff *.gif);;All files (*.*)")
        if paths:
            self.ingest_paths(paths)

    def choose_folder(self):
        path = open_folder(self, "Choose a folder")
        if path:
            self.ingest_paths([path])

    def ingest_paths(self, paths):
        # Preserve merge/image order and avoid passing the same file twice.
        selected = list(dict.fromkeys(str(Path(p).resolve()) for p in paths))
        if not selected or any(not Path(p).exists() for p in selected):
            error(self, "Choose existing files or a folder on this computer.")
            return
        self.selected_paths = selected
        kind = selection_kind(selected)
        first = Path(selected[0])
        heading = first.name if len(selected) == 1 else f"{len(selected)} Files, Ready for Your Next Move."
        self.upload_heading.setText(self.upload_heading.fontMetrics().elidedText(heading, Qt.TextElideMode.ElideMiddle, max(180, self.dropzone.width()-320)))
        self.upload_heading.setToolTip("\n".join(selected))
        self.upload_eyebrow.setText(KIND_STYLE[kind][2])
        if kind == "folder":
            detail = "Find duplicate copies or organize image filenames in this folder."
        elif kind == "unsupported":
            detail = "Choose PDFs together, supported images together, or one folder to see compatible tools."
        else:
            size = sum(Path(p).stat().st_size for p in selected)
            noun = "PDF" if kind == "pdf" else "image"
            detail = f"{len(selected)} {noun}{'s' if len(selected) != 1 else ''}  ·  {size / 1024 / 1024:,.2f} MB  ·  Pick a tool below to continue."
        self.upload_detail.setText(detail)
        self.clear_button.show()
        self.set_dropzone_filled(True)
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.navigate("All tools")
        self.refresh_brand(animate=True)
        motion.fade_in(self.upload_text, 320)
        motion.fade_in(self.clear_button, 320, 120)

    def clear_selection(self):
        self.selected_paths = []
        self.upload_eyebrow.setText("START WITH A FILE")
        self.upload_heading.setText("Drop it here. Take it further.")
        self.upload_heading.setToolTip("")
        self.upload_detail.setText("PDFs, images or a folder. We'll show you what you can do.")
        self.clear_button.hide()
        self.set_dropzone_filled(False)
        self.refresh_brand(animate=True)
        motion.fade_in(self.upload_text, 260)
        self.populate()

    def set_dropzone_filled(self, filled):
        self.dropzone.setProperty("filled", filled)
        self.dropzone.style().unpolish(self.dropzone)
        self.dropzone.style().polish(self.dropzone)

    def visible_tools(self):
        query = self.search.text().lower().strip()
        relevant = recommended_keys(self.selected_paths) if self.selected_paths else None
        tools = [t for t in TOOLS if (self.category == "All tools" or t.category == self.category or
                (self.category == "Favorites" and t.key in self.favorites)) and
                (relevant is None or t.key in relevant) and query in (t.label + " " + t.description + " " + t.category).lower()]
        if self.selected_paths:
            priority = ["fill_pdf", "resize_pdf", "merge_pdf", "sign_pdf", "organize_pdf", "rotate_pdf", "remove_pages", "remove_duplicates", "find_duplicates"]
            tools.sort(key=lambda tool: priority.index(tool.key) if tool.key in priority else len(priority))
        return tools

    def populate(self, *_):
        while self.grid.count():
            child = self.grid.takeAt(0)
            if child.widget():
                child.widget().hide()
                child.widget().deleteLater()
        self.card_widgets = []
        tools = self.visible_tools()
        self.tools_heading.setText(title_case("Made for your selection." if self.selected_paths else "The right tool, right here."))
        self.tool_count.setText(f"{len(tools):02d} {'TOOLS' if len(tools) != 1 else 'TOOL'}")
        for index, tool in enumerate(tools):
            card = ToolCard(tool, tool.key in self.favorites, bool(self.selected_paths), self.open_tool, self.toggle_favorite)
            self.card_widgets.append(card)
            self.grid.addWidget(card, index // self.card_columns, index % self.card_columns)
        self.reflow_cards()
        motion.stagger(self.card_widgets, step=28, duration=300)
        if not tools:
            message = "No compatible tools for this selection. Choose PDFs, JPG/PNG images, or a folder." if self.selected_paths else "No tools found. Try another search or add some favorites."
            self.grid.addWidget(label(message, "muted", True), 0, 0, 1, MAX_COLUMNS)

    def eventFilter(self, watched, event):
        if hasattr(self, "tools_scroll") and watched is self.tools_scroll.viewport() and event.type() == QEvent.Type.Resize:
            self.reflow_cards()
        return super().eventFilter(watched, event)

    def reflow_cards(self):
        if not hasattr(self, "grid"):
            return
        width = self.tools_scroll.viewport().width() - 14
        columns = max(1, min(MAX_COLUMNS, (width + GRID_SPACING) // (CARD_MIN_WIDTH + GRID_SPACING)))
        if columns != self.card_columns:
            self.card_columns = columns
            for card in self.card_widgets:
                self.grid.removeWidget(card)
            for index, card in enumerate(self.card_widgets):
                self.grid.addWidget(card, index // columns, index % columns)
        for col in range(MAX_COLUMNS):
            self.grid.setColumnStretch(col, 1 if col < columns else 0)

    def toggle_favorite(self, key):
        self.favorites.symmetric_difference_update({key})
        self.settings.setValue("favorites", sorted(self.favorites))
        if self.category == "Favorites":
            position = self.tools_scroll.verticalScrollBar().value()
            self.populate()
            QTimer.singleShot(0, lambda: self.tools_scroll.verticalScrollBar().setValue(position))
        else:
            for card in self.card_widgets:
                if card.tool.key == key:
                    card.set_favorite(key in self.favorites)

    def create_tool_dialog(self, tool):
        if tool.key in ("fill_pdf", "sign_pdf"):
            return PdfWorkspace(self, tool, files=self.selected_paths)
        if tool.key == "remove_duplicates":
            return DuplicateDialog(self, folder=self.selected_paths[0] if selection_kind(self.selected_paths) == "folder" else None)
        if tool.key in ("merge_pdf", "rotate_pdf", "organize_pdf", "remove_pages"):
            return PdfEditor(self, tool, files=self.selected_paths)
        return ToolForm(self, tool, selected=self.selected_paths)

    def open_tool(self, tool):
        dialog = self.create_tool_dialog(tool)
        if isinstance(dialog, PdfWorkspace):
            dialog.showMaximized()
        dialog.exec()
        dialog.deleteLater()

    def show_toast(self, title, detail="", folder=None, tone="green"):
        self.toast.show_message(title_case(title), detail, folder, tone)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast.reposition()
            QTimer.singleShot(0, lambda: self.move_indicator(animate=False))

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, lambda: self.move_indicator(animate=False))
        self.brand_rule.play()
        self.title_rule.play()

    # ── Activity ─────────────────────────────────────────────────────
    def build_history(self):
        self.activity_page, layout = self.page()
        layout.addWidget(label("A little history.", "title"))
        rule = motion.ColorRule(88, 4)
        self.history_rule = rule
        layout.addWidget(rule, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(label(title_case("Your last 100 operations, kept on this device."), "subtitle"))
        self.activity = QTableWidget(0, 3)
        self.activity.setHorizontalHeaderLabels(["Tool", "Status", "Time"])
        self.activity.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.activity.verticalHeader().hide()
        self.activity.setShowGrid(False)
        self.activity.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.activity, 1)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Clear activity", self.clear_history))
        layout.addLayout(row)
        self.refresh_history()

    def record_job(self, tool, status):
        self.history.insert(0, [tool, status, datetime.now().strftime("%d %b %Y, %H:%M")])
        self.history = self.history[:100]
        self.settings.setValue("history", self.history)
        self.refresh_history()

    def clear_history(self):
        self.history = []
        self.settings.setValue("history", [])
        self.refresh_history()

    def refresh_history(self):
        p = palette()
        self.activity.setRowCount(len(self.history))
        for row, values in enumerate(self.history):
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col == 1:
                    item.setForeground(QColor(p["green"] if value == "Completed" else p["red"]))
                self.activity.setItem(row, col, item)

    # ── Settings ─────────────────────────────────────────────────────
    def setting_card(self, layout, heading, description):
        card = QFrame()
        card.setObjectName("settingCard")
        content = QVBoxLayout(card)
        content.setContentsMargins(24, 22, 24, 22)
        content.setSpacing(12)
        content.addWidget(label(heading, "section"))
        content.addWidget(label(description, "muted", True))
        layout.addWidget(card)
        return content

    def build_settings(self):
        self.settings_page, outer = self.page()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        settings_content = QWidget()
        settings_content.setObjectName("page")
        layout = QVBoxLayout(settings_content)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(18)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        scroll.setWidget(settings_content)
        outer.addWidget(scroll)
        layout.addWidget(label("Make yourself at home.", "title"))
        self.settings_rule = motion.ColorRule(88, 4)
        layout.addWidget(self.settings_rule, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(label(title_case("A few preferences. A workspace that feels like yours."), "subtitle"))
        content = self.setting_card(layout, "Appearance", "Google colors in light or dark. Choose one, or let Windows decide.")
        self.theme_choice = SelectBox()
        for text, value in (("Dark", "dark"), ("Light", "light"), ("Auto · Follow Windows", "auto")):
            self.theme_choice.addItem(text, value)
        self.theme_choice.setCurrentIndex(self.theme_choice.findData(self.theme_mode))
        self.theme_choice.setAccessibleName("Application theme")
        self.theme_choice.currentIndexChanged.connect(self.change_theme)
        content.addWidget(self.theme_choice)
        self.theme_description = label("", "muted", True)
        content.addWidget(self.theme_description)
        content = self.setting_card(layout, "Motion", "Animations stay light, but older PCs can turn them down to static frames.")
        self.motion_choice = SelectBox()
        for text, value in (("Auto · Based on This PC", "auto"), ("Full Motion", "full"), ("Reduced Motion", "reduced")):
            self.motion_choice.addItem(text, value)
        self.motion_choice.setCurrentIndex(self.motion_choice.findData(self.motion_mode))
        self.motion_choice.setAccessibleName("Animation level")
        self.motion_choice.currentIndexChanged.connect(self.change_motion)
        content.addWidget(self.motion_choice)
        self.motion_description = label("", "muted", True)
        content.addWidget(self.motion_description)
        content = self.setting_card(layout, "Sounds", "A short chime plays when a job finishes, and a soft tone if it can't.")
        row = QHBoxLayout()
        row.setSpacing(10)
        self.sound_choice = SelectBox()
        for text, value in (("Sounds On", True), ("Sounds Off", False)):
            self.sound_choice.addItem(text, value)
        self.sound_choice.setCurrentIndex(0 if sound.enabled() else 1)
        self.sound_choice.setAccessibleName("Job sounds")
        self.sound_choice.currentIndexChanged.connect(self.change_sound)
        row.addWidget(self.sound_choice, 1)
        row.addWidget(button("Play preview", lambda: sound.play("success", force=True)))
        content.addLayout(row)
        self.refresh_choice_icons()
        fields = self.setting_card(layout, "Files & preferences", "New files are always saved as copies. Your originals are never changed.")
        fields.addWidget(label("OUTPUT FOLDER", "accentEyebrow"))
        self.output_label = label(self.output_root, "muted", True)
        fields.addWidget(self.output_label)
        row = QHBoxLayout()
        row.addWidget(button("Change output folder…", self.choose_output))
        row.addStretch()
        fields.addLayout(row)
        fields.addWidget(label("SETTINGS FOLDER", "accentEyebrow"))
        fields.addWidget(label(str(self.settings.folder), "muted", True))
        row = QHBoxLayout()
        row.addWidget(button("Open settings folder  ↗", lambda: reveal(self.settings.folder)))
        row.addStretch()
        fields.addLayout(row)
        layout.addWidget(label(f"Rahul's Toolbox  /  {VERSION}", "section"))
        layout.addWidget(label(f"{len(TOOLS)} local tools. Created by Rahul Swargam.\nPDF edits save new copies. Signature marks are visual, not certificate-based.\nOpen-source component licenses are included in THIRD_PARTY_NOTICES.md.", "muted", True))
        layout.addStretch()

    def resolved_motion(self):
        return motion.recommended_mode() if self.motion_mode == "auto" else self.motion_mode

    def change_motion(self):
        self.motion_mode = self.motion_choice.currentData()
        self.settings.setValue("motion", self.motion_mode)
        motion.set_enabled(self.resolved_motion() == "full")
        self.hero_graphic.refresh_motion()
        self.refresh_brand()

    def change_sound(self):
        enabled = bool(self.sound_choice.currentData())
        self.settings.setValue("sounds", enabled)
        sound.set_enabled(enabled)
        if enabled:
            sound.play("success")

    def change_theme(self):
        self.theme_mode = self.theme_choice.currentData()
        self.settings.setValue("theme", self.theme_mode)
        self.update_theme()

    def system_theme_changed(self, *args):
        if self.theme_mode == "auto":
            self.update_theme()

    def refresh_choice_icons(self):
        """Give each Settings option a small glyph in the current theme's accent color."""
        glyphs = {self.theme_choice: {"dark": "moon", "light": "sun", "auto": "auto"},
                  self.motion_choice: {"auto": "auto", "full": "sparkle", "reduced": "still"},
                  self.sound_choice: {True: "sound", False: "mute"}}
        tint = palette()["primary"]
        for box, kinds in glyphs.items():
            for index in range(box.count()):
                box.setItemIcon(index, icon(kinds[box.itemData(index)], 40, tint, 2.6))

    def update_theme(self):
        self.active_theme = system_theme(QApplication.instance()) if self.theme_mode == "auto" else self.theme_mode
        apply_theme(QApplication.instance(), self.active_theme)
        self.refresh_choice_icons()
        self.refresh_brand()
        self.refresh_history()
        self.populate()

    def refresh_brand(self, animate=False):
        self.brand_mark.setPixmap(sharp_pixmap(brand_icon(96, self.active_theme == "dark"), 48))
        kind = selection_kind(self.selected_paths)
        glyph, tone, _ = KIND_STYLE[kind]
        self.hero_graphic.set_kind(glyph, tone, animate)
        self.theme_badge.setText(f"{'Auto / ' if self.theme_mode == 'auto' else ''}{self.active_theme.capitalize()}")
        self.theme_description.setText(f"Currently using {self.active_theme} appearance." + (" Changes with your Windows app theme." if self.theme_mode == "auto" else " Your preference is saved automatically."))
        self.motion_description.setText("Full motion is on: animated transitions, progress and celebrations." if motion.enabled()
                                        else "Reduced motion is on: the same screens, without moving graphics.")

    def choose_output(self):
        path = open_folder(self, "Choose output folder", self.output_root)
        if path:
            self.output_root = path
            self.settings.setValue("output", path)
            self.output_label.setText(path)

    def navigate(self, name):
        for text, item in self.nav_buttons.items():
            item.setChecked(text == name)
        changed = name != self.current_nav
        self.current_nav = name
        self.move_indicator(animate=True)
        if name == "Recent activity":
            self.stack.setCurrentWidget(self.activity_page)
            if changed:
                motion.fade_in(self.activity, 260)
                self.history_rule.play()
        elif name == "Settings":
            self.stack.setCurrentWidget(self.settings_page)
            if changed:
                self.settings_rule.play()
        else:
            self.category = name
            self.title.setText(title_case("Your files. Your next move." if name == "All tools" else name))
            self.stack.setCurrentWidget(self.dashboard)
            if changed:
                self.title_rule.play()
            self.populate()


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        from .verification import self_test
        sys.exit(self_test(Path(sys.argv[2])))
    app = QApplication(sys.argv)
    app.setApplicationName("Rahul's Toolbox")
    app.setOrganizationName("RahulSwargam")
    app.setStyle("Fusion")
    app.setFont(QFont(font_family(), 10))
    window = MainWindow()
    window.showMaximized()
    sys.exit(app.exec())
