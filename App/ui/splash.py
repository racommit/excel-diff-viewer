"""Frameless splash window with animated loading bar."""

from PyQt5.QtCore import QPropertyAnimation, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QApplication, QWidget

from App.ui.icons import logo_pixmap


class SplashScreen(QWidget):
    W, H, PAD = 520, 320, 24            # PAD leaves room for the drop shadow

    def __init__(self, family="Segoe UI"):
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.family = family
        self.resize(self.W + 2 * self.PAD, self.H + 2 * self.PAD)
        self.value = 0.0          # shown progress (0-100), eased towards target
        self.target = 0.0
        self.text = "Starting…"
        self.logo = logo_pixmap(76)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.center().x() - self.width() // 2, screen.center().y() - self.height() // 2)

    # -- API
    def set_progress(self, percent: float, text: str, min_ms: int = 0):
        self.target = float(percent)
        self.text = text
        self.update()
        deadline = QTimer()
        deadline.setSingleShot(True)
        deadline.start(min_ms)
        while deadline.isActive() or (self.target - self.value) > 0.5:
            QApplication.processEvents()
            if not deadline.isActive() and (self.target - self.value) <= 0.5:
                break

    def finish(self, window=None, fade_ms=220):
        self.timer.stop()
        if window is not None:
            window.show()
        self.fade = QPropertyAnimation(self, b"windowOpacity")
        self.fade.setDuration(fade_ms)
        self.fade.setStartValue(1.0)
        self.fade.setEndValue(0.0)
        self.fade.finished.connect(self.close)
        self.fade.start()

    def _tick(self):
        if self.value < self.target:
            self.value += max((self.target - self.value) * 0.12, 0.35)
            self.value = min(self.value, self.target)
        self.update()

    # -- painting
    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        card = QRectF(self.PAD, self.PAD, self.W, self.H)
        for i in range(10, 0, -1):                       # soft shadow
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(15, 23, 42, 5))
            p.drawRoundedRect(card.adjusted(-i, -i + 6, i, i + 6), 22 + i, 22 + i)
        path = QPainterPath()
        path.addRoundedRect(card, 22, 22)
        p.fillPath(path, QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#E5E7EB"), 1))
        p.drawPath(path)

        p.drawPixmap(int(card.center().x() - 38), int(card.top() + 44), self.logo)
        title = QFont(self.family, 17)
        title.setWeight(QFont.DemiBold)
        p.setFont(title)
        p.setPen(QColor("#111827"))
        p.drawText(QRectF(card.left(), card.top() + 132, card.width(), 34), Qt.AlignCenter, "Excel Compare")
        sub = QFont(self.family, 9)
        p.setFont(sub)
        p.setPen(QColor("#6B7280"))
        p.drawText(QRectF(card.left(), card.top() + 164, card.width(), 22), Qt.AlignCenter,
                   "Change Tracking System")

        bar = QRectF(card.left() + 70, card.top() + 224, card.width() - 140, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#EEF0F4"))
        p.drawRoundedRect(bar, 3, 3)
        fill = QRectF(bar.left(), bar.top(), max(bar.width() * self.value / 100.0, 6), bar.height())
        p.setBrush(QColor("#4F46E5"))
        p.drawRoundedRect(fill, 3, 3)
        small = QFont(self.family, 8)
        p.setFont(small)
        p.setPen(QColor("#6B7280"))
        p.drawText(QRectF(card.left() + 70, card.top() + 238, card.width() - 140, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   self.text)
        p.drawText(QRectF(card.left() + 70, card.top() + 238, card.width() - 140, 20), Qt.AlignRight | Qt.AlignVCenter,
                   f"{int(self.value)}%")
        p.setPen(QColor("#9CA3AF"))
        p.drawText(QRectF(card.left(), card.bottom() - 30, card.width(), 20), Qt.AlignCenter,
                   "Original files are opened read-only and never modified")
