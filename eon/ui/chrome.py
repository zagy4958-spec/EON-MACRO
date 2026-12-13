"""Window chrome: sidebar navigation and custom title bar."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .. import combo as combo_util
from ..icons import pixmap
from ..theme import C, display_font, font, mix, qcolor
from .branding import logo_pixmap
from .widgets import AnimatedButton, Card, Divider, IconButton


class NavItem(QAbstractButton):
    def __init__(self, key: str, text: str, icon_name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key = key
        self._text = text
        self._icon = icon_name
        self._selected = False
        self._rail = False
        self._hover = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(120)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.setFixedHeight(40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_rail(self, rail: bool) -> None:
        self._rail = rail
        self.setToolTip(self._text if rail else "")
        self.update()

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self.update()

    def _on_anim(self, value) -> None:
        self._hover = float(value)
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(0.0)
        self._anim.start()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        if self._selected:
            p.setPen(QPen(qcolor(C.ACCENT, 0.18), 1))
            p.setBrush(qcolor(C.ACCENT, 0.11))
            p.drawRoundedRect(rect, 9, 9)
        elif self._hover > 0.01:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, int(7 * self._hover)))
            p.drawRoundedRect(rect, 9, 9)
        color = C.ACCENT_LIGHT if self._selected else mix(C.TEXT_DIM, C.TEXT, self._hover)
        pm = pixmap(self._icon, color, 18)
        p.drawPixmap(QPointF((self.width() - 18) / 2 if self._rail else 10, (self.height() - 18) / 2), pm)
        if self._rail:
            p.end()
            return
        p.setFont(font(13, QFont.Weight.DemiBold if self._selected else QFont.Weight.Medium))
        p.setPen(QColor(C.TEXT if self._selected else mix(C.TEXT_DIM, C.TEXT, self._hover)))
        p.drawText(QRectF(36, 0, self.width() - 38, self.height()),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self._text)
        p.end()


class _KeysCard(Card):
    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        grad = QLinearGradient(QPointF(0, 0), QPointF(0, rect.height()))
        grad.setColorAt(0.0, QColor("#12141B"))
        grad.setColorAt(1.0, QColor("#0D0F14"))
        p.setPen(QPen(QColor("#1D2028"), 1))
        p.setBrush(grad)
        p.drawRoundedRect(rect, 12, 12)
        p.end()


class Sidebar(QWidget):
    navigate = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(180)
        self._brand_text: list[QWidget] = []
        self._items: dict[str, NavItem] = {}
        self._record_chip = "F9"
        self._play_chip = "F11"
        self._stop_chip = "Ctrl + Alt + S"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 14, 12, 12)
        layout.setSpacing(0)

        # brand
        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(30))
        logo.setFixedSize(30, 30)
        brand.addWidget(logo)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        wordmark = QLabel("EON")
        wordmark.setFont(display_font(18, QFont.Weight.Bold))
        wordmark.setStyleSheet(
            f"color: {C.TEXT}; letter-spacing: 3px; background: transparent;"
        )
        sub = QLabel("MACRO RECORDER")
        sub.setFont(font(8, QFont.Weight.DemiBold))
        sub.setStyleSheet(
            f"color: {C.TEXT_FAINT}; letter-spacing: 1.6px; background: transparent;"
        )
        brand_text.addWidget(wordmark)
        brand_text.addWidget(sub)
        self._brand_text = [wordmark, sub]
        brand.addLayout(brand_text)
        brand.addStretch(1)
        layout.addLayout(brand)
        layout.addSpacing(18)

        section = QLabel("WORKSPACE")
        section.setFont(font(9, QFont.Weight.DemiBold))
        section.setStyleSheet(f"color: {C.TEXT_FAINT}; letter-spacing: 1.4px; background: transparent;")
        layout.addWidget(section)
        self._section = section
        layout.addSpacing(8)

        for key, text, icon_name in (
            ("dashboard", "Dashboard", "grid"),
            ("clicker", "Auto Clicker", "mouse"),
            ("library", "Macro library", "library"),
            ("settings", "Settings", "sliders"),
        ):
            item = NavItem(key, text, icon_name)
            item.clicked.connect(lambda _=False, k=key: self.navigate.emit(k))
            self._items[key] = item
            layout.addWidget(item)
            layout.addSpacing(4)

        layout.addStretch(1)

        # quick keys card
        card = _KeysCard()
        card.setFixedHeight(152)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(0)
        head = QHBoxLayout()
        title = QLabel("QUICK KEYS")
        title.setFont(font(9, QFont.Weight.DemiBold))
        title.setStyleSheet(f"color: {C.TEXT_FAINT}; letter-spacing: 1.3px; background: transparent;")
        head.addWidget(title)
        head.addStretch(1)
        self._keys_note = QLabel("global")
        self._keys_note.setFont(font(9, QFont.Weight.Medium))
        self._keys_note.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent;")
        head.addWidget(self._keys_note)
        card_layout.addLayout(head)
        card_layout.addSpacing(10)
        self._key_rows: dict[str, QLabel] = {}
        for label_text, chip_key in (("Record", "record"), ("Play", "play"), ("Stop all", "stop")):
            row = QHBoxLayout()
            row.setSpacing(6)
            name = QLabel(label_text)
            name.setFont(font(11.5, QFont.Weight.Medium))
            name.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            row.addWidget(name)
            row.addStretch(1)
            chip = QLabel(self._chip_text(chip_key))
            chip.setFont(font(10, QFont.Weight.DemiBold))
            chip.setStyleSheet(
                f"color: {C.TEXT}; background: rgba(255,255,255,0.06);"
                f" border: 1px solid rgba(255,255,255,0.07); border-radius: 5px; padding: 2px 6px;"
            )
            row.addWidget(chip)
            self._key_rows[chip_key] = chip
            card_layout.addLayout(row)
            card_layout.addSpacing(6)
        layout.addWidget(card)
        self._keys_card = card
        layout.addSpacing(8)
        self._footer = QLabel("v1.1.1 · Desktop")
        self._footer.setFont(font(9.5))
        self._footer.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent;")
        self._footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._footer)

    def _chip_text(self, key: str) -> str:
        return {"record": self._record_chip, "play": self._play_chip, "stop": self._stop_chip}[key]

    def set_rail(self, rail: bool, compact: bool, height: int) -> None:
        """Collapse to an icon rail on narrow windows; tighten in compact mode."""
        self.setFixedWidth(60 if rail else (156 if compact else 180))
        margin = 8 if rail or compact else 12
        self.layout().setContentsMargins(margin, 14, margin, 10)
        for widget in (*self._brand_text, self._section, self._footer):
            widget.setVisible(not rail)
        self._keys_card.setVisible(not rail and not compact and height >= 520)
        for item in self._items.values():
            item.setFixedHeight(34 if compact else 38)
            item.set_rail(rail)

    def set_active(self, key: str) -> None:
        for item_key, item in self._items.items():
            item.set_selected(item_key == key)

    def update_hotkeys(self, hotkeys: dict[str, str]) -> None:
        self._record_chip = combo_util.format_combo(hotkeys.get("record_start", ""), " ")
        self._play_chip = combo_util.format_combo(hotkeys.get("play_selected", ""), " ")
        self._stop_chip = combo_util.format_combo(hotkeys.get("stop_all", ""), " ")
        for key, chip in self._key_rows.items():
            chip.setText(self._chip_text(key))
        self._footer.setText("v1.1.1 · Desktop")
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        # The window paints the sidebar backdrop; only the hairline divider belongs here.
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(255, 255, 255, 10), 1))
        p.drawLine(0, 20, 0, self.height() - 20)
        p.end()


class WindowButton(AnimatedButton):
    def __init__(self, icon_name: str, tooltip: str, danger: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__("", icon_name, kind="ghost", height=30, radius=7, icon_size=16, parent=parent)
        self.setFixedWidth(32)
        self.setToolTip(tooltip)
        self.danger = danger

    def _palette(self):
        if self.danger and self._hover > 0.02:
            return qcolor(C.RED, 0.85 * self._hover), QColor(0, 0, 0, 0), QColor("#FFFFFF")
        bg = mix(QColor(255, 255, 255, 0), QColor(255, 255, 255, 13), self._hover)
        return bg, QColor(0, 0, 0, 0), mix(C.TEXT_DIM, C.TEXT, self._hover)


class TitleBar(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(40)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 6, 10, 2)
        layout.setSpacing(2)
        self._drag_offset = None

        self.context = QLabel("Dashboard")
        self.context.setFont(font(11.5, QFont.Weight.Medium))
        self.context.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent;")
        layout.addWidget(self.context)
        layout.addStretch(1)

        self.mini_btn = WindowButton("monitor", "Mini mode")
        self.min_btn = WindowButton("minus", "Minimize")
        self.max_btn = WindowButton("square", "Maximize")
        self.close_btn = WindowButton("x", "Close", danger=True)
        for btn in (self.mini_btn, self.min_btn, self.max_btn, self.close_btn):
            layout.addWidget(btn)

    def set_context(self, text: str) -> None:
        self.context.setText(text)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            window = self.window()
            handle = window.windowHandle()
            if handle is not None and hasattr(handle, "startSystemMove"):
                try:
                    if handle.startSystemMove():
                        return
                except Exception:
                    pass
            self._drag_offset = event.globalPosition().toPoint() - window.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_offset = None

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and hasattr(self.window(), "toggle_maximize"):
            self.window().toggle_maximize()
            event.accept()


class Grip(QWidget):
    """Minimal resize grip for the frameless window."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(18, 18)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self._start = None
        self._size = None

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._start = event.globalPosition().toPoint()
            self._size = self.window().size()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._start is None or self._size is None:
            return
        delta = event.globalPosition().toPoint() - self._start
        window = self.window()
        window.resize(max(window.minimumWidth(), self._size.width() + delta.x()),
                      max(window.minimumHeight(), self._size.height() + delta.y()))

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._start = None
        self._size = None

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(255, 255, 255, 55), 1.2))
        for i in (6, 10, 14):
            p.drawLine(self.width() - i, self.height() - 3, self.width() - 3, self.height() - i)
        p.end()
