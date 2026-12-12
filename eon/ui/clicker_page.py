"""Auto Clicker page: status, options, recording integration and presets."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QEasingCurve, QPointF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QBoxLayout,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .. import combo as combo_util
from ..engine.clicker import MAX_CPS, ClickConfig
from ..theme import C, display_font, font, qcolor
from .dialogs import ConfirmDialog, RenameDialog
from .widgets import AnimatedButton, Card, Segmented, StatusPill, ToggleSwitch, label

if TYPE_CHECKING:  # pragma: no cover
    from .window import MainWindow

NEW_PRESET = "Choose a preset…"


class _Pulse(QWidget):
    """Soft pulsing dot shown while the clicker is running."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(34, 34)
        self._phase = 0.0
        self._on = False
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(1100)
        self._anim.setLoopCount(-1)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._step)

    def _step(self, value) -> None:
        self._phase = float(value)
        self.update()

    def set_on(self, on: bool) -> None:
        if on == self._on:
            return
        self._on = on
        self._anim.start() if on else self._anim.stop()
        self._phase = 0.0
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        center = QPointF(17, 17)
        if self._on:
            p.setBrush(qcolor(C.GREEN, 0.35 * (1 - self._phase)))
            p.drawEllipse(center, 7 + 10 * self._phase, 7 + 10 * self._phase)
        p.setBrush(QColor(C.GREEN if self._on else "#3A3F4C"))
        p.drawEllipse(center, 7, 7)
        p.end()


def _spin(minimum, maximum, decimals: int = 0, suffix: str = "", width: int = 112):
    box = QDoubleSpinBox() if decimals else QSpinBox()
    if decimals:
        box.setDecimals(decimals)
    box.setRange(minimum, maximum)
    box.setSuffix(suffix)
    box.setFixedSize(width, 32)
    box.setKeyboardTracking(False)
    box.setButtonSymbols(box.ButtonSymbols.NoButtons)
    return box


def _row(text: str, *widgets: QWidget) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(8)
    row.addWidget(label(text, 11.5, C.TEXT_DIM, QFont.Weight.Medium))
    row.addStretch(1)
    for widget in widgets:
        row.addWidget(widget)
    return row


def _card(title: str) -> tuple[Card, QVBoxLayout]:
    card = Card(radius=14)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(10)
    heading = QLabel(title)
    heading.setFont(display_font(14, QFont.Weight.DemiBold))
    layout.addWidget(heading)
    return card, layout


class ClickerPage(QWidget):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__()
        self.app = app
        self._loading = False
        self._build()
        self.load(app.click_config())

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 8, 20, 18)
        root.setSpacing(12)
        title = QLabel("Auto Clicker")
        title.setFont(display_font(22, QFont.Weight.Bold))
        root.addWidget(title)

        # status card
        status_card = Card(radius=14)
        status = QVBoxLayout(status_card)
        status.setContentsMargins(16, 12, 16, 12)
        status.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.pulse = _Pulse()
        top.addWidget(self.pulse)
        self.status = StatusPill()
        top.addWidget(self.status)
        top.addStretch(1)
        self.start_btn = AnimatedButton("Start", "play", kind="primary", height=36, font_size=12, min_width=92)
        self.stop_btn = AnimatedButton("Stop", "stop", kind="danger", height=36, font_size=12, min_width=84)
        self.start_btn.clicked.connect(self.app.start_clicker)
        self.stop_btn.clicked.connect(self.app.stop_clicker)
        top.addWidget(self.start_btn)
        top.addWidget(self.stop_btn)
        status.addLayout(top)
        stats = QHBoxLayout()
        self.stats: dict[str, QLabel] = {}
        for key, name in (("cps", "SPEED"), ("interval", "INTERVAL"), ("total", "TOTAL CLICKS"),
                          ("button", "BUTTON"), ("mode", "MODE")):
            column = QVBoxLayout()
            column.setSpacing(1)
            column.addWidget(label(name, 9, C.TEXT_FAINT, QFont.Weight.DemiBold))
            value = label("—", 13, C.TEXT, QFont.Weight.DemiBold)
            column.addWidget(value)
            stats.addLayout(column, 1)
            self.stats[key] = value
        status.addLayout(stats)
        self.hint = label("", 10.5, C.TEXT_FAINT)
        self.hint.setWordWrap(True)
        status.addWidget(self.hint)
        root.addWidget(status_card)

        self.columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.columns.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(12)
        right = QVBoxLayout()
        right.setSpacing(12)

        # clicking
        card, layout = _card("Clicking")
        self.button = Segmented([("Left", "left"), ("Right", "right"), ("Middle", "middle")], height=32)
        self.button.setFixedWidth(190)
        self.style_seg = Segmented([("Single", "single"), ("Double", "double"), ("Hold", "hold")], height=32)
        self.style_seg.setFixedWidth(190)
        self.position = Segmented([("At cursor", "cursor"), ("Fixed point", "fixed")], height=32)
        self.position.setFixedWidth(190)
        layout.addLayout(_row("Button", self.button))
        layout.addLayout(_row("Type", self.style_seg))
        layout.addLayout(_row("Position", self.position))
        self.x = _spin(-100000, 100000, width=70)
        self.y = _spin(-100000, 100000, width=70)
        self.pick = AnimatedButton("Pick (3s)", kind="secondary", height=32, font_size=11)
        self.pick.clicked.connect(self._pick)
        layout.addLayout(_row("X / Y", self.x, self.y, self.pick))
        left.addWidget(card)

        # speed
        card, layout = _card("Speed")
        self.presets_cps = Segmented(
            [("1", 1.0), ("5", 5.0), ("10", 10.0), ("20", 20.0), ("50", 50.0), ("100", 100.0), ("Max", 0.0)],
            height=32)
        self.presets_cps.setMinimumWidth(260)
        layout.addWidget(self.presets_cps)
        self.cps = _spin(0.001, MAX_CPS, decimals=3, suffix=" CPS")
        self.interval = _spin(1, 3_600_000, suffix=" ms")
        layout.addLayout(_row("Custom speed", self.cps))
        layout.addLayout(_row("Interval", self.interval))
        note = label(f"Max aims for {int(MAX_CPS):,} CPS. Real speed depends on your computer and the app "
                     "being clicked.", 10, C.TEXT_FAINT)
        note.setWordWrap(True)
        layout.addWidget(note)
        left.addWidget(card)
        left.addStretch(1)

        # repeat
        card, layout = _card("Repeat")
        self.repeat = Segmented([("Until stopped", "infinite"), ("Clicks", "count"), ("Time", "duration")], height=32)
        self.repeat.setMinimumWidth(240)
        layout.addWidget(self.repeat)
        self.count = _spin(1, 10_000_000)
        self.seconds = _spin(0.1, 86400, decimals=1, suffix=" s")
        self.delay = _spin(0.0, 600, decimals=1, suffix=" s")
        layout.addLayout(_row("Number of clicks", self.count))
        layout.addLayout(_row("Run for", self.seconds))
        layout.addLayout(_row("Start delay", self.delay))
        right.addWidget(card)

        # recording
        card, layout = _card("While recording a macro")
        self.with_recording = ToggleSwitch()
        self.with_recording.toggled.connect(self.app.set_clicker_while_recording)
        self.with_recording_label = label("", 11.5, C.TEXT, QFont.Weight.DemiBold)
        row = QHBoxLayout()
        row.addWidget(self.with_recording_label)
        row.addStretch(1)
        row.addWidget(self.with_recording)
        layout.addLayout(row)
        self.record_mode = Segmented([("Smart clicks", "smart"), ("Every click", "every")], height=32)
        self.record_mode.setFixedWidth(210)
        self.record_mode.changed.connect(lambda v: self.app.settings.set("record_click_mode", v))
        layout.addLayout(_row("Save as", self.record_mode))
        note = label("Smart saves one compact repeat step. Every click saves each press and release.",
                     10, C.TEXT_FAINT)
        note.setWordWrap(True)
        layout.addWidget(note)
        right.addWidget(card)

        # presets
        card, layout = _card("Presets")
        self.preset = QComboBox()
        self.preset.setFixedHeight(32)
        self.preset.activated.connect(self._load_preset)
        layout.addWidget(self.preset)
        buttons = QHBoxLayout()
        save = AnimatedButton("Save as…", "save", kind="secondary", height=32, font_size=11)
        delete = AnimatedButton("Delete", "trash", kind="ghost", height=32, font_size=11)
        save.clicked.connect(self._save_preset)
        delete.clicked.connect(self._delete_preset)
        buttons.addWidget(save)
        buttons.addWidget(delete)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        right.addWidget(card)
        right.addStretch(1)

        self.columns.addLayout(left, 1)
        self.columns.addLayout(right, 1)
        root.addLayout(self.columns)
        root.addStretch(1)

        for seg in (self.button, self.style_seg, self.position, self.repeat):
            seg.changed.connect(lambda _: self._changed())
        for box in (self.x, self.y, self.count, self.seconds, self.delay):
            box.valueChanged.connect(lambda _: self._changed())
        self.presets_cps.changed.connect(self._set_cps)
        self.cps.valueChanged.connect(self._set_cps)
        self.interval.valueChanged.connect(lambda ms: self._set_cps(1000.0 / max(1, ms)))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        direction = (QBoxLayout.Direction.LeftToRight if self.width() >= 640
                     else QBoxLayout.Direction.TopToBottom)
        if self.columns.direction() != direction:
            self.columns.setDirection(direction)

    # ------------------------------------------------------------------ config
    def config(self) -> ClickConfig:
        return ClickConfig(
            button=self.button.value(), style=self.style_seg.value(), position=self.position.value(),
            x=self.x.value(), y=self.y.value(), cps=self._cps, repeat=self.repeat.value(),
            count=self.count.value(), seconds=self.seconds.value(), delay=self.delay.value(),
        )

    def load(self, cfg: ClickConfig) -> None:
        self._loading = True
        self._cps = cfg.cps
        self.button.set_value(cfg.button)
        self.style_seg.set_value(cfg.style)
        self.position.set_value(cfg.position)
        self.x.setValue(cfg.x)
        self.y.setValue(cfg.y)
        self.repeat.set_value(cfg.repeat)
        self.count.setValue(cfg.count)
        self.seconds.setValue(cfg.seconds)
        self.delay.setValue(cfg.delay)
        self._show_cps()
        self._loading = False
        self._enable()

    def _show_cps(self) -> None:
        cps = self._cps or MAX_CPS
        for box, value in ((self.cps, cps), (self.interval, max(1, round(1000.0 / cps)))):
            box.blockSignals(True)
            box.setValue(value)
            box.blockSignals(False)
        self.presets_cps.set_value(self._cps)

    def _set_cps(self, value) -> None:
        self._cps = float(value)
        self._show_cps()
        self.app.clicker.set_cps(self._cps)
        self._changed()

    def show_speed(self, cps: float) -> None:
        self._cps = cps
        self._show_cps()

    def _enable(self) -> None:
        fixed = self.position.value() == "fixed"
        self.x.setEnabled(fixed)
        self.y.setEnabled(fixed)
        self.count.setEnabled(self.repeat.value() == "count")
        self.seconds.setEnabled(self.repeat.value() == "duration")

    def _changed(self) -> None:
        if self._loading:
            return
        self._enable()
        self.app.settings.set("clicker", self.config().to_dict())
        self.tick()

    def _pick(self) -> None:
        self.pick.setEnabled(False)
        self.app.toast("Move the mouse to the spot. Capturing in 3 seconds.", "info")
        QTimer.singleShot(3000, self._capture_position)

    def _capture_position(self) -> None:
        self.pick.setEnabled(True)
        point = self.app.cursor_position()
        if point is None:
            self.app.toast("Could not read the cursor position", "error")
            return
        self.position.set_value("fixed")
        self.x.setValue(point[0])
        self.y.setValue(point[1])
        self._changed()
        self.app.toast(f"Position set to {point[0]}, {point[1]}", "success")

    # ----------------------------------------------------------------- presets
    def _fill_presets(self) -> None:
        self.preset.blockSignals(True)
        self.preset.clear()
        self.preset.addItem(NEW_PRESET)
        self.preset.addItems(sorted(self.app.settings.clicker_presets))
        index = self.preset.findText(self.app.settings.clicker_preset)
        self.preset.setCurrentIndex(max(0, index))
        self.preset.blockSignals(False)

    def _load_preset(self, index: int) -> None:
        name = self.preset.itemText(index)
        raw = self.app.settings.clicker_presets.get(name)
        if index <= 0 or raw is None:
            return
        if self.app.clicker.is_active:
            self.app.toast("Stop the auto clicker before switching presets", "error")
            self._fill_presets()
            return
        self.load(ClickConfig.from_dict(raw))
        self.app.settings.set("clicker", self.config().to_dict())
        self.app.settings.set("clicker_preset", name)
        self.tick()

    def save_preset(self, name: str) -> None:
        presets = dict(self.app.settings.clicker_presets)
        presets[name] = self.config().to_dict()
        self.app.settings.set("clicker_presets", presets)
        self.app.settings.set("clicker_preset", name)
        self._fill_presets()

    def _save_preset(self) -> None:
        dialog = RenameDialog(self.app, self.app.settings.clicker_preset or "My preset")
        dialog.title_label.setText("Save preset")
        if dialog.exec() and dialog.value():
            self.save_preset(dialog.value())
            self.app.toast("Preset saved", "success")

    def _delete_preset(self) -> None:
        name = self.preset.currentText()
        if name not in self.app.settings.clicker_presets:
            return
        if not ConfirmDialog(self.app, "Delete preset?", f"“{name}” will be removed.", "Delete").exec():
            return
        presets = dict(self.app.settings.clicker_presets)
        presets.pop(name, None)
        self.app.settings.set("clicker_presets", presets)
        self.app.settings.set("clicker_preset", "")
        self._fill_presets()

    # ------------------------------------------------------------------- state
    def refresh(self) -> None:
        self._fill_presets()
        self.record_mode.set_value(self.app.settings.record_click_mode)
        on = bool(self.app.settings.clicker_while_recording)
        self.with_recording.blockSignals(True)
        self.with_recording.setChecked(on)
        self.with_recording.blockSignals(False)
        self.with_recording_label.setText(f"AUTO CLICKER: {'ON' if on else 'OFF'}")
        self.tick()

    def tick(self) -> None:
        clicker = self.app.clicker
        active = clicker.is_active
        cfg = clicker.config if active else self.config()
        self.pulse.set_on(active and not clicker.waiting)
        if not active:
            self.status.set_status("Stopped", C.TEXT_DIM)
        elif clicker.waiting:
            self.status.set_status("Waiting for cursor to leave EON", C.AMBER)
        else:
            self.status.set_status("Clicking", C.GREEN)
        measured = clicker.measured_cps
        target = "Max" if not cfg.cps else f"{cfg.cps:g} CPS"
        self.stats["cps"].setText(f"{measured:.0f} CPS" if measured and cfg.style != "hold" else target)
        self.stats["interval"].setText(f"{cfg.interval * 1000:g} ms" if cfg.cps >= 1 or not cfg.cps
                                       else f"{cfg.interval:.1f} s")
        self.stats["total"].setText(f"{clicker.total:,}")
        self.stats["button"].setText(cfg.button.title())
        self.stats["mode"].setText(cfg.style.title())
        self.start_btn.setEnabled(not active)
        self.stop_btn.setEnabled(active)
        keys = self.app.settings.hotkeys
        self.hint.setText(
            f"{combo_util.format_combo(keys.get('clicker_toggle', ''))} starts or stops  ·  "
            f"{combo_util.format_combo(keys.get('stop_all', ''))} stops everything.  "
            "Clicks pause while the pointer is over EON.")
