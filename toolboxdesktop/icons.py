"""Small, resolution-independent icons painted with Qt."""
from PySide6.QtCore import Qt, QRectF, QPoint, QPointF
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPainterPath, QPalette
from PySide6.QtWidgets import QApplication

BRAND_BLUE, BRAND_RED, BRAND_YELLOW, BRAND_GREEN = "#4285f4", "#ea4335", "#fbbc04", "#34a853"


def paint_glyph(p, kind):
    """Draw one 40x40 line glyph with the painter's current pen."""
    if kind == "upload":
        p.drawLine(20, 6, 20, 26)
        p.drawLine(12, 14, 20, 6); p.drawLine(28, 14, 20, 6)
        p.drawLine(7, 25, 7, 34); p.drawLine(7, 34, 33, 34); p.drawLine(33, 34, 33, 25)
    elif kind in ("file", "compress", "remove", "pen", "rotate", "lock"):
        p.drawRoundedRect(QRectF(10, 5, 23, 30), 3, 3)
        if kind == "compress":
            p.drawLine(15, 15, 27, 15); p.drawLine(15, 21, 24, 21); p.drawLine(15, 27, 21, 27)
        elif kind == "remove":
            p.drawLine(16, 16, 27, 27); p.drawLine(27, 16, 16, 27)
        elif kind == "pen":
            p.drawLine(6, 31, 28, 14); p.drawLine(6, 31, 5, 36); p.drawLine(5, 36, 11, 34)
        elif kind == "rotate":
            p.drawArc(13, 13, 16, 16, 20*16, 280*16); p.drawLine(28, 12, 29, 19); p.drawLine(29, 19, 23, 17)
        elif kind == "lock":
            p.drawRoundedRect(QRectF(15, 20, 13, 10), 2, 2); p.drawArc(17, 12, 9, 13, 0, 180*16)
        else:
            p.drawLine(15, 16, 27, 16); p.drawLine(15, 23, 27, 23)
    elif kind == "copy":
        p.drawRoundedRect(QRectF(6, 5, 21, 26), 3, 3); p.drawRoundedRect(QRectF(14, 12, 21, 25), 3, 3)
    elif kind == "merge":
        p.drawLine(8, 7, 20, 20); p.drawLine(32, 7, 20, 20); p.drawLine(20, 20, 20, 34)
        p.drawLine(14, 28, 20, 34); p.drawLine(26, 28, 20, 34)
    elif kind == "image":
        p.drawRoundedRect(QRectF(5, 7, 30, 27), 3, 3); p.drawEllipse(12, 12, 5, 5)
        p.drawPolyline([QPoint(*x) for x in [(7,30),(17,21),(23,26),(29,19),(34,24)]])
    elif kind == "folder":
        p.drawPolyline([QPoint(*x) for x in [(5,13),(5,8),(16,8),(20,13),(35,13),(35,33),(5,33),(5,13)]])
    elif kind == "sun":
        p.drawEllipse(QRectF(13, 13, 14, 14))
        for i in range(8):
            p.save(); p.translate(20, 20); p.rotate(i * 45); p.drawLine(0, -11, 0, -15); p.restore()
    elif kind == "moon":
        moon = QPainterPath(); moon.moveTo(25, 7)
        moon.arcTo(QRectF(6, 6, 28, 28), 70, 250)
        moon.arcTo(QRectF(14, 7, 20, 20), 250, -180)
        p.drawPath(moon)
    elif kind == "auto":
        p.drawEllipse(QRectF(7, 7, 26, 26))
        half = QPainterPath(); half.moveTo(20, 7); half.arcTo(QRectF(7, 7, 26, 26), 90, 180); half.closeSubpath()
        p.save(); p.setBrush(p.pen().color()); p.drawPath(half); p.restore()
    elif kind == "sparkle":
        star = QPainterPath(); star.moveTo(18, 6)
        star.quadTo(19, 17, 30, 18); star.quadTo(19, 19, 18, 30); star.quadTo(17, 19, 6, 18); star.quadTo(17, 17, 18, 6)
        p.drawPath(star); p.drawLine(31, 6, 31, 12); p.drawLine(28, 9, 34, 9)
    elif kind == "still":
        p.drawRoundedRect(QRectF(11, 9, 6, 22), 2, 2); p.drawRoundedRect(QRectF(23, 9, 6, 22), 2, 2)
    elif kind in ("sound", "mute"):
        p.drawPolyline([QPointF(6, 16), QPointF(12, 16), QPointF(20, 9), QPointF(20, 31), QPointF(12, 24),
                        QPointF(6, 24), QPointF(6, 16)])
        if kind == "sound":
            p.drawArc(QRectF(17, 13, 10, 14), -50 * 16, 100 * 16)
            p.drawArc(QRectF(17, 8, 17, 24), -50 * 16, 100 * 16)
        else:
            p.drawLine(25, 15, 33, 25); p.drawLine(33, 15, 25, 25)
    elif kind == "plus":
        p.drawLine(20, 9, 20, 31); p.drawLine(9, 20, 31, 20)
    elif kind == "check":
        p.drawPolyline([QPointF(9, 21), QPointF(17, 29), QPointF(32, 12)])
    elif kind == "alert":
        p.drawEllipse(QRectF(5, 5, 30, 30)); p.drawLine(20, 12, 20, 22); p.drawPoint(20, 28)
    else:
        for x in (7, 23):
            for y in (7, 23):
                p.drawRoundedRect(QRectF(x, y, 11, 11), 2, 2)


def icon(kind, size=40, color=None, width=2.1):
    color = color or QApplication.palette().color(QPalette.ColorRole.WindowText).name()
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 40, size / 40)
    p.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    paint_glyph(p, kind)
    p.end()
    return QIcon(pix)


def brand_icon(size=64, dark=False):
    """The T monogram in a tool tray, stroked in four brand colors."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 64, size / 64)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#28292a" if dark else "#ffffff"))
    painter.drawRoundedRect(QRectF(1, 1, 62, 62), 18, 18)
    if not dark:
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#dde3ea"), 1.2))
        painter.drawRoundedRect(QRectF(1, 1, 62, 62), 18, 18)

    def stroke(hex_color):
        painter.setPen(QPen(QColor(hex_color), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))

    painter.setBrush(Qt.BrushStyle.NoBrush)
    stroke(BRAND_RED)
    left = QPainterPath(); left.moveTo(16, 31); left.lineTo(16, 43); left.quadTo(16, 48, 21, 48)
    painter.drawPath(left)
    stroke(BRAND_YELLOW)
    painter.drawLine(QPointF(21, 48), QPointF(43, 48))
    stroke(BRAND_GREEN)
    right = QPainterPath(); right.moveTo(43, 48); right.quadTo(48, 48, 48, 43); right.lineTo(48, 31)
    painter.drawPath(right)
    stroke(BRAND_BLUE)
    painter.drawLine(16, 18, 48, 18)
    painter.drawLine(32, 18, 32, 36)
    painter.end()
    return QIcon(pix)
