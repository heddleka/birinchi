"""Original animated circular voice visualizer (no third-party artwork)."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QWidget

STATE_COLORS = {
    "idle": (46, 176, 214),
    "listening": (60, 226, 255),
    "thinking": (150, 132, 255),
    "speaking": (57, 214, 255),
    "speaking_done": (46, 176, 214),
    "paused": (255, 190, 100),
    "shutdown": (255, 110, 120),
}


class VoiceVisualizer(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(320, 320)
        self.setObjectName("visualizer")
        self._state = "idle"
        self._color = QColor(*STATE_COLORS["idle"])
        self._target = QColor(*STATE_COLORS["idle"])
        self._level = 0.0
        self._phase = 0.0
        timer = QTimer(self)
        timer.setInterval(40)
        timer.timeout.connect(self._tick)
        timer.start()
        self._timer = timer

    def set_state(self, state: str) -> None:
        self._state = state
        key = state if state in STATE_COLORS else "idle"
        self._target = QColor(*STATE_COLORS[key])

    def set_level(self, level: float) -> None:
        self._level = max(0.0, min(1.0, float(level)))

    def _tick(self) -> None:
        self._phase = (self._phase + 0.035) % (2 * math.pi)
        step = 0.08
        self._color = QColor(
            int(self._color.red() + (self._target.red() - self._color.red()) * step),
            int(self._color.green() + (self._target.green() - self._color.green()) * step),
            int(self._color.blue() + (self._target.blue() - self._color.blue()) * step),
        )
        base = 0.18 if self._state == "listening" else (0.32 if self._state == "speaking" else 0.06)
        if self._state == "thinking":
            base = 0.22
        self._level += (base - self._level) * 0.06
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        width, height = self.width(), self.height()
        cx, cy = width / 2, height / 2
        radius = min(width, height) * 0.32

        glow = QRadialGradient(QPointF(cx, cy), radius * 1.9)
        glow.setColorAt(0.0, QColor(self._color.red(), self._color.green(), self._color.blue, 34))
        glow.setColorAt(0.55, QColor(self._color.red(), self._color.green(), self._color.blue, 10))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.fillRect(self.rect(), QBrush(glow))

        for index in range(3):
            r = radius * (0.82 + index * 0.16)
            pen = QPen(QColor(self._color.red(), self._color.green(), self._color.blue,
                              120 - index * 30), 1.2)
            pen.setStyle(Qt.DashLine)
            painter.setPen(pen)
            painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

        arc_pen = QPen(QColor(self._color.red(), self._color.green(), self._color.blue, 220), 3)
        arc_pen.setCapStyle(Qt.RoundCap)
        painter.setPen(arc_pen)
        rect = QRectF(cx - radius * 1.12, cy - radius * 1.12, radius * 2.24, radius * 2.24)
        start = int((self._phase * 180 / math.pi) * 16)
        painter.drawArc(rect, start, 2200)
        painter.drawArc(rect, start + 2800, 1500)

        ticks = 64
        for index in range(ticks):
            angle = 2 * math.pi * index / ticks + self._phase * 0.25
            wave = 0.5 + 0.5 * math.sin(angle * 6 + self._phase * 3)
            length = 5 + (9 + 16 * wave) * self._level
            inner = radius * 1.24
            outer = inner + length
            alpha = int(70 + 150 * wave)
            painter.setPen(QPen(QColor(self._color.red(), self._color.green(), self._color.blue, alpha),
                                1.6, Qt.SolidLine))
            painter.drawLine(QPointF(cx + math.cos(angle) * inner, cy + math.sin(angle) * inner),
                             QPointF(cx + math.cos(angle) * outer, cy + math.sin(angle) * outer))

        for index in range(3):
            angle = self._phase + index * 2 * math.pi / 3
            orbit = radius * 0.98
            x = cx + math.cos(angle) * orbit
            y = cy + math.sin(angle) * orbit
            painter.setBrush(QBrush(QColor(self._color.red(), self._color.green(), self._color.blue, 210)))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(x, y), 3.2, 3.2)

        # Center emblem: original hex-ring with a stylized B.
        hex_points = []
        for index in range(6):
            angle = math.pi / 6 + index * math.pi / 3
            hex_points.append(QPointF(cx + math.cos(angle) * radius * 0.52,
                                      cy + math.sin(angle) * radius * 0.52))
        painter.setPen(QPen(QColor(self._color.red(), self._color.green(), self._color.blue, 200), 2))
        painter.setBrush(QBrush(QColor(6, 18, 34, 235)))
        painter.drawPolygon(QPolygonF(hex_points))
        font = QFont("Segoe UI", int(max(18, radius * 0.42)), QFont.Bold)
        painter.setFont(font)
        painter.setPen(QColor(235, 252, 255))
        painter.drawText(QRectF(cx - radius * 0.5, cy - radius * 0.5, radius, radius),
                         Qt.AlignCenter, "B")
        painter.end()
