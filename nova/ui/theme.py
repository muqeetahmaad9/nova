"""Colours and styles for the whole interface."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QRadialGradient

BG = "#12131a"
CARD = "#1b1d27"
CARD_2 = "#242737"
BORDER = "#2e3246"
TEXT = "#e9eaf2"
MUTED = "#8a8fa8"
ACCENT = "#7c5cff"
ACCENT_2 = "#00d4ff"
GREEN = "#19e08b"
ORANGE = "#ffb547"
RED = "#ff5c7a"

# Orb colours per state: (inner, outer)
ORB_COLORS = {
    "idle": ("#b9a6ff", ACCENT),
    "thinking": ("#9ff0ff", ACCENT_2),
    "listening": ("#b8ffe0", GREEN),
    "alert": ("#ffd0da", RED),
}

STYLE = f"""
* {{ font-family: 'Segoe UI', 'Segoe UI Emoji', sans-serif; font-size: 10pt; color: {TEXT}; }}
QFrame#card {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 18px; }}
QFrame#header {{ background: transparent; }}
QLabel#title {{ font-size: 12pt; font-weight: 600; }}
QLabel#status {{ color: {MUTED}; font-size: 9pt; }}
QLabel#event {{ color: {MUTED}; font-size: 8.5pt; padding: 1px 6px; }}
QLabel#userBubble {{ background: {ACCENT}; border-radius: 14px; padding: 8px 12px; }}
QLabel#botBubble {{ background: {CARD_2}; border-radius: 14px; padding: 8px 12px; }}
QLabel#noticeBubble {{ background: #3a2a10; border: 1px solid {ORANGE}; border-radius: 14px; padding: 8px 12px; }}
QLabel#errorBubble {{ background: #3a1420; border: 1px solid {RED}; border-radius: 14px; padding: 8px 12px; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QLineEdit {{ background: {CARD_2}; border: 1px solid {BORDER}; border-radius: 20px;
             padding: 8px 14px; selection-background-color: {ACCENT}; }}
QLineEdit:focus {{ border: 1px solid {ACCENT}; }}
QToolButton {{ background: transparent; border: none; border-radius: 15px; padding: 4px;
               font-size: 12pt; min-width: 26px; min-height: 26px; }}
QToolButton:hover {{ background: {CARD_2}; }}
QPushButton#round {{ background: {ACCENT}; border: none; border-radius: 20px;
                     padding: 0; font-size: 12pt; }}
QPushButton#round:hover {{ background: #9479ff; }}
QPushButton#mic {{ background: {CARD_2}; border: 1px solid {BORDER}; border-radius: 20px;
                   padding: 0; font-size: 12pt; }}
QPushButton#mic:hover {{ border: 1px solid {GREEN}; }}
QPushButton#stop {{ background: {RED}; border: none; border-radius: 20px;
                    padding: 0; font-size: 11pt; }}
QDialog {{ background: {BG}; }}
QPushButton {{ background: {CARD_2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px 16px; }}
QPushButton:hover {{ border: 1px solid {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; border: none; }}
QPushButton#danger {{ background: {RED}; border: none; }}
QPlainTextEdit, QListWidget, QComboBox {{ background: {CARD}; border: 1px solid {BORDER};
    border-radius: 8px; padding: 6px; }}
QPlainTextEdit {{ font-family: Consolas, 'Cascadia Mono', monospace; }}
QListWidget::item {{ padding: 6px; border-bottom: 1px solid {BORDER}; }}
QListWidget::item:selected {{ background: {CARD_2}; }}
QCheckBox {{ spacing: 8px; }}
QMenu {{ background: {CARD}; border: 1px solid {BORDER}; padding: 6px; border-radius: 8px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {CARD_2}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 8px; }}
"""


def orb_icon(size: int = 64) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    g = QRadialGradient(size * 0.38, size * 0.35, size * 0.6)
    g.setColorAt(0, QColor(ORB_COLORS["idle"][0]))
    g.setColorAt(1, QColor(ORB_COLORS["idle"][1]))
    p.setBrush(g)
    p.setPen(Qt.NoPen)
    p.drawEllipse(2, 2, size - 4, size - 4)
    p.end()
    return QIcon(pix)
