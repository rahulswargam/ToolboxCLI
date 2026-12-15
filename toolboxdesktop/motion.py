"""Motion for the desktop app, tuned to stay light on low-end PCs.

* Every animation is short and runs on Qt's shared animation clock.
* Painted widgets are small and only tick while they are visible and busy.
* Reduced motion (Settings, or automatic on 1-2 core PCs) turns all of it
  into static frames without changing any behavior.
"""
from __future__ import annotations

import math

from PySide6.QtCore import (Qt, QEasingCurve, QPropertyAnimation, QVariantAnimation, QTimer, QRectF,
                            QPointF, QPoint, QElapsedTimer, QThread)
from PySide6.QtGui import QPainter, QPen, QColor, QConicalGradient, QBrush, QFont
from PySide6.QtWidgets import QWidget, QGraphicsOpacityEffect, QFrame, QHBoxLayout, QVBoxLayout, QLabel, QPushButton

from .style import palette, google_colors, font_family
from .icons import paint_glyph

_state = {"enabled": True}


def enabled():
    return _state["enabled"]


def set_enabled(value):
    _state["enabled"] = bool(value)


def recommended_mode():
    """Older dual-core machines get reduced motion unless the user opts in."""
    return "full" if QThread.idealThreadCount() > 2 else "reduced"


def _later(parent, delay, callback):
    timer = QTimer(parent)
    timer.setSingleShot(True)
    timer.timeout.connect(callback)
    timer.timeout.connect(timer.deleteLater)
    timer.start(delay)


def fade_in(widget, duration=260, delay=0):
    """Fade a widget in, then drop the effect so it paints at full speed again."""
    if not enabled() or widget is None:
        return
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def finish():
        if widget.graphicsEffect() is effect:
            widget.setGraphicsEffect(None)
    anim.finished.connect(finish)
    anim.finished.connect(anim.deleteLater)
    if delay:
        _later(anim, delay, anim.start)
    else:
        anim.start()


def stagger(widgets, step=30, duration=280, limit=420):
    for index, widget in enumerate(widgets):
        fade_in(widget, duration, min(index * step, limit))


def ease_out_back(x, s=1.70158):
    x = max(0.0, min(1.0, x)) - 1
    return x * x * ((s + 1) * x + s) + 1


def _tone_color(tone):
    return QColor(palette()[tone])


class _Ticker:
    """A frame clock that only runs while its widget is visible and busy."""
    def __init__(self, widget, interval):
        self.widget = widget
        self.timer = QTimer(widget)
        self.timer.setInterval(interval)
        self.timer.timeout.connect(widget.update)
        self.clock = QElapsedTimer()
        self.clock.start()
        self.wanted = False

    def seconds(self):
        return self.clock.elapsed() / 1000 if enabled() else 0.0

    def want(self, active):
        self.wanted = active
        self.sync()

    def sync(self):
        if self.wanted and enabled() and self.widget.isVisible():
            if not self.timer.isActive():
                self.timer.start()
        else:
            self.timer.stop()


class HeroGraphic(QWidget):
    """Drop-zone art: four Google-color dots orbit a glyph; selections burst."""
    def __init__(self, size=88, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.kind = "upload"
        self.tone = "blue"
        self.dragging = False
        self.burst = 1.0
        self.ticker = _Ticker(self, 33)
        self.ticker.want(True)
        self.burst_anim = QVariantAnimation(self)
        self.burst_anim.setDuration(900)
        self.burst_anim.setStartValue(0.0)
        self.burst_anim.setEndValue(1.0)
        self.burst_anim.valueChanged.connect(self._set_burst)

    def _set_burst(self, value):
        self.burst = float(value)
        self.update()

    def set_kind(self, kind, tone="blue", animate=True):
        changed = (kind, tone) != (self.kind, self.tone)
        self.kind, self.tone = kind, tone
        if animate and changed and enabled():
            self.burst_anim.stop()
            self.burst_anim.start()
        else:
            self.burst = 1.0
        self.update()

    def set_dragging(self, active):
        self.dragging = active
        self.update()

    def refresh_motion(self):
        self.ticker.sync()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.ticker.sync()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.ticker.sync()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        c = QPointF(w / 2, w / 2)
        t = self.ticker.seconds()
        pal = palette()
        tone = QColor(pal[self.tone])
        halo = QColor(pal[f"{self.tone}_bg"])
        breathe = math.sin(t * 2.0) * 1.4 if enabled() else 0
        halo_r = w * 0.31 + breathe + (3 if self.dragging else 0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(c, halo_r, halo_r)
        if 0 < self.burst < 1:
            ring = QColor(tone)
            ring.setAlphaF(max(0.0, 1 - self.burst) * 0.8)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(ring, 2.2))
            r = w * 0.30 + self.burst * w * 0.18
            p.drawEllipse(c, r, r)
        speed = 2.4 if self.dragging else 0.6
        spread = 1 + math.sin(self.burst * math.pi) * 0.28 if 0 < self.burst < 1 else 1
        orbit = w * 0.37 * spread
        p.setPen(Qt.PenStyle.NoPen)
        for i, dot in enumerate(google_colors()):
            angle = t * speed + i * math.pi / 2 + (self.burst * math.pi if 0 < self.burst < 1 else 0)
            radius = 3.6 + (i % 2) * 1.1
            p.setBrush(dot)
            p.drawEllipse(QPointF(c.x() + math.cos(angle) * orbit, c.y() + math.sin(angle) * orbit), radius, radius)
        bob = math.sin(t * 2.2) * 2.2 if self.kind == "upload" else 0
        scale = 0.55 + 0.45 * ease_out_back(min(1.0, self.burst * 1.5)) if self.burst < 1 else 1.0
        glyph = w * 0.36 / 40 * scale
        p.translate(c.x(), c.y() + bob)
        p.scale(glyph, glyph)
        p.translate(-20, -20)
        p.setPen(QPen(tone, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        paint_glyph(p, self.kind)
        p.end()


class ProgressOrb(QWidget):
    """A four-color progress ring with a percentage, a success burst and an error state."""
    def __init__(self, size=168, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.value = 0.0
        self.indeterminate = True
        self.state = "running"
        self.finish = 0.0
        self.glyph = "file"
        self.ticker = _Ticker(self, 16)
        self.value_anim = QVariantAnimation(self)
        self.value_anim.setDuration(420)
        self.value_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.value_anim.valueChanged.connect(self._set_value)
        self.finish_anim = QVariantAnimation(self)
        self.finish_anim.setDuration(1000)
        self.finish_anim.setStartValue(0.0)
        self.finish_anim.setEndValue(1.0)
        self.finish_anim.valueChanged.connect(self._set_finish)
        self.finish_anim.finished.connect(lambda: self.ticker.want(False))

    def _set_value(self, value):
        self.value = float(value)
        self.update()

    def _set_finish(self, value):
        self.finish = float(value)
        self.update()

    def reset(self, glyph="file"):
        self.value_anim.stop()
        self.finish_anim.stop()
        self.glyph = glyph
        self.value, self.finish = 0.0, 0.0
        self.indeterminate, self.state = True, "running"
        self.ticker.want(True)
        self.update()

    def set_progress(self, current, total):
        target = max(0.0, min(1.0, current / max(1, total)))
        self.indeterminate = False
        self._animate_to(target)

    def _animate_to(self, target):
        if enabled():
            self.value_anim.stop()
            self.value_anim.setStartValue(self.value)
            self.value_anim.setEndValue(target)
            self.value_anim.start()
        else:
            self._set_value(target)

    def succeed(self):
        self.state = "success"
        self.indeterminate = False
        self._animate_to(1.0)
        self._finish()

    def fail(self):
        self.state = "error"
        self._finish()

    def _finish(self):
        if enabled():
            self.finish_anim.stop()
            self.finish_anim.start()
        else:
            self.finish = 1.0
            self.ticker.want(False)
            self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.ticker.sync()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.ticker.sync()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = palette()
        colors = google_colors()
        w = self.width()
        c = QPointF(w / 2, w / 2)
        radius = w * 0.34
        ring = QRectF(c.x() - radius, c.y() - radius, radius * 2, radius * 2)
        t = self.ticker.seconds()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(pal["raised"]), 10))
        p.drawEllipse(ring)
        if self.state == "running" or self.finish < 0.45:
            if self.indeterminate:
                spin = t * 320
                sweep = 50 + 220 * (0.5 + 0.5 * math.sin(t * 2.6)) if enabled() else 270
                phase = (t / 1.1) % 4
                a, b = colors[int(phase)], colors[(int(phase) + 1) % 4]
                k = phase - int(phase)
                mix = QColor.fromRgbF(a.redF() + (b.redF() - a.redF()) * k, a.greenF() + (b.greenF() - a.greenF()) * k,
                                      a.blueF() + (b.blueF() - a.blueF()) * k)
                p.setPen(QPen(mix, 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(ring, int((90 - spin) * 16), int(-sweep * 16))
            elif self.value > 0:
                gradient = QConicalGradient(c, 90 - t * 40)
                for i, stop in enumerate((0.0, 0.25, 0.5, 0.75)):
                    gradient.setColorAt(stop, colors[i])
                gradient.setColorAt(1.0, colors[0])
                p.setPen(QPen(QBrush(gradient), 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(ring, 90 * 16, int(-self.value * 360 * 16))
        if self.state == "running":
            if self.indeterminate:
                self._glyph(p, c, QColor(pal["primary"]), w * 0.30, bob=math.sin(t * 3) * 2.5)
            else:
                p.setPen(QColor(pal["text"]))
                font = QFont(font_family())
                font.setPixelSize(int(w * 0.17))
                font.setWeight(QFont.Weight.Medium)
                p.setFont(font)
                p.drawText(ring, Qt.AlignmentFlag.AlignCenter, f"{round(self.value * 100)}%")
            p.end()
            return
        done = self.state == "success"
        fill = QColor(pal["green"] if done else pal["red"])
        grow = min(1.0, self.finish / 0.4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill)
        r = (radius + 5) * ease_out_back(grow, 1.4)
        p.drawEllipse(c, r, r)
        if done and 0.25 < self.finish < 1:
            k = (self.finish - 0.25) / 0.75
            for i in range(12):
                angle = i * math.tau / 12 + 0.3
                dist = radius + 10 + k * w * 0.13
                dot = QColor(colors[i % 4])
                dot.setAlphaF(max(0.0, 1 - k))
                p.setBrush(dot)
                p.drawEllipse(QPointF(c.x() + math.cos(angle) * dist, c.y() + math.sin(angle) * dist), 3.2, 3.2)
        draw = max(0.0, min(1.0, (self.finish - 0.3) / 0.45))
        if draw > 0:
            mark = QColor(pal["surface"])
            p.setPen(QPen(mark, 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            s = radius / 30
            if done:
                points = [QPointF(c.x() - 13 * s, c.y() + 1 * s), QPointF(c.x() - 4 * s, c.y() + 10 * s), QPointF(c.x() + 14 * s, c.y() - 9 * s)]
                self._partial(p, points, draw)
            else:
                self._partial(p, [QPointF(c.x(), c.y() - 13 * s), QPointF(c.x(), c.y() + 3 * s)], draw)
                if draw >= 1:
                    p.drawPoint(QPointF(c.x(), c.y() + 13 * s))
        p.end()

    def _glyph(self, p, c, colour, size, bob=0.0):
        p.save()
        p.translate(c.x(), c.y() + bob)
        p.scale(size / 40, size / 40)
        p.translate(-20, -20)
        p.setPen(QPen(colour, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        paint_glyph(p, self.glyph)
        p.restore()

    @staticmethod
    def _partial(p, points, amount):
        lengths = [math.dist((a.x(), a.y()), (b.x(), b.y())) for a, b in zip(points, points[1:])]
        remaining = sum(lengths) * amount
        for (a, b), length in zip(zip(points, points[1:]), lengths):
            if remaining <= 0:
                break
            k = min(1.0, remaining / length)
            p.drawLine(a, QPointF(a.x() + (b.x() - a.x()) * k, a.y() + (b.y() - a.y()) * k))
            remaining -= length


class ColorRule(QWidget):
    """A short four-color rule that draws itself in from the left."""
    def __init__(self, width=72, height=4, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self.progress = 1.0
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(700)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.valueChanged.connect(self._set)

    def _set(self, value):
        self.progress = float(value)
        self.update()

    def play(self):
        if enabled():
            self.anim.stop()
            self.anim.start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        segment = self.width() / 4
        visible = self.width() * self.progress
        h = self.height()
        for i, colour in enumerate(google_colors()):
            start = i * segment
            span = min(segment - 3, visible - start)
            if span > 0:
                p.setBrush(colour)
                p.drawRoundedRect(QRectF(start, 0, span, h), h / 2, h / 2)
        p.end()


class Toast(QFrame):
    """A slide-up notice in the main window, so finished tools can close."""
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.folder = None
        self.setObjectName("toast")
        self.setFixedWidth(440)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 14, 12, 14)
        layout.setSpacing(14)
        self.badge = QLabel()
        self.badge.setObjectName("iconChip")
        self.badge.setFixedSize(40, 40)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignTop)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.title = QLabel()
        self.title.setObjectName("fieldLabel")
        self.title.setStyleSheet("font-size: 14px;")
        self.detail = QLabel()
        self.detail.setObjectName("muted")
        self.detail.setWordWrap(True)
        text.addWidget(self.title)
        text.addWidget(self.detail)
        layout.addLayout(text, 1)
        self.open_button = QPushButton("Open Folder")
        self.open_button.setObjectName("primary")
        self.open_button.setFixedHeight(38)
        self.open_button.clicked.connect(self._open)
        layout.addWidget(self.open_button, 0, Qt.AlignmentFlag.AlignVCenter)
        close = QPushButton("✕")
        close.setObjectName("iconButton")
        close.setFixedSize(28, 28)
        close.setToolTip("Dismiss")
        close.clicked.connect(self.dismiss)
        layout.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)
        self.anim = QPropertyAnimation(self, b"pos", self)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.setDuration(340)
        self.anim.finished.connect(self._after)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.dismiss)
        self.leaving = False
        self.hide()

    def show_message(self, title, detail="", folder=None, tone="green"):
        from .icons import icon
        from .cards import sharp_pixmap, set_tone
        self.folder = folder
        set_tone(self.badge, tone)
        self.badge.setPixmap(sharp_pixmap(icon("check" if tone == "green" else "alert", 44, palette()[tone], 3), 22))
        self.title.setText(title)
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))
        self.open_button.setVisible(folder is not None)
        self.adjustSize()
        self.leaving = False
        end = self._home()
        self.show()
        self.raise_()
        if enabled():
            self.anim.stop()
            self.anim.setStartValue(QPoint(end.x(), self.host.height() + 8))
            self.anim.setEndValue(end)
            self.anim.start()
        else:
            self.move(end)
        self.timer.start(7000)

    def _home(self):
        return QPoint(self.host.width() - self.width() - 28, self.host.height() - self.height() - 28)

    def reposition(self):
        if self.isVisible() and not self.leaving and self.anim.state() != QPropertyAnimation.State.Running:
            self.move(self._home())

    def dismiss(self):
        self.timer.stop()
        if not self.isVisible():
            return
        if enabled():
            self.leaving = True
            self.anim.stop()
            self.anim.setStartValue(self.pos())
            self.anim.setEndValue(QPoint(self.x(), self.host.height() + 8))
            self.anim.start()
        else:
            self.hide()

    def _after(self):
        if self.leaving:
            self.leaving = False
            self.hide()

    def _open(self):
        from .common import reveal
        if self.folder:
            reveal(self.folder)
        self.dismiss()

    def enterEvent(self, event):
        self.timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.isVisible() and not self.leaving:
            self.timer.start(3500)
        super().leaveEvent(event)
