"""Reusable premium UI components: cards, buttons, switches, timeline."""
from __future__ import annotations

import math

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QAbstractButton, QLabel, QSizePolicy, QWidget

from ..icons import pixmap
from ..theme import C, display_font, font, mix, qcolor


def label(
    text: str,
    size: int = 13,
    color: str = C.TEXT_DIM,
    weight: QFont.Weight = QFont.Weight.Normal,
    parent: QWidget | None = None,
) -> QLabel:
    lbl = QLabel(text, parent)
    lbl.setFont(font(size, weight))
    lbl.setStyleSheet(f"color: {color}; background: transparent;")
    return lbl


def elide(text: str, f: QFont, width: int) -> str:
    return QFontMetrics(f).elidedText(text, Qt.TextElideMode.ElideRight, max(10, width))


class Card(QWidget):
    """Flat rounded surface with a hairline border and a whisper of sheen."""

    def __init__(self, parent: QWidget | None = None, radius: int = 16,
                 fill: str = C.SURFACE, border: str = "#1E212A") -> None:
        super().__init__(parent)
        self.radius = radius
        self.fill = fill
        self.border = border
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, self.radius, self.radius)
        p.fillPath(path, QColor(self.fill))
        sheen = QLinearGradient(QPointF(0, 0), QPointF(0, min(self.height(), 90)))
        sheen.setColorAt(0.0, QColor(255, 255, 255, 7))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillPath(path, sheen)
        p.setPen(QPen(QColor(self.border), 1))
        p.drawPath(path)
        p.end()


class AnimatedButton(QAbstractButton):
    """Flat button with smooth hover interpolation and tinted SVG icon."""

    def __init__(
        self,
        text: str = "",
        icon_name: str | None = None,
        kind: str = "secondary",
        height: int = 38,
        radius: int = 10,
        font_size: int = 13,
        weight: QFont.Weight = QFont.Weight.DemiBold,
        icon_size: int = 17,
        min_width: int = 0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._label = text
        self._icon_name = icon_name
        self.kind = kind
        self.radius = radius
        self.font_size = font_size
        self.weight = weight
        self.icon_size = icon_size
        self._hover = 0.0
        self._anim: QVariantAnimation | None = None
        self.setFixedHeight(height)
        self.setMinimumWidth(min_width)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFont(font(font_size, weight))

    # ------------------------------------------------------------------ paint
    def _palette(self) -> tuple[QColor | None, QColor | None, QColor]:
        h = self._hover
        if self.kind == "primary":
            return None, None, QColor("#FFFFFF")
        if self.kind == "ghost":
            bg = mix(QColor(255, 255, 255, 0), QColor(255, 255, 255, 14), h)
            return bg, QColor(255, 255, 255, 0), mix(C.TEXT_FAINT, C.TEXT, h) if self.isEnabled() else qcolor(C.TEXT_FAINT)
        if self.kind == "soft":
            bg = mix(qcolor(C.ACCENT, 0.12), qcolor(C.ACCENT, 0.20), h)
            return bg, qcolor(C.ACCENT, 0.22), QColor(C.ACCENT_LIGHT)
        if self.kind == "danger":
            bg = mix(qcolor(C.RED, 0.09), qcolor(C.RED, 0.16), h)
            return bg, qcolor(C.RED, 0.18), QColor(C.RED_LIGHT)
        if self.kind == "danger-solid":
            return None, None, QColor("#FFFFFF")
        # secondary
        bg = mix(C.SURFACE_2, C.HOVER, h)
        return bg, mix("#262A34", "#353A47", h), QColor(C.TEXT)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg, border, fg = self._palette()
        pressed = self.isDown()

        if not self.isEnabled():
            p.setOpacity(0.42)

        if self.kind in ("primary", "danger-solid"):
            grad = QLinearGradient(QPointF(0, 0), QPointF(0, rect.height()))
            if self.kind == "primary":
                top = mix(C.ACCENT_LIGHT, "#FFFFFF", 0.10 * self._hover)
                bottom = mix(C.ACCENT, "#FFFFFF", 0.05 * self._hover)
            else:
                top = mix(C.RED_LIGHT, "#FFFFFF", 0.10 * self._hover)
                bottom = mix(C.RED_DEEP, "#FFFFFF", 0.04 * self._hover)
            if pressed:
                top, bottom = bottom, top
            grad.setColorAt(0.0, top)
            grad.setColorAt(1.0, bottom)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
        else:
            p.setPen(QPen(border, 1) if border and border.alpha() > 0 else Qt.PenStyle.NoPen)
            p.setBrush(bg if bg else Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, self.radius, self.radius)

        icon_color = fg.name()
        if self.kind == "primary" or self.kind == "danger-solid":
            icon_color = "#FFFFFF"
        gap = 8 if (self._icon_name and self._label) else 0
        text_font = font(self.font_size, self.weight)
        fm = QFontMetrics(text_font)
        text_w = fm.horizontalAdvance(self._label) if self._label else 0
        icon_w = self.icon_size if self._icon_name else 0
        total = icon_w + gap + text_w
        x = (self.width() - total) / 2
        cy = self.height() / 2 + (1 if pressed else 0)
        if self._icon_name:
            pm = pixmap(self._icon_name, icon_color, self.icon_size)
            p.drawPixmap(QPointF(x, cy - self.icon_size / 2), pm)
            x += icon_w + gap
        if self._label:
            p.setFont(text_font)
            p.setPen(fg)
            text_rect = QRectF(x, 0, text_w + 4, self.height() + (1 if pressed else 0))
            p.drawText(text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self._label)
        p.end()

    def sizeHint(self) -> QSize:  # noqa: N802
        fm = QFontMetrics(font(self.font_size, self.weight))
        width = 32
        if self._icon_name:
            width += self.icon_size
        if self._icon_name and self._label:
            width += 8
        if self._label:
            width += fm.horizontalAdvance(self._label)
        return QSize(max(width, self.minimumWidth()), self.height())

    # ---------------------------------------------------------------- hover fx
    def setText(self, text: str) -> None:  # noqa: N802
        self._label = text
        self.updateGeometry()
        self.update()

    def set_icon(self, name: str) -> None:
        self._icon_name = name
        self.update()

    def _animate_hover(self, target: float) -> None:
        if self._anim is not None:
            self._anim.stop()
        anim = QVariantAnimation(self)
        anim.setDuration(130)
        anim.setStartValue(self._hover)
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(self._on_hover_value)
        anim.start()
        self._anim = anim

    def _on_hover_value(self, value) -> None:
        self._hover = float(value)
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        if self.isEnabled():
            self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._animate_hover(0.0)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        super().mousePressEvent(event)
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        super().mouseReleaseEvent(event)
        self.update()


class IconButton(AnimatedButton):
    def __init__(self, icon_name: str, size: int = 30, icon_size: int = 16,
                 kind: str = "ghost", tooltip: str = "", parent: QWidget | None = None) -> None:
        super().__init__("", icon_name, kind=kind, height=size, radius=max(7, size // 4),
                         icon_size=icon_size, parent=parent)
        self.setFixedWidth(size)
        if tooltip:
            self.setToolTip(tooltip)


class RecordButton(QWidget):
    """Large animated record control with a soft pulse while recording."""

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None, diameter: int = 112) -> None:
        super().__init__(parent)
        self._diameter = diameter
        self.setFixedSize(diameter, diameter)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Start recording (F9)")
        self._hover = 0.0
        self._hover_anim: QVariantAnimation | None = None
        self._pulse = 0.0
        self._pulse_anim = QVariantAnimation(self)
        self._pulse_anim.setStartValue(0.0)
        self._pulse_anim.setEndValue(1.0)
        self._pulse_anim.setDuration(2200)
        self._pulse_anim.setLoopCount(-1)
        self._pulse_anim.valueChanged.connect(self._on_pulse)
        self._mode = "idle"
        self._pressed = False

    def set_diameter(self, diameter: int) -> None:
        self._diameter = diameter
        self.setFixedSize(diameter, diameter)
        self.update()

    def set_mode(self, mode: str) -> None:
        if mode == self._mode:
            return
        self._mode = mode
        if mode == "recording":
            self._pulse_anim.start()
            self.setToolTip("Stop recording (F10)")
        elif mode == "paused":
            self._pulse_anim.stop()
            self._pulse = 0.0
            self.setToolTip("Paused — stop recording (F10)")
        else:
            self._pulse_anim.stop()
            self._pulse = 0.0
            self.setToolTip("Start recording (F9)")
        self.update()

    def _on_pulse(self, value) -> None:
        self._pulse = float(value)
        self.update()

    def _animate_hover(self, target: float) -> None:
        if self._hover_anim is not None:
            self._hover_anim.stop()
        anim = QVariantAnimation(self)
        anim.setDuration(150)
        anim.setStartValue(self._hover)
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(self._set_hover)
        anim.start()
        self._hover_anim = anim

    def _set_hover(self, value) -> None:
        self._hover = float(value)
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._animate_hover(0.0)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._pressed:
            self._pressed = False
            self.update()
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx = self.width() / 2
        cy = self.height() / 2
        base_r = self.width() / 2 - 12
        active = self._mode in ("recording", "paused")

        if self._mode == "recording":
            glow = QRadialGradient(QPointF(cx, cy), base_r * 1.55)
            glow.setColorAt(0.0, qcolor(C.RED, 0.28))
            glow.setColorAt(0.55, qcolor(C.RED, 0.10))
            glow.setColorAt(1.0, qcolor(C.RED, 0.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QPointF(cx, cy), base_r * 1.55, base_r * 1.55)
            for offset in (0.0, 0.5):
                phase = (self._pulse + offset) % 1.0
                ring_r = base_r * (0.98 + phase * 0.34)
                alpha = (1.0 - phase) * 0.30
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(qcolor(C.RED, alpha), 1.6))
                p.drawEllipse(QPointF(cx, cy), ring_r, ring_r)
        else:
            soft = QRadialGradient(QPointF(cx, cy), base_r * 1.5)
            tint = C.RED if self._hover > 0.3 else C.ACCENT
            soft.setColorAt(0.0, qcolor(tint, 0.12 + 0.08 * self._hover))
            soft.setColorAt(1.0, qcolor(tint, 0.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(soft)
            p.drawEllipse(QPointF(cx, cy), base_r * 1.5, base_r * 1.5)

        r = base_r - (2 if self._pressed else 0)
        rect = QRectF(cx - r, cy - r, r * 2, r * 2)
        grad = QLinearGradient(QPointF(0, cy - r), QPointF(0, cy + r))
        if self._mode == "paused":
            grad.setColorAt(0.0, QColor("#FFC46B"))
            grad.setColorAt(1.0, QColor("#E8963A"))
        else:
            grad.setColorAt(0.0, mix("#FF6E7B", "#FFB0B7", 0.16 * self._hover))
            grad.setColorAt(0.55, QColor(C.RED))
            grad.setColorAt(1.0, QColor(C.RED_DEEP))
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        p.setBrush(grad)
        p.drawEllipse(rect)

        inner = QColor(255, 255, 255, 244)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(inner)
        if self._mode == "recording":
            side = r * 0.52
            p.drawRoundedRect(QRectF(cx - side / 2, cy - side / 2, side, side), side * 0.22, side * 0.22)
        elif self._mode == "paused":
            bar_w = r * 0.16
            bar_h = r * 0.5
            p.drawRoundedRect(QRectF(cx - bar_w * 1.3, cy - bar_h / 2, bar_w, bar_h), bar_w / 2, bar_w / 2)
            p.drawRoundedRect(QRectF(cx + bar_w * 0.3, cy - bar_h / 2, bar_w, bar_h), bar_w / 2, bar_w / 2)
        else:
            dot = r * 0.62
            p.drawEllipse(QPointF(cx, cy), dot, dot)
        p.end()


class ToggleSwitch(QAbstractButton):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(42, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pos = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.toggled.connect(self._slide)

    def _slide(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def _on_anim(self, value) -> None:
        self._pos = float(value)
        self.update()

    def setChecked(self, checked: bool) -> None:  # noqa: N802
        super().setChecked(checked)
        self._pos = 1.0 if checked else 0.0
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        track = mix("#23262F", C.ACCENT, self._pos)
        p.setPen(QPen(mix("#2C303A", C.ACCENT_LIGHT, self._pos), 1))
        p.setBrush(track)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        knob = 9.0
        x = 4 + self._pos * (self.width() - 2 * knob - 8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF") if self.isChecked() else QColor("#C9CEDA"))
        p.drawEllipse(QPointF(x + knob, self.height() / 2), knob, knob)
        p.end()


class Segmented(QWidget):
    """Compact segmented control for playback speed."""

    changed = Signal(object)

    def __init__(self, options: list[tuple[str, object]], height: int = 34, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.options = options
        self._current = options[0][1] if options else None
        self._hover_index = -1
        self.setFixedHeight(height)
        self.setMinimumWidth(len(options) * 46 + 8)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

    def setEnabled(self, enabled: bool) -> None:  # noqa: N802
        super().setEnabled(enabled)
        self.update()

    def set_value(self, value: object) -> None:
        self._current = value
        self.update()

    def value(self) -> object:
        return self._current

    def _index_at(self, x: float) -> int:
        if not self.options:
            return -1
        seg = (self.width() - 8) / len(self.options)
        idx = int((x - 4) // seg)
        return idx if 0 <= idx < len(self.options) else -1

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        idx = self._index_at(event.position().x())
        if idx != self._hover_index:
            self._hover_index = idx
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_index = -1
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        idx = self._index_at(event.position().x())
        if idx >= 0:
            value = self.options[idx][1]
            if value != self._current:
                self._current = value
                self.changed.emit(value)
                self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        track = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(QColor("#22252E"), 1))
        p.setBrush(QColor(C.SURFACE_2))
        p.drawRoundedRect(track, 10, 10)
        if not self.options:
            p.end()
            return
        seg_w = (self.width() - 8) / len(self.options)
        for i, (text, value) in enumerate(self.options):
            cell = QRectF(4 + i * seg_w, 4, seg_w, self.height() - 8)
            if value == self._current:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qcolor(C.ACCENT, 0.18))
                p.drawRoundedRect(cell.adjusted(1, 0, -1, 0), 7, 7)
                color = QColor("#EDEBFF")
                weight = QFont.Weight.DemiBold
            else:
                if i == self._hover_index:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(255, 255, 255, 8))
                    p.drawRoundedRect(cell.adjusted(1, 0, -1, 0), 7, 7)
                color = QColor(C.TEXT_FAINT if i != self._hover_index else C.TEXT_DIM)
                weight = QFont.Weight.Medium
            p.setFont(font(12, weight))
            p.setPen(color)
            p.drawText(cell, int(Qt.AlignmentFlag.AlignCenter), text)
        p.end()


class Stepper(QWidget):
    """Small -/+ numeric stepper with an optional suffix."""

    changed = Signal(int)

    def __init__(self, value: int = 1, minimum: int = 1, maximum: int = 999,
                 suffix: str = "", width: int = 108, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._value = value
        self.minimum = minimum
        self.maximum = maximum
        self.suffix = suffix
        self._hover = ""
        self.setFixedSize(width, 34)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def value(self) -> int:
        return self._value

    def set_value(self, value: int) -> None:
        self._value = max(self.minimum, min(self.maximum, int(value)))
        self.update()

    def _zone(self, x: float) -> str:
        if x < 30:
            return "minus"
        if x > self.width() - 30:
            return "plus"
        return ""

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        zone = self._zone(event.position().x())
        if zone != self._hover:
            self._hover = zone
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = ""
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if not self.isEnabled():
            return
        zone = self._zone(event.position().x())
        if zone == "minus" and self._value > self.minimum:
            self._value -= 1
            self.changed.emit(self._value)
            self.update()
        elif zone == "plus" and self._value < self.maximum:
            self._value += 1
            self.changed.emit(self._value)
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if not self.isEnabled():
            p.setOpacity(0.4)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(QColor("#22252E"), 1))
        p.setBrush(QColor(C.SURFACE_2))
        p.drawRoundedRect(rect, 9, 9)
        for zone, icon_name, x in (("minus", "minus", 8), ("plus", "plus", self.width() - 26)):
            if self._hover == zone:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 9))
                p.drawRoundedRect(QRectF(x - 3, 4, 24, self.height() - 8), 6, 6)
            pm = pixmap(icon_name, C.TEXT if self._hover == zone else C.TEXT_DIM, 14)
            p.drawPixmap(QPointF(x + 2, self.height() / 2 - 7), pm)
        text = f"{self._value}{self.suffix}"
        p.setFont(font(12, QFont.Weight.DemiBold, mono=True))
        p.setPen(QColor(C.TEXT))
        p.drawText(QRectF(30, 0, self.width() - 60, self.height()),
                   int(Qt.AlignmentFlag.AlignCenter), text)
        p.end()


class StatusPill(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = "Idle"
        self._color = C.TEXT_DIM
        self.setFixedHeight(26)
        self.setFont(font(11, QFont.Weight.DemiBold))

    def set_status(self, text: str, color: str) -> None:
        self._text = text
        self._color = color
        self.updateGeometry()
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        fm = QFontMetrics(font(11, QFont.Weight.DemiBold))
        return QSize(fm.horizontalAdvance(self._text) + 34, 26)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(qcolor(self._color, 0.25), 1))
        p.setBrush(qcolor(self._color, 0.12))
        p.drawRoundedRect(rect, 13, 13)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self._color))
        p.drawEllipse(QPointF(14, self.height() / 2), 3.2, 3.2)
        p.setFont(font(11, QFont.Weight.DemiBold))
        p.setPen(QColor(self._color))
        p.drawText(QRectF(23, 0, self.width() - 30, self.height()),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self._text)
        p.end()


class Timeline(QWidget):
    """Density visualisation of recorded actions with live/playback progress."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._times: list[float] = []
        self._duration = 0.0
        self._mode = "idle"
        self._progress: float | None = None
        self.setMinimumHeight(86)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, times: list[float], duration: float, mode: str = "idle",
                 progress: float | None = None) -> None:
        self._times = times
        self._duration = max(0.001, duration)
        self._mode = mode
        self._progress = progress
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        outer = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(QColor("#1B1E26"), 1))
        p.setBrush(QColor("#0A0C11"))
        p.drawRoundedRect(outer, 12, 12)

        inner = outer.adjusted(12, 12, -12, -12)
        if inner.width() <= 4 or inner.height() <= 4:
            p.end()
            return

        # baseline grid
        p.setPen(QPen(QColor(255, 255, 255, 9), 1))
        for frac in (0.25, 0.5, 0.75):
            y = inner.top() + inner.height() * frac
            p.drawLine(QPointF(inner.left(), y), QPointF(inner.right(), y))

        if self._mode == "recording":
            window = 8.0
            end = max(self._duration, 0.001)
            start = max(0.0, end - window)
            span = max(window, end) if end < window else window
        else:
            start = 0.0
            span = max(self._duration, 0.001)

        color = C.RED if self._mode == "recording" else C.ACCENT
        buckets = max(1, int(inner.width() // 4))
        counts = [0] * buckets
        max_count = 0
        for t in self._times:
            if t < start or t > start + span:
                continue
            idx = int((t - start) / span * (buckets - 1))
            counts[max(0, min(buckets - 1, idx))] += 1
        max_count = max(counts) if counts else 0

        for i, count in enumerate(counts):
            if count <= 0:
                continue
            norm = math.sqrt(count) / math.sqrt(max_count)
            h = max(3.0, norm * inner.height() * 0.92)
            x = inner.left() + i * (inner.width() / buckets)
            bar = QRectF(x, inner.bottom() - h, 2.2, h)
            alpha = 0.38 + 0.5 * norm
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qcolor(color, alpha))
            p.drawRoundedRect(bar, 1.1, 1.1)

        if self._progress is not None and self._progress > 0:
            x = inner.left() + inner.width() * min(1.0, self._progress)
            p.setPen(QPen(qcolor(C.ACCENT, 0.9), 1.4))
            p.drawLine(QPointF(x, inner.top() - 3), QPointF(x, inner.bottom() + 3))

        if not self._times:
            p.setFont(font(11.5))
            p.setPen(QColor(C.TEXT_FAINT))
            text = "Listening for input…" if self._mode == "recording" else "No activity captured yet"
            p.drawText(outer, int(Qt.AlignmentFlag.AlignCenter), text)
        p.end()


class Divider(QWidget):
    def __init__(self, parent: QWidget | None = None, color: str = "#1B1E25") -> None:
        super().__init__(parent)
        self._color = color
        self.setFixedHeight(1)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(self._color))
        p.end()
