"""Tool cards with shared text slots, aligned action baselines and a hover accent."""
from PySide6.QtCore import Qt, QRectF, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QSizePolicy
from .common import label, button
from .icons import icon
from .style import palette, TONES
from . import motion

CATEGORY_TAGS = {"Image Tools": "IMAGE", "PDF Tools": "PDF", "File Management": "FILES"}
# Compact cards: the dashboard fits up to five across.
CARD_MIN_WIDTH = 228


def sharp_pixmap(image_icon, size):
    pixmap = image_icon.pixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2)
    return pixmap


def set_tone(widget, tone):
    widget.setProperty("tone", tone)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def icon_chip(kind, tone, size=44, glyph=24):
    chip = label("", "iconChip")
    chip.setFixedSize(size, size)
    chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
    set_tone(chip, tone)
    chip.setPixmap(sharp_pixmap(icon(kind, glyph * 2, palette()[tone], 2.4), glyph))
    return chip


def tone_pill(text, tone):
    pill = label(text, "pill")
    set_tone(pill, tone)
    return pill


class ToolCard(QFrame):
    def __init__(self, tool, favorite, selected, open_tool, toggle_favorite):
        super().__init__()
        self.tool = tool
        self.open_tool = open_tool
        self.tone = TONES.get(tool.category, "blue")
        self.hover = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(tool.label)
        self.setObjectName("card")
        self.setMinimumWidth(CARD_MIN_WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        content = QVBoxLayout(self)
        content.setContentsMargins(16, 14, 12, 10)
        content.setSpacing(6)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(0)
        graphic = icon_chip(tool.icon, self.tone, 36, 20)
        self.graphic = graphic
        top.addWidget(graphic)
        top.addStretch()
        star = button("★" if favorite else "☆", lambda: toggle_favorite(tool.key))
        self.favorite_button = star
        star.setObjectName("favorite")
        star.setFixedSize(28, 28)
        star.setAccessibleName(f"Favorite {tool.label}")
        top.addWidget(star, 0, Qt.AlignmentFlag.AlignTop)
        content.addLayout(top)
        content.addSpacing(2)
        self.title = label(tool.label, "cardTitle", True)
        self.description = label(tool.description, "cardDescription", True)
        for widget in (self.title, self.description):
            widget.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            widget.ensurePolished()
        self.title.setFixedHeight(self.title.fontMetrics().lineSpacing() * 2 + 2)
        self.description.setFixedHeight(self.description.fontMetrics().lineSpacing() * 2 + 2)
        content.addWidget(self.title)
        content.addWidget(self.description)
        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.setSpacing(8)
        self.category = tone_pill(CATEGORY_TAGS[tool.category], self.tone)
        self.category.setFixedHeight(20)
        self.category.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bottom.addWidget(self.category, 0, Qt.AlignmentFlag.AlignVCenter)
        bottom.addStretch()
        self.launch = button("Use tool  →", lambda: open_tool(tool))
        self.launch.setObjectName("cardAction")
        self.launch.setFixedHeight(28)
        bottom.addWidget(self.launch)
        content.addLayout(bottom)
        self.set_favorite(favorite)
        self.setFixedHeight(content.sizeHint().height())
        for widget in (graphic, self.title, self.description, self.category):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hover_anim = QVariantAnimation(self)
        self.hover_anim.setDuration(240)
        self.hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.hover_anim.valueChanged.connect(self._set_hover)

    def _set_hover(self, value):
        self.hover = float(value)
        self.update()

    def _animate_hover(self, target):
        if not motion.enabled():
            self._set_hover(target)
            return
        self.hover_anim.stop()
        self.hover_anim.setStartValue(self.hover)
        self.hover_anim.setEndValue(target)
        self.hover_anim.start()

    def enterEvent(self, event):
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate_hover(0.0)
        super().leaveEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.hover <= 0.01:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(palette()[self.tone]))
        span = (self.width() - 48) * self.hover
        p.drawRoundedRect(QRectF(24, self.height() - 4, span, 3), 1.5, 1.5)
        p.end()

    def set_favorite(self, active):
        self.favorite_button.setText("★" if active else "☆")
        self.favorite_button.setToolTip("Remove Favorite" if active else "Add Favorite")
        self.favorite_button.setProperty("active", bool(active))
        self.favorite_button.style().unpolish(self.favorite_button)
        self.favorite_button.style().polish(self.favorite_button)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.open_tool(self.tool)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.open_tool(self.tool)
            event.accept()
        else:
            super().keyPressEvent(event)
