"""Click-to-record global shortcut field with keycap rendering."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .. import combo as combo_util
from ..theme import C, font, qcolor

_MODIFIER_KEYS = {
    Qt.Key.Key_Control: "ctrl",
    Qt.Key.Key_Shift: "shift",
    Qt.Key.Key_Alt: "alt",
    Qt.Key.Key_Meta: "meta",
}

_SPECIAL_KEYS = {
    Qt.Key.Key_Space: "space",
    Qt.Key.Key_Return: "enter",
    Qt.Key.Key_Enter: "enter",
    Qt.Key.Key_Tab: "tab",
    Qt.Key.Key_Backspace: "backspace",
    Qt.Key.Key_Delete: "delete",
    Qt.Key.Key_Insert: "insert",
    Qt.Key.Key_Home: "home",
    Qt.Key.Key_End: "end",
    Qt.Key.Key_PageUp: "pageup",
    Qt.Key.Key_PageDown: "pagedown",
    Qt.Key.Key_Up: "up",
    Qt.Key.Key_Down: "down",
    Qt.Key.Key_Left: "left",
    Qt.Key.Key_Right: "right",
    Qt.Key.Key_CapsLock: "capslock",
    Qt.Key.Key_NumLock: "numlock",
    Qt.Key.Key_ScrollLock: "scrolllock",
    Qt.Key.Key_Print: "printscreen",
    Qt.Key.Key_Pause: "pause",
    Qt.Key.Key_Minus: "minus",
    Qt.Key.Key_Equal: "equal",
    Qt.Key.Key_Comma: "comma",
    Qt.Key.Key_Period: "period",
    Qt.Key.Key_Slash: "slash",
    Qt.Key.Key_Semicolon: "semicolon",
    Qt.Key.Key_Apostrophe: "quote",
    Qt.Key.Key_BracketLeft: "bracketleft",
    Qt.Key.Key_BracketRight: "bracketright",
    Qt.Key.Key_Backslash: "backslash",
    Qt.Key.Key_QuoteLeft: "grave",
}


def _key_token(event) -> str:
    key = event.key()
    if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
        return chr(key).lower()
    if Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
        return chr(key)
    if Qt.Key.Key_F1 <= key <= Qt.Key.Key_F35:
        return f"f{key - Qt.Key.Key_F1 + 1}"
    if key in _MODIFIER_KEYS:
        return _MODIFIER_KEYS[key]
    return _SPECIAL_KEYS.get(key, "")


def _modifiers(event) -> list[str]:
    mods = event.modifiers()
    result: list[str] = []
    if mods & Qt.KeyboardModifier.ControlModifier:
        result.append("ctrl")
    if mods & Qt.KeyboardModifier.AltModifier:
        result.append("alt")
    if mods & Qt.KeyboardModifier.ShiftModifier:
        result.append("shift")
    if mods & Qt.KeyboardModifier.MetaModifier:
        result.append("meta")
    return result


class HotkeyField(QWidget):
    captured = Signal(str)
    capture_started = Signal()
    capture_finished = Signal()
    rejected = Signal(str)

    def __init__(self, combo: str = "", width: int = 176, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._combo = combo_util.normalize(combo)
        self._capturing = False
        self._preview = ""
        self._hover = False
        self._error = False
        self._error_timer = QTimer(self)
        self._error_timer.setSingleShot(True)
        self._error_timer.timeout.connect(self._clear_error)
        self.setFixedSize(width, 34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip("Click, then press the shortcut you want")

    # ------------------------------------------------------------------- state
    def combo(self) -> str:
        return self._combo

    def set_combo(self, combo: str) -> None:
        self._combo = combo_util.normalize(combo)
        self.update()

    def flash_error(self) -> None:
        self._error = True
        self._error_timer.start(900)
        self.update()

    def _clear_error(self) -> None:
        self._error = False
        self.update()

    def is_capturing(self) -> bool:
        return self._capturing

    # ----------------------------------------------------------------- capture
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and not self._capturing:
            self._begin_capture()
        event.accept()

    def _begin_capture(self) -> None:
        self._capturing = True
        self._preview = ""
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self.grabKeyboard()
        self.capture_started.emit()
        self.update()

    def _end_capture(self) -> None:
        if not self._capturing:
            return
        self._capturing = False
        self._preview = ""
        self.releaseKeyboard()
        self.capture_finished.emit()
        self.update()

    def cancel_capture(self) -> None:
        self._end_capture()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if not self._capturing:
            super().keyPressEvent(event)
            return
        if event.isAutoRepeat():
            return
        key = event.key()
        if key == Qt.Key.Key_Escape and not _modifiers(event):
            self._end_capture()
            return
        if key in _MODIFIER_KEYS:
            mods = _modifiers(event)
            token = _MODIFIER_KEYS[key]
            if token not in mods:
                mods.append(token)
            self._preview = combo_util.format_combo("+".join(mods))
            self.update()
            return
        token = _key_token(event)
        if not token:
            self.rejected.emit("That key can't be used as a shortcut")
            self.flash_error()
            return
        combo = combo_util.normalize("+".join(_modifiers(event) + [token]))
        if not combo:
            return
        self._end_capture()
        self.captured.emit(combo)

    def keyReleaseEvent(self, event) -> None:  # noqa: N802
        if self._capturing and event.key() in _MODIFIER_KEYS:
            mods = _modifiers(event)
            if mods:
                self._preview = combo_util.format_combo("+".join(mods))
            else:
                self._preview = ""
            self.update()
        else:
            super().keyReleaseEvent(event)

    def focusOutEvent(self, event) -> None:  # noqa: N802
        if self._capturing:
            self._end_capture()
        super().focusOutEvent(event)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()

    # ------------------------------------------------------------------- paint
    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        if self._error:
            border = qcolor(C.RED, 0.8)
            bg = qcolor(C.RED, 0.05)
        elif self._capturing:
            border = qcolor(C.ACCENT, 0.85)
            bg = qcolor(C.ACCENT, 0.07)
        elif self._hover:
            border = QColor("#343846")
            bg = QColor(C.SURFACE_3)
        else:
            border = QColor("#232730")
            bg = QColor(C.SURFACE_2)
        p.setPen(QPen(border, 1))
        p.setBrush(bg)
        p.drawRoundedRect(rect, 9, 9)

        if self._capturing:
            text = self._preview or "Press shortcut…"
            p.setFont(font(12, QFont.Weight.Medium))
            p.setPen(QColor(C.ACCENT_LIGHT if self._preview else C.TEXT_DIM))
            p.drawText(QRectF(12, 0, self.width() - 24, self.height()),
                       int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text)
            p.end()
            return

        if not self._combo:
            p.setFont(font(12))
            p.setPen(QColor(C.TEXT_FAINT))
            p.drawText(QRectF(12, 0, self.width() - 24, self.height()),
                       int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), "Not set")
            p.end()
            return

        parts = combo_util.tokens(self._combo)
        display = [combo_util.display_token(t) for t in parts]
        key_font = font(11, QFont.Weight.DemiBold)
        fm = QFontMetrics(key_font)
        cap_h = 22.0
        widths = [max(20.0, fm.horizontalAdvance(t) + 13) for t in display]
        gap = 4.0
        total = sum(widths) + gap * (len(widths) - 1)
        available = self.width() - 20
        x = max(10.0, self.width() - 10.0 - total)
        if total > available:
            scale = available / total
            widths = [w * scale for w in widths]
            gap = 3.0
        y = (self.height() - cap_h) / 2
        for text, w in zip(display, widths):
            cap = QRectF(x, y, w, cap_h)
            p.setPen(QPen(QColor("#2B303B"), 1))
            p.setBrush(QColor("#1B1F27"))
            p.drawRoundedRect(cap, 5.5, 5.5)
            p.setFont(key_font)
            p.setPen(QColor(C.TEXT))
            p.drawText(cap, int(Qt.AlignmentFlag.AlignCenter), text)
            x += w + gap
        p.end()
