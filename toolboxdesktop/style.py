"""A Google-inspired design system shared by the dashboard and every dialog.

Material-style surfaces, the four Google brand colors as accents, and
Google Sans when it is installed (falling back to Segoe UI on PCs without it).
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette, QFontDatabase

GOOGLE = ("blue", "red", "yellow", "green")

PALETTES = {
    "light": dict(
        bg="#f8fafd", surface="#ffffff", raised="#f0f4f9", hover="#e9eef6", border="#dde3ea", strong="#c4c7c5",
        text="#1f1f1f", muted="#5f6368", soft="#5f6368", inverse="#ffffff",
        primary="#0b57d0", primary_hover="#0842a0", container="#d3e3fd", on_container="#041e49",
        blue="#1a73e8", red="#d93025", yellow="#f9ab00", green="#188038",
        blue_bg="#e8f0fe", red_bg="#fce8e6", yellow_bg="#fef7e0", green_bg="#e6f4ea",
    ),
    "dark": dict(
        bg="#131314", surface="#1e1f20", raised="#282a2c", hover="#333537", border="#3c4043", strong="#5f6368",
        text="#e3e3e3", muted="#a8adb3", soft="#a8adb3", inverse="#062e6f",
        primary="#a8c7fa", primary_hover="#d3e3fd", container="#004a77", on_container="#c2e7ff",
        blue="#8ab4f8", red="#f28b82", yellow="#fdd663", green="#81c995",
        blue_bg="#1f2d45", red_bg="#3c2526", yellow_bg="#3a321b", green_bg="#1d3325",
    ),
}

# Each tool category owns one Google color.
TONES = {"PDF Tools": "red", "Image Tools": "blue", "File Management": "green"}

_current = {"mode": "light", "family": None}


def palette(mode=None):
    return PALETTES[mode or _current["mode"]]


def color(name, mode=None):
    return QColor(palette(mode)[name])


def google_colors(mode=None):
    p = palette(mode)
    return [QColor(p[name]) for name in GOOGLE]


def font_family():
    if _current["family"] is None:
        available = set(QFontDatabase.families())
        _current["family"] = next((f for f in ("Google Sans", "Google Sans Text", "Product Sans", "Segoe UI Variable Text", "Segoe UI")
                                   if f in available), "Segoe UI")
    return _current["family"]


def mono_family():
    available = set(QFontDatabase.families())
    return next((f for f in ("Google Sans Code", "Cascadia Mono", "Consolas") if f in available), "Consolas")


def system_theme(app):
    scheme = app.styleHints().colorScheme()
    if scheme == Qt.ColorScheme.Dark:
        return "dark"
    if scheme == Qt.ColorScheme.Light:
        return "light"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return "light" if winreg.QueryValueEx(key, "AppsUseLightTheme")[0] else "dark"
    except (ImportError, OSError):
        return "light"


def stylesheet(mode):
    p = dict(PALETTES[mode], font=font_family(), mono=mono_family())
    css = """
* { font-family: '$font'; font-size: 13px; }
QWidget { color: $text; }
QMainWindow, QDialog, QWidget#page, QWidget#dialogPage { background: $bg; }
QFrame#sidebar { background: $surface; border-right: 1px solid $border; }
QFrame#navIndicator { background: $container; border-radius: 20px; }
QLabel#brand { font-size: 22px; font-weight: 700; }
QLabel#eyebrow { color: $muted; font-size: 10px; font-weight: 500; letter-spacing: 1.4px; }
QLabel#accentEyebrow { color: $primary; font-size: 10px; font-weight: 700; letter-spacing: 1.4px; }
QLabel#title { font-size: 32px; font-weight: 500; }
QLabel#subtitle { color: $muted; font-size: 14px; }
QLabel#section { font-size: 18px; font-weight: 500; }
QLabel#muted { color: $muted; }
QLabel#fieldLabel { font-size: 13px; font-weight: 500; }
QLabel#badge { background: $raised; color: $muted; border: 1px solid $border; border-radius: 17px; padding: 5px 14px; font-size: 12px; font-weight: 500; }
QLabel#statusTitle { font-size: 22px; font-weight: 500; }
QLabel#percent { font-size: 13px; color: $muted; font-weight: 500; }
QLabel#mono { font-family: '$mono'; color: $muted; font-size: 12px; }

QLabel#pill { border-radius: 10px; padding: 2px 10px; font-size: 11px; font-weight: 700; letter-spacing: 0.8px; }
QLabel#pill[tone="blue"] { background: $blue_bg; color: $blue; }
QLabel#pill[tone="red"] { background: $red_bg; color: $red; }
QLabel#pill[tone="green"] { background: $green_bg; color: $green; }
QLabel#pill[tone="yellow"] { background: $yellow_bg; color: $yellow; }
QLabel#iconChip { border-radius: 14px; }
QLabel#iconChip[tone="blue"] { background: $blue_bg; }
QLabel#iconChip[tone="red"] { background: $red_bg; }
QLabel#iconChip[tone="green"] { background: $green_bg; }
QLabel#iconChip[tone="yellow"] { background: $yellow_bg; }

QFrame#dropzone { background: $surface; border: 1.5px dashed $strong; border-radius: 24px; }
QFrame#dropzone[dragging="true"] { background: $blue_bg; border: 2px solid $blue; }
QFrame#dropzone[filled="true"] { border: 1.5px solid $border; }
QFrame#card { background: $surface; border: 1px solid $border; border-radius: 16px; }
QFrame#settingCard, QFrame#panel { background: $surface; border: 1px solid $border; border-radius: 20px; }
QFrame#card:hover { border-color: $strong; background: $surface; }
QFrame#card:focus { border: 2px solid $primary; }
QFrame#fileChip { background: $raised; border: 1px solid transparent; border-radius: 16px; }
QFrame#fileChip:hover { border-color: $strong; }
QPushButton#tileRemove { background: $surface; color: $text; border: 1px solid $border; border-radius: 14px; padding: 0; font-size: 12px; }
QPushButton#tileRemove:hover { background: $red_bg; color: $red; border-color: $red; }
QFrame#emptyFiles { background: $raised; border: 1.5px dashed $strong; border-radius: 16px; }
QFrame#emptyFiles:hover, QFrame#emptyFiles[dragging="true"] { background: $blue_bg; border-color: $primary; }
QFrame#emptyFiles:focus { border: 2px dashed $primary; }
QFrame#addTile { background: transparent; border: 1.5px dashed $strong; border-radius: 16px; }
QFrame#addTile:hover, QFrame#addTile[dragging="true"] { background: $blue_bg; border-color: $primary; }
QFrame#addTile:focus { border: 2px dashed $primary; }
QFrame#toast { background: $surface; border: 1px solid $border; border-radius: 18px; }
QFrame#errorBox { background: $red_bg; border-radius: 14px; }
QLabel#cardTitle { font-size: 16px; font-weight: 500; }
QLabel#cardDescription { color: $soft; font-size: 12px; }

QPushButton { background: $surface; color: $primary; border: 1px solid $strong; border-radius: 18px; padding: 8px 18px; font-weight: 500; }
QPushButton:hover { background: $blue_bg; border-color: $primary; }
QPushButton:pressed { background: $container; }
QPushButton:focus { border: 2px solid $primary; }
QPushButton:disabled { color: $muted; background: $raised; border-color: $border; }
QPushButton#primary { color: $inverse; background: $primary; border: none; font-weight: 500; }
QPushButton#primary:hover { background: $primary_hover; }
QPushButton#primary:pressed { background: $on_container; }
QPushButton#primary:disabled { color: $muted; background: $raised; }
QPushButton#hero { color: $inverse; background: $primary; border: none; border-radius: 24px; font-size: 15px; font-weight: 500; padding: 12px 28px; }
QPushButton#hero:hover { background: $primary_hover; }
QPushButton#hero:disabled { color: $muted; background: $raised; }
QPushButton#favorite { background: transparent; border: none; border-radius: 14px; padding: 0; font-size: 18px; color: $muted; }
QPushButton#favorite:hover { background: $yellow_bg; color: $yellow; }
QPushButton#favorite[active="true"] { color: $yellow; }
QPushButton#cardAction { background: transparent; border: none; border-radius: 15px; padding: 0 12px; color: $primary; text-align: right; }
QPushButton#cardAction:hover { background: $blue_bg; }
QPushButton#nav { text-align: left; background: transparent; border: none; border-radius: 20px; padding: 0 16px; color: $muted; font-weight: 500; }
QPushButton#nav:hover { color: $text; background: $raised; }
QPushButton#nav:checked { color: $on_container; background: transparent; font-weight: 700; }
QPushButton#nav:checked:hover { background: transparent; }
QPushButton#quiet { background: transparent; border: none; border-radius: 14px; padding: 5px 12px; color: $muted; }
QPushButton#quiet:hover { background: $raised; color: $text; }
QPushButton#chip { background: $surface; color: $text; border: 1px solid $strong; border-radius: 14px; padding: 4px 14px; font-weight: 500; }
QPushButton#chip:hover { background: $raised; }
QPushButton#chip:checked { background: $container; color: $on_container; border-color: $container; }
QPushButton#iconButton { background: transparent; border: none; border-radius: 14px; padding: 0; color: $muted; font-size: 13px; }
QPushButton#iconButton:hover { background: $hover; color: $red; }

QLineEdit, QComboBox, QSpinBox, QListWidget, QTableWidget, QTextEdit {
 background: $surface; color: $text; border: 1px solid $strong; border-radius: 12px; padding: 9px 12px; selection-background-color: $container; selection-color: $on_container;
}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover { border-color: $muted; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus { border: 2px solid $primary; padding: 8px 11px; }
QComboBox { padding-right: 40px; }
QComboBox:on { border: 2px solid $primary; padding: 8px 39px 8px 11px; background: $blue_bg; }
QComboBox::drop-down { border: none; width: 40px; }
QComboBox::down-arrow { image: none; width: 0; height: 0; }
QComboBox QAbstractItemView { background: $surface; color: $text; border: 1px solid $border; border-radius: 12px; padding: 6px; selection-background-color: $container; selection-color: $on_container; outline: none; }
QFrame#selectPopup { background: transparent; border: none; padding: 0; margin: 0; }
QListView#selectList::item { min-height: 34px; padding: 4px 10px; border-radius: 8px; }
QListView#selectList::item:hover { background: $raised; color: $text; }
QListView#selectList::item:selected { background: $container; color: $on_container; }
QTextEdit#log { font-family: '$mono'; font-size: 12px; background: $raised; border: none; color: $muted; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QWidget#transparent { background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $strong; min-height: 40px; border-radius: 3px; }
QScrollBar::handle:vertical:hover { background: $muted; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: $strong; min-width: 40px; border-radius: 3px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QProgressBar { border: none; border-radius: 3px; background: $raised; max-height: 6px; text-align: center; color: transparent; }
QProgressBar::chunk { background: $primary; border-radius: 3px; }
QHeaderView::section { background: $raised; color: $text; padding: 10px; border: none; font-weight: 500; }
QTableWidget { gridline-color: $border; border-radius: 14px; }
QTableWidget::item:selected { background: $container; color: $on_container; }
QCheckBox { spacing: 9px; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 4px; border: 2px solid $muted; background: $surface; }
QCheckBox::indicator:checked { background: $primary; border-color: $primary; }
QListWidget::item { padding: 10px; border-radius: 10px; }
QListWidget::item:selected { background: $container; color: $on_container; }
QToolTip { background: $text; color: $bg; border: none; border-radius: 6px; padding: 6px 9px; }
QGraphicsView { border: 1px solid $border; border-radius: 12px; }
QToolBar { background: transparent; border: none; spacing: 6px; }
QToolBar QToolButton { background: $surface; color: $text; border: 1px solid $strong; border-radius: 12px; padding: 6px 13px; }
QToolBar QToolButton:hover { background: $blue_bg; border-color: $primary; }
QToolBar QToolButton:checked { background: $container; color: $on_container; border-color: $container; }
QToolBar QToolButton:disabled { color: $muted; background: $raised; }
QMessageBox QLabel { font-size: 13px; }
"""
    # Longest names first so "$blue_bg" is not mistaken for "$blue".
    for key in sorted(p, key=len, reverse=True):
        css = css.replace("$" + key, p[key])
    return css


def apply_theme(app, mode):
    _current["mode"] = mode
    p = PALETTES[mode]
    pal = QPalette()
    for role, value in ((QPalette.ColorRole.Window, p["bg"]), (QPalette.ColorRole.WindowText, p["text"]),
                        (QPalette.ColorRole.Base, p["surface"]), (QPalette.ColorRole.AlternateBase, p["raised"]),
                        (QPalette.ColorRole.Text, p["text"]), (QPalette.ColorRole.Button, p["surface"]),
                        (QPalette.ColorRole.ButtonText, p["text"]), (QPalette.ColorRole.Highlight, p["container"]),
                        (QPalette.ColorRole.HighlightedText, p["on_container"]), (QPalette.ColorRole.ToolTipBase, p["text"]),
                        (QPalette.ColorRole.ToolTipText, p["bg"]), (QPalette.ColorRole.PlaceholderText, p["muted"]),
                        (QPalette.ColorRole.Link, p["primary"]), (QPalette.ColorRole.Accent, p["primary"])):
        pal.setColor(role, QColor(value))
    app.setPalette(pal)
    app.setStyleSheet(stylesheet(mode))


def current_mode():
    return _current["mode"]
