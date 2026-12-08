"""The floating orb: always on top, draggable, animated by state."""
import math

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication, QWidget

from .theme import ORB_COLORS

SIZE = 92      # window size (includes the glow)
CORE = 56      # orb diameter


class Orb(QWidget):
    clicked = Signal()
    menu_requested = Signal(QPoint)
    moved = Signal(int, int)

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(SIZE, SIZE)
        self.setWindowTitle("Nova orb")
        self.setCursor(Qt.PointingHandCursor)
        self.state = "idle"
        self.phase = 0.0
        self._press_pos = None
        self._dragging = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)
        self.setToolTip("Click to chat · drag to move · right-click for menu")

    def set_state(self, state: str):
        self.state = state if state in ORB_COLORS else "idle"
        self.update()

    def place(self, x: int, y: int):
        screen = QApplication.primaryScreen().availableGeometry()
        if x < 0 or y < 0:
            x, y = screen.right() - SIZE - 24, screen.bottom() - SIZE - 80
        x = max(screen.left(), min(x, screen.right() - SIZE))
        y = max(screen.top(), min(y, screen.bottom() - SIZE))
        self.move(x, y)

    # ------------------------------------------------------------ animation
    def _tick(self):
        speed = {"idle": 0.05, "thinking": 0.16, "listening": 0.22, "alert": 0.12}[self.state]
        self.phase = (self.phase + speed) % (math.pi * 200)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        inner, outer = (QColor(c) for c in ORB_COLORS[self.state])
        c = SIZE / 2
        pulse = (math.sin(self.phase) + 1) / 2          # 0..1

        # glow
        glow_r = CORE / 2 + 8 + pulse * (10 if self.state != "idle" else 5)
        glow = QRadialGradient(c, c, glow_r)
        g1 = QColor(outer)
        g1.setAlpha(int(110 + 60 * pulse))
        g2 = QColor(outer)
        g2.setAlpha(0)
        glow.setColorAt(0.55, g1)
        glow.setColorAt(1.0, g2)
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QRectF(c - glow_r, c - glow_r, glow_r * 2, glow_r * 2))

        # core sphere
        r = CORE / 2 + (pulse * 2 if self.state == "listening" else 0)
        core = QRadialGradient(c - r * 0.3, c - r * 0.35, r * 1.4)
        core.setColorAt(0.0, QColor("#ffffff"))
        core.setColorAt(0.18, inner)
        core.setColorAt(1.0, outer.darker(160))
        p.setBrush(core)
        p.drawEllipse(QRectF(c - r, c - r, r * 2, r * 2))

        # thinking: spinning arc
        if self.state == "thinking":
            pen = QPen(QColor("#ffffff"), 3, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            rect = QRectF(c - r - 6, c - r - 6, (r + 6) * 2, (r + 6) * 2)
            p.drawArc(rect, int(-self.phase * 180 / math.pi * 16 * 2), 90 * 16)
        # listening: sound bars
        if self.state == "listening":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 230))
            for i in range(5):
                h = 6 + 14 * abs(math.sin(self.phase * 1.3 + i * 0.9))
                x = c - 14 + i * 7
                p.drawRoundedRect(QRectF(x - 2, c - h / 2, 4, h), 2, 2)
        # alert: dot
        if self.state == "alert":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QRectF(c + r * 0.45, c - r * 0.95, 12, 12))
        p.end()

    # ---------------------------------------------------------------- mouse
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press_pos = e.globalPosition().toPoint()
            self._win_start = self.pos()
            self._dragging = False
        elif e.button() == Qt.RightButton:
            self.menu_requested.emit(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self._press_pos is None:
            return
        delta = e.globalPosition().toPoint() - self._press_pos
        if delta.manhattanLength() > 5:
            self._dragging = True
        if self._dragging:
            self.move(self._win_start + delta)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self._press_pos is None:
            return
        if self._dragging:
            self.moved.emit(self.x(), self.y())
        else:
            self.clicked.emit()
        self._press_pos = None
        self._dragging = False
