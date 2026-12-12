"""Floating toast notifications inside the EON window."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

from ..theme import C, font, qcolor
from ..icons import pixmap
from .widgets import elide

KIND_COLORS = {"success": C.GREEN, "error": C.RED, "info": C.ACCENT_LIGHT}
KIND_ICONS = {"success": "check", "error": "x", "info": "sparkle"}


class Toast(QWidget):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._text = ""
        self._kind = "info"
        self._color = C.ACCENT_LIGHT
        self.hide()

    def set_message(self, text: str, kind: str) -> None:
        self._text = text
        self._kind = kind if kind in KIND_COLORS else "info"
        self._color = KIND_COLORS[self._kind]
        f = font(12, QFont.Weight.Medium)
        fm = QFontMetrics(f)
        width = min(420, fm.horizontalAdvance(text) + 58)
        self._text = elide(text, f, width - 52)
        self.setFixedSize(width, 46)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(QColor("#2C303A"), 1))
        p.setBrush(QColor("#171A21"))
        p.drawRoundedRect(rect, 12, 12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qcolor(self._color, 0.16))
        p.drawEllipse(QRectF(13, 12, 22, 22))
        p.drawPixmap(16, 15, pixmap(KIND_ICONS[self._kind], self._color, 16))
        p.setFont(font(12, QFont.Weight.Medium))
        p.setPen(QColor(C.TEXT))
        p.drawText(QRectF(45, 0, self.width() - 56, self.height()),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self._text)
        p.end()


class ToastManager:
    """Single reusable toast with slide + fade animations."""

    def __init__(self, parent: QWidget) -> None:
        self.parent = parent
        self.toast = Toast(parent)
        self.effect = QGraphicsOpacityEffect(self.toast)
        self.effect.setOpacity(0.0)
        self.toast.setGraphicsEffect(self.effect)
        self.pos_anim = QPropertyAnimation(self.toast, b"pos", self.toast)
        self.pos_anim.setDuration(180)
        self.pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.fade_anim = QPropertyAnimation(self.effect, b"opacity", self.toast)
        self.fade_anim.setDuration(150)
        self.hide_timer = QTimer(self.toast)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self._dismiss)

    def _target(self) -> QPoint:
        return QPoint(self.parent.width() - self.toast.width() - 24,
                      self.parent.height() - self.toast.height() - 22)

    def show(self, text: str, kind: str = "info") -> None:
        self.toast.set_message(text, kind)
        self.hide_timer.stop()
        self.pos_anim.stop()
        self.fade_anim.stop()
        target = self._target()
        self.toast.move(target.x(), target.y() + 14)
        self.toast.show()
        self.toast.raise_()
        self.pos_anim.setStartValue(QPoint(target.x(), target.y() + 14))
        self.pos_anim.setEndValue(target)
        self.pos_anim.start()
        self.fade_anim.setStartValue(self.effect.opacity())
        self.fade_anim.setEndValue(1.0)
        self.fade_anim.start()
        self.hide_timer.start(2900)

    def _dismiss(self) -> None:
        if not self.toast.isVisible():
            return
        target = self._target()
        self.fade_anim.stop()
        self.fade_anim.setStartValue(self.effect.opacity())
        self.fade_anim.setEndValue(0.0)
        self.fade_anim.start()
        self.pos_anim.stop()
        self.pos_anim.setStartValue(self.toast.pos())
        self.pos_anim.setEndValue(QPoint(target.x(), target.y() + 10))
        self.pos_anim.start()
        QTimer.singleShot(180, self.toast.hide)

    def reposition(self) -> None:
        if self.toast.isVisible():
            self.toast.move(self._target())
