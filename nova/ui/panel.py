"""The chat panel that opens next to the orb."""
from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsDropShadowEffect, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QScrollArea, QToolButton,
                               QVBoxLayout, QWidget)

WIDTH, HEIGHT = 400, 580


class ChatPanel(QWidget):
    send_text = Signal(str)
    mic_clicked = Signal()
    stop_clicked = Signal()
    open_settings = Signal()
    open_memory = Signal()
    open_reminders = Signal()
    new_chat = Signal()

    def __init__(self, name: str):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(WIDTH + 20, HEIGHT + 20)
        self.setWindowTitle(f"{name} assistant")
        self._drag_start = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        card = QFrame(objectName="card")
        shadow = QGraphicsDropShadowEffect(blurRadius=28, offset=QPoint(0, 6))
        shadow.setColor(QColor(0, 0, 0, 160))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 10, 14, 14)
        layout.setSpacing(8)

        # header
        self.header = QFrame(objectName="header")
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(0, 0, 0, 0)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        self.title = QLabel(objectName="title")
        self.set_name(name)
        self.status = QLabel("Ready", objectName="status")
        title_box.addWidget(self.title)
        title_box.addWidget(self.status)
        hl.addLayout(title_box)
        hl.addStretch()
        for icon, tip, signal in (("＋", "New conversation", self.new_chat),
                                  ("🧠", "Memory", self.open_memory),
                                  ("⏰", "Reminders", self.open_reminders),
                                  ("⚙", "Settings", self.open_settings)):
            b = QToolButton(text=icon, toolTip=tip)
            b.clicked.connect(signal.emit)
            hl.addWidget(b)
        close = QToolButton(text="✕", toolTip="Hide (the orb stays)")
        close.clicked.connect(self.hide)
        hl.addWidget(close)
        layout.addWidget(self.header)

        # messages
        self.scroll = QScrollArea(widgetResizable=True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.feed = QWidget()
        self.feed_layout = QVBoxLayout(self.feed)
        self.feed_layout.setContentsMargins(0, 4, 4, 4)
        self.feed_layout.setSpacing(8)
        self.feed_layout.addStretch()
        self.scroll.setWidget(self.feed)
        layout.addWidget(self.scroll, 1)

        # input row
        row = QHBoxLayout()
        row.setSpacing(6)
        self.input = QLineEdit(placeholderText="Ask me anything… or press 🎤")
        self.input.returnPressed.connect(self._send)
        self.mic = QPushButton("🎤", objectName="mic", toolTip="Speak")
        self.mic.clicked.connect(self.mic_clicked.emit)
        self.send_btn = QPushButton("➤", objectName="round", toolTip="Send")
        self.send_btn.clicked.connect(self._send)
        self.stop_btn = QPushButton("■", objectName="stop", toolTip="Stop")
        self.stop_btn.clicked.connect(self.stop_clicked.emit)
        self.stop_btn.hide()
        for b in (self.mic, self.send_btn, self.stop_btn):
            b.setFixedSize(40, 40)
        self.input.setFixedHeight(40)
        row.addWidget(self.input, 1)
        row.addWidget(self.mic)
        row.addWidget(self.send_btn)
        row.addWidget(self.stop_btn)
        layout.addLayout(row)

    # ------------------------------------------------------------- content
    def _send(self):
        text = self.input.text().strip()
        if text:
            self.input.clear()
            self.send_text.emit(text)

    def _add_widget(self, widget, align):
        wrap = QHBoxLayout()
        wrap.setContentsMargins(0, 0, 0, 0)
        if align == "right":
            wrap.addStretch()
        wrap.addWidget(widget)
        if align == "left":
            wrap.addStretch()
        holder = QWidget()
        holder.setLayout(wrap)
        self.feed_layout.insertWidget(self.feed_layout.count() - 1, holder)
        QTimer.singleShot(30, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()))

    def add_message(self, role: str, text: str):
        """role: user | assistant | notice | error"""
        names = {"user": "userBubble", "assistant": "botBubble",
                 "notice": "noticeBubble", "error": "errorBubble"}
        label = QLabel(objectName=names.get(role, "botBubble"))
        label.setWordWrap(True)
        label.setMaximumWidth(int(WIDTH * 0.8))
        label.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
        label.setOpenExternalLinks(True)
        if role == "assistant":
            label.setTextFormat(Qt.MarkdownText)
        else:
            label.setTextFormat(Qt.PlainText)
        label.setText(text)
        self._add_widget(label, "right" if role == "user" else "left")

    def add_event(self, text: str):
        label = QLabel(text, objectName="event")
        label.setWordWrap(True)
        label.setMaximumWidth(int(WIDTH * 0.92))
        label.setTextFormat(Qt.PlainText)
        self.feed_layout.insertWidget(self.feed_layout.count() - 1, label)
        QTimer.singleShot(30, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()))

    def clear(self):
        while self.feed_layout.count() > 1:
            item = self.feed_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def set_busy(self, busy: bool):
        self.stop_btn.setVisible(busy)
        self.send_btn.setVisible(not busy)
        self.status.setText("Working…" if busy else "Ready")

    def set_status(self, text: str):
        self.status.setText(text)

    def set_name(self, name: str):
        self.title.setText(f"<span style='color:#7c5cff'>●</span> {name}")
        self.setWindowTitle(f"{name} assistant")

    # ------------------------------------------------------------ placement
    def show_near(self, orb_rect: QRect):
        screen = (QApplication.screenAt(orb_rect.center()) or QApplication.primaryScreen()).availableGeometry()
        w, h = self.width(), self.height()
        x = orb_rect.left() - w + 6
        if x < screen.left():
            x = orb_rect.right() - 6
        y = orb_rect.bottom() - h + 10
        y = max(screen.top(), min(y, screen.bottom() - h))
        x = max(screen.left(), min(x, screen.right() - w))
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    # drag by the header
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.header.geometry().contains(
                self.header.parentWidget().mapFrom(self, e.position().toPoint())):
            self._drag_start = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self._drag_start is not None:
            self.move(e.globalPosition().toPoint() - self._drag_start)

    def mouseReleaseEvent(self, _e):
        self._drag_start = None

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)
