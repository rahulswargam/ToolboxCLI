from __future__ import annotations

import re
import traceback
from pathlib import Path

from PySide6.QtCore import (QObject, QThread, Signal, Qt, QUrl, QSize, QStandardPaths, QTimer, QPointF,
                            QVariantAnimation, QEasingCurve)
from PySide6.QtGui import QDesktopServices, QPainter, QPen, QColor
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget,
                              QTextEdit, QMessageBox, QApplication, QSizePolicy, QFileDialog,
                              QComboBox, QListView, QSpinBox)

from . import motion, sound

# Styles whose text reads as a heading, button or label and is shown in Title Case.
TITLE_STYLES = {"brand", "title", "section", "cardTitle", "badge", "fieldLabel", "statusTitle"}
SMALL_WORDS = {"a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into", "of", "on", "or",
               "per", "the", "to", "via", "vs", "with"}


def title_case(text):
    """Capitalize each word, keeping acronyms (PDF, KB), paths and small joining words intact."""
    words = str(text).split(" ")
    result = []
    start_of_phrase = True
    for word in words:
        core = word.strip("()[]\"'“”‘’.,:;!?…")
        lower = core.lower()
        keep = (not core or any(ch.isdigit() for ch in core) or any(ch in core for ch in "\\/_@.")
                or any(ch.isupper() for ch in core[1:]))
        if keep:
            result.append(word)
        elif lower in SMALL_WORDS and not start_of_phrase:
            result.append(word.replace(core, lower, 1))
        else:
            result.append(re.sub(r"[A-Za-z]", lambda m: m.group(0).upper(), word, count=1))
        if word:
            start_of_phrase = word[-1] in ".:!?·/—–" or word in ("·", "/", "—", "–")
    return " ".join(result)


def desktop_dir():
    """Where file pickers open: the user's Desktop (OneDrive-redirected Desktops included)."""
    location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation)
    for candidate in (location, str(Path.home() / "Desktop"), str(Path.home())):
        if candidate and Path(candidate).is_dir():
            return candidate
    return ""


def open_files(parent, caption, filters):
    paths, _ = QFileDialog.getOpenFileNames(parent, title_case(caption), desktop_dir(), filters)
    return paths


def open_file(parent, caption, filters):
    path, _ = QFileDialog.getOpenFileName(parent, title_case(caption), desktop_dir(), filters)
    return path


def open_folder(parent, caption, start=None):
    return QFileDialog.getExistingDirectory(parent, title_case(caption), start or desktop_dir())


class ElidedLabel(QLabel):
    """Long filenames must yield width to actions instead of pushing them offscreen."""
    def __init__(self, text=""):
        self.full_text = str(text)
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)
        self.setText(text)

    def setText(self, text):
        self.full_text = str(text)
        super().setText(self.fontMetrics().elidedText(self.full_text, Qt.TextElideMode.ElideMiddle, max(20, self.contentsRect().width())))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QLabel.setText(self, self.fontMetrics().elidedText(self.full_text, Qt.TextElideMode.ElideMiddle, max(20, self.contentsRect().width())))

    def minimumSizeHint(self):
        return QSize(0, super().minimumSizeHint().height())


def configure_dialog(dialog, width=1000, height=680, minimum=(640, 400)):
    """Use logical screen bounds, including Windows taskbar and title-bar space."""
    dialog.setWindowFlags(dialog.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint | Qt.WindowType.WindowMinimizeButtonHint)
    dialog.setSizeGripEnabled(True)
    screen = dialog.parent().screen() if dialog.parent() else QApplication.primaryScreen()
    available = screen.availableGeometry()
    dialog.setMinimumSize(min(minimum[0], available.width()-48), min(minimum[1], available.height()-80))
    dialog.resize(min(width, available.width()-64), min(height, available.height()-96))


class SelectBox(QComboBox):
    """A dropdown that only changes when you pick an option.

    The mouse wheel scrolls the page instead of flipping through values, and a
    chevron turns as the list opens and closes.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setView(QListView())
        self.view().setObjectName("selectList")
        # Let the list's rounded corners show instead of a square popup frame.
        container = self.view().parentWidget()
        if container is not None:
            container.setObjectName("selectPopup")
            container.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
            container.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint, True)
            container.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumHeight(44)
        self.setIconSize(QSize(20, 20))
        self.turn = 0.0
        self.turn_anim = QVariantAnimation(self)
        self.turn_anim.setDuration(220)
        self.turn_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.turn_anim.valueChanged.connect(self._set_turn)

    def _set_turn(self, value):
        self.turn = float(value)
        self.update()

    def _rotate(self, target):
        if not motion.enabled():
            self._set_turn(target)
            return
        self.turn_anim.stop()
        self.turn_anim.setStartValue(self.turn)
        self.turn_anim.setEndValue(target)
        self.turn_anim.start()

    def wheelEvent(self, event):
        event.ignore()  # let the surrounding page scroll

    def showPopup(self):
        self._rotate(1.0)
        super().showPopup()

    def hidePopup(self):
        super().hidePopup()
        self._rotate(0.0)

    def paintEvent(self, event):
        super().paintEvent(event)
        from .style import palette
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(palette()["primary"]), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Full size in forms; scaled down inside small PDF form fields.
        scale = min(1.0, self.height() / 36)
        p.translate(QPointF(self.width() - max(8.0, 24 * scale), self.height() / 2))
        p.scale(scale, scale)
        p.rotate(180 * self.turn)
        p.drawPolyline([QPointF(-5, -2.5), QPointF(0, 2.5), QPointF(5, -2.5)])
        p.end()


class NumberBox(QSpinBox):
    """A number field that ignores the mouse wheel until you click into it."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event):
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


def label(text, name="", wrap=False):
    widget = QLabel(title_case(text) if name in TITLE_STYLES else text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    return widget


def button(text, callback, primary=False):
    widget = QPushButton(title_case(text))
    # Pill corners need the height to be at least twice the corner radius.
    widget.setMinimumHeight(38)
    if primary:
        widget.setObjectName("primary")
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.clicked.connect(callback)
    return widget


def main_window(widget):
    """The dashboard window that owns a dialog, if any."""
    owner = widget
    while owner is not None and not hasattr(owner, "record_job"):
        owner = owner.parent()
    return owner


def show_toast(widget, title, detail="", folder=None, tone="green"):
    owner = main_window(widget)
    if owner is not None and hasattr(owner, "show_toast"):
        owner.show_toast(title, detail, folder, tone)


class Worker(QThread):
    progress = Signal(int, int)
    message = Signal(str)
    result = Signal(object)
    failed = Signal(str)

    def __init__(self, function, parent=None):
        super().__init__(parent)
        self.function = function

    def run(self):
        try:
            self.result.emit(self.function(self.progress.emit, self.message.emit))
        except Exception as exc:
            self.failed.emit(str(exc) or type(exc).__name__)


class JobPanel(QWidget):
    """The animated in-progress view: a four-color ring, live status and an optional log."""
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, title, glyph="file", parent=None):
        super().__init__(parent)
        self.setObjectName("transparent")
        self.title = title
        self.glyph = glyph
        self.worker = None
        self.lines = 0
        self.auto_close = True
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(10)
        layout.addStretch(1)
        self.orb = motion.ProgressOrb(168)
        layout.addWidget(self.orb, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(6)
        self.heading = label(title, "statusTitle")
        self.heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.heading)
        self.status = label("Getting Things Ready…", "subtitle", True)
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status)
        self.current = ElidedLabel("")
        self.current.setObjectName("mono")
        self.current.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.current)
        self.rule = motion.ColorRule(96, 4)
        layout.addWidget(self.rule, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
        toggle_row = QHBoxLayout()
        toggle_row.addStretch()
        self.details_button = button("Show details", self.toggle_details)
        self.details_button.setObjectName("quiet")
        toggle_row.addWidget(self.details_button)
        toggle_row.addStretch()
        layout.addLayout(toggle_row)
        self.log = QTextEdit()
        self.log.setObjectName("log")
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(110)
        self.log.hide()
        layout.addWidget(self.log, 1)

    def toggle_details(self):
        visible = not self.log.isVisible()
        self.log.setVisible(visible)
        self.details_button.setText("Hide Details" if visible else "Show Details")
        if visible:
            motion.fade_in(self.log, 200)

    def start(self, function):
        self.lines = 0
        self.log.clear()
        self.current.setText("")
        self.heading.setText(title_case(self.title))
        self.status.setText("Getting Things Ready…")
        self.orb.reset(self.glyph)
        self.rule.play()
        self.worker = Worker(function, self)
        self.worker.progress.connect(self.update_progress)
        self.worker.message.connect(self.add_message)
        self.worker.result.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.worker.start()
        return self.worker

    def running(self):
        return self.worker is not None and self.worker.isRunning()

    def update_progress(self, current, total):
        self.orb.set_progress(current, total)
        self.status.setText(f"Working On {current} of {total}" if total > 1 else "Almost There…")

    def add_message(self, text):
        self.log.append(text)
        self.lines += 1
        last = str(text).strip().splitlines()[-1] if str(text).strip() else ""
        if last:
            self.current.setText(last)
        if self.status.text().startswith("Getting"):
            self.status.setText("Working On It…")

    def _done(self, result):
        self.orb.succeed()
        sound.play("success")
        self.heading.setText("All Done!")
        if self.auto_close:
            self.status.setText("Your New Files Are Saved. Closing This Window…")
            self.details_button.hide()
            self.log.hide()
        else:
            self.status.setText("Finished. Review the results below.")
            self.log.show()
            self.details_button.setText("Hide Details")
        self.succeeded.emit(result)

    def _failed(self, message):
        self.orb.fail()
        sound.play("error")
        self.heading.setText("That Didn't Work")
        self.status.setText(str(message))
        self.log.append(str(message))
        self.failed.emit(str(message))


class JobDialog(QDialog):
    """Runs work off the GUI thread; never destroys an active worker. Closes itself on success."""
    def __init__(self, parent, title, function, on_result=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        configure_dialog(self, 560, 560, (460, 460))
        self.succeeded = False
        self.on_result = on_result
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(12)
        self.panel = JobPanel(title)
        layout.addWidget(self.panel, 1)
        self.close_button = button("Close", self.accept)
        self.close_button.setEnabled(False)
        layout.addWidget(self.close_button)
        self.log = self.panel.log
        self.status = self.panel.status
        self.panel.succeeded.connect(self.complete)
        self.panel.failed.connect(self.fail)
        self.worker = self.panel.start(function)
        self.worker.finished.connect(lambda: self.close_button.setEnabled(True))

    def complete(self, result):
        self.succeeded = True
        if self.on_result:
            self.on_result(result)
        self.record("Completed")
        self.close_button.setText("Done")
        QTimer.singleShot(1500 if motion.enabled() else 500, self, self.accept)

    def fail(self, message):
        self.record("Failed")

    def record(self, status):
        owner = main_window(self.parent())
        if owner is not None:
            owner.record_job(self.windowTitle(), status)

    def reject(self):
        if not self.worker.isRunning():
            super().reject()

    def closeEvent(self, event):
        if self.worker.isRunning():
            event.ignore()
        else:
            event.accept()


def run_job(parent, title, function, on_result=None):
    """Show progress for a background job. Returns True when the job succeeded."""
    dialog = JobDialog(parent, title, function, on_result)
    dialog.exec()
    succeeded = dialog.succeeded
    dialog.deleteLater()
    return succeeded


def reveal(path):
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def error(parent, exc):
    QMessageBox.warning(parent, "Please Check Your Selection", str(exc))
