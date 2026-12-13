"""Main dashboard: recorder, playback settings and recent macros."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .. import combo as combo_util
from ..models import Macro, format_duration, format_key_count, format_relative
from ..theme import C, display_font, font, mix, qcolor
from .widgets import (
    AnimatedButton,
    Card,
    Divider,
    IconButton,
    RecordButton,
    Segmented,
    StatusPill,
    Stepper,
    Timeline,
    ToggleSwitch,
    elide,
    label,
)

if TYPE_CHECKING:  # pragma: no cover
    from .window import MainWindow


class _RecentRow(QWidget):
    clicked = Signal(str)
    play = Signal(str)

    def __init__(self, macro: Macro, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.macro = macro
        self._hover = False
        self.setFixedHeight(52)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_btn = IconButton("play", size=28, icon_size=13, kind="soft", tooltip="Play macro", parent=self)
        self.play_btn.move(1, 1)
        self.play_btn.clicked.connect(lambda: self.play.emit(self.macro.id))

    def resizeEvent(self, event) -> None:  # noqa: N802
        self.play_btn.move(self.width() - 34, (self.height() - 28) // 2)
        super().resizeEvent(event)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.macro.id)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 9))
            p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 10, 10)
        icon_rect = QRectF(8, (self.height() - 30) / 2, 30, 30)
        p.setPen(QPen(QColor("#262A34"), 1))
        p.setBrush(QColor(C.SURFACE_3))
        p.drawRoundedRect(icon_rect, 9, 9)
        p.drawPixmap(QPointF(15, icon_rect.top() + 7), _icon("bolt", C.ACCENT_LIGHT, 16))
        name_font = font(12.5, QFont.Weight.DemiBold)
        p.setFont(name_font)
        p.setPen(QColor(C.TEXT))
        name = elide(self.macro.name, name_font, self.width() - 150)
        p.drawText(QRectF(48, 9, self.width() - 140, 18),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), name)
        p.setFont(font(10.5))
        p.setPen(QColor(C.TEXT_FAINT))
        meta = f"{format_duration(self.macro.duration, False)} · {format_key_count(self.macro.action_count)}"
        p.drawText(QRectF(48, 27, self.width() - 140, 16),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), meta)
        p.end()


def _icon(name: str, color: str, size: int):
    from ..icons import pixmap

    return pixmap(name, color, size)


class Dashboard(QWidget):
    def __init__(self, app: "MainWindow", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self._recent_rows: list[_RecentRow] = []
        self._build()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 14, 28, 24)
        root.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(12)
        titles = QVBoxLayout()
        titles.setSpacing(3)
        title = QLabel("Dashboard")
        title.setFont(display_font(25, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        subtitle = QLabel("Record, replay and refine any workflow.")
        subtitle.setFont(font(12))
        subtitle.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        hint = QLabel("F9   Record   ·   F11   Play")
        hint.setFont(font(10.5, QFont.Weight.Medium))
        hint.setStyleSheet(
            f"color: {C.TEXT_DIM}; background: rgba(255,255,255,0.04);"
            " border: 1px solid rgba(255,255,255,0.06); border-radius: 8px; padding: 6px 11px;"
        )
        header.addWidget(hint, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        root.addWidget(self._build_hero(), 3)
        bottom = QHBoxLayout()
        bottom.setSpacing(18)
        bottom.addWidget(self._build_playback(), 3)
        bottom.addWidget(self._build_recent(), 2)
        root.addLayout(bottom, 2)

    def _build_hero(self) -> QWidget:
        card = Card(radius=18)
        card.setMinimumHeight(276)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(20)

        # ---------------------------------------------------------- left block
        left = QVBoxLayout()
        left.setSpacing(0)
        self.status = StatusPill()
        left.addWidget(self.status, 0, Qt.AlignmentFlag.AlignLeft)
        left.addSpacing(14)

        self.headline = QLabel("Ready to record")
        self.headline.setFont(display_font(21, QFont.Weight.DemiBold))
        self.headline.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        left.addWidget(self.headline)
        left.addSpacing(4)
        self.subline = QLabel("Press record or hit F9 to begin.")
        self.subline.setFont(font(11.5))
        self.subline.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        self.subline.setWordWrap(True)
        left.addWidget(self.subline)
        left.addSpacing(14)

        timer_row = QHBoxLayout()
        timer_row.setSpacing(8)
        self.timer = QLabel("00:00.0")
        self.timer.setFont(font(40, QFont.Weight.DemiBold, mono=True))
        self.timer.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        timer_row.addWidget(self.timer)
        timer_row.addStretch(1)
        left.addLayout(timer_row)
        left.addSpacing(2)
        self.meta = QLabel("0 actions captured")
        self.meta.setFont(font(11))
        self.meta.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent;")
        left.addWidget(self.meta)
        left.addStretch(1)
        self.selected = QLabel("No macro selected")
        self.selected.setFont(font(10.5, QFont.Weight.Medium))
        self.selected.setStyleSheet(
            f"color: {C.TEXT_DIM}; background: rgba(255,255,255,0.035);"
            " border: 1px solid rgba(255,255,255,0.05); border-radius: 6px; padding: 4px 8px;"
        )
        left.addWidget(self.selected, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addLayout(left, 10)

        # -------------------------------------------------------- centre block
        centre = QVBoxLayout()
        centre.setSpacing(0)
        centre.addStretch(1)
        self.record_btn = RecordButton(diameter=112)
        self.record_btn.clicked.connect(self.app.toggle_recording)
        centre.addWidget(self.record_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        centre.addSpacing(12)
        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.play_btn = IconButton("play", size=40, icon_size=16, kind="soft", tooltip="Play selected macro (F11)")
        self.pause_btn = IconButton("pause", size=40, icon_size=15, kind="secondary", tooltip="Pause / resume")
        self.stop_btn = IconButton("stop", size=40, icon_size=14, kind="danger", tooltip="Stop (F10)")
        self.play_btn.clicked.connect(self.app.play_current)
        self.pause_btn.clicked.connect(self.app.pause_resume)
        self.stop_btn.clicked.connect(self.app.stop_all)
        for btn in (self.play_btn, self.pause_btn, self.stop_btn):
            controls.addWidget(btn)
        centre.addLayout(controls)
        centre.addSpacing(8)
        self.rec_hint = QLabel("F9 to record")
        self.rec_hint.setFont(font(9.5, QFont.Weight.Medium))
        self.rec_hint.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent;")
        self.rec_hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        centre.addWidget(self.rec_hint)
        centre.addStretch(1)
        layout.addLayout(centre, 8)

        # --------------------------------------------------------- right block
        right = QVBoxLayout()
        right.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(label("ACTIVITY", 9, C.TEXT_FAINT, QFont.Weight.DemiBold))
        head.addStretch(1)
        self.live = QLabel("")
        self.live.setFont(font(9, QFont.Weight.DemiBold))
        self.live.setStyleSheet(f"color: {C.RED}; background: transparent; letter-spacing: 1px;")
        head.addWidget(self.live)
        right.addLayout(head)
        self.timeline = Timeline()
        right.addWidget(self.timeline, 1)
        self.timeline_meta = QLabel("No activity captured yet")
        self.timeline_meta.setFont(font(10.5))
        self.timeline_meta.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent;")
        right.addWidget(self.timeline_meta)
        layout.addLayout(right, 9)

        return card

    def _build_playback(self) -> QWidget:
        card = Card(radius=16)
        card.setMinimumHeight(252)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(0)

        head = QHBoxLayout()
        title = QLabel("Playback")
        title.setFont(display_font(15, QFont.Weight.DemiBold))
        title.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        head.addWidget(title)
        head.addStretch(1)
        self.playback_target = QLabel("No macro")
        self.playback_target.setFont(font(10.5))
        self.playback_target.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent;")
        head.addWidget(self.playback_target)
        layout.addLayout(head)
        layout.addSpacing(14)

        speed_row = QHBoxLayout()
        speed_row.setSpacing(12)
        speed_row.addWidget(label("Speed", 11.5, C.TEXT_DIM, QFont.Weight.Medium))
        speed_row.addStretch(1)
        self.speed = Segmented([("0.5×", 0.5), ("1×", 1.0), ("1.5×", 1.5), ("2×", 2.0), ("3×", 3.0)], height=32)
        self.speed.setFixedWidth(236)
        self.speed.changed.connect(self.app.set_speed)
        speed_row.addWidget(self.speed)
        layout.addLayout(speed_row)
        layout.addSpacing(10)

        repeat_row = QHBoxLayout()
        repeat_row.setSpacing(10)
        repeat_row.addWidget(label("Repeat", 11.5, C.TEXT_DIM, QFont.Weight.Medium))
        repeat_row.addStretch(1)
        self.loops = Stepper(1, 1, 99, width=88)
        self.loops.changed.connect(self.app.set_loops)
        repeat_row.addWidget(self.loops)
        self.infinite = ToggleSwitch()
        self.infinite.setToolTip("Loop forever")
        self.infinite.toggled.connect(self.app.set_infinite)
        repeat_row.addWidget(self.infinite)
        inf_label = QLabel("∞")
        inf_label.setFont(font(14, QFont.Weight.Medium))
        inf_label.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        inf_label.setFixedWidth(12)
        repeat_row.addWidget(inf_label)
        layout.addLayout(repeat_row)
        layout.addSpacing(10)

        delay_row = QHBoxLayout()
        delay_row.setSpacing(10)
        delay_row.addWidget(label("Start delay", 11.5, C.TEXT_DIM, QFont.Weight.Medium))
        delay_row.addStretch(1)
        self.delay = Stepper(0, 0, 30, suffix="s", width=88)
        self.delay.changed.connect(self.app.set_start_delay)
        delay_row.addWidget(self.delay)
        layout.addLayout(delay_row)
        layout.addSpacing(14)

        self.run_btn = AnimatedButton("Play macro", "play", kind="primary", height=40, font_size=12.5)
        self.run_btn.clicked.connect(self.app.play_current)
        layout.addWidget(self.run_btn)
        return card

    def _build_recent(self) -> QWidget:
        card = Card(radius=16)
        card.setMinimumHeight(252)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(0)

        head = QHBoxLayout()
        title = QLabel("Recent")
        title.setFont(display_font(15, QFont.Weight.DemiBold))
        title.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        head.addWidget(title)
        head.addStretch(1)
        view = AnimatedButton("View all", kind="ghost", height=24, font_size=11, icon_name=None)
        view.clicked.connect(lambda: self.app.navigate("library"))
        head.addWidget(view)
        layout.addLayout(head)
        layout.addSpacing(8)
        self.recent_box = QVBoxLayout()
        self.recent_box.setSpacing(2)
        layout.addLayout(self.recent_box)
        self.recent_empty = QLabel("No recordings yet.\nYour first macro will appear here.")
        self.recent_empty.setFont(font(11))
        self.recent_empty.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent;")
        self.recent_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.recent_empty, 1)
        return card

    # ------------------------------------------------------------------ state
    def refresh(self) -> None:
        settings = self.app.settings
        self.speed.set_value(settings.playback_speed if settings.playback_speed in
                             (0.5, 1.0, 1.5, 2.0, 3.0) else 1.0)
        self.loops.set_value(settings.loop_count)
        self.infinite.blockSignals(True)
        self.infinite.setChecked(bool(settings.loop_infinite))
        self.infinite.blockSignals(False)
        self.delay.set_value(int(settings.start_delay))
        self.loops.setEnabled(not settings.loop_infinite)

        macro = self.app.current_macro()
        self.selected.setText(f"Selected  ·  {elide(macro.name, font(10.5), 210)}" if macro else "No macro selected")
        self.playback_target.setText(elide(macro.name, font(10.5), 180) if macro else "No macro")
        self.run_btn.setEnabled(macro is not None and not self.app.player.is_active)
        self._recent_rows.clear()
        while self.recent_box.count():
            item = self.recent_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        recents = self.app.macros[:3]
        self.recent_empty.setVisible(not recents)
        for item in recents:
            row = _RecentRow(item)
            row.clicked.connect(self.app.select_macro)
            row.play.connect(self.app.play_macro_id)
            self.recent_box.addWidget(row)
            self._recent_rows.append(row)
        self.tick()

    def tick(self) -> None:
        recorder = self.app.recorder
        player = self.app.player
        macro = self.app.current_macro()

        if recorder.state == "recording":
            self.status.set_status("Recording", C.RED)
            self.headline.setText("Capturing your actions")
            self.subline.setText("EON is listening to mouse and keyboard input.")
            self.timer.setText(format_duration(recorder.elapsed))
            self.timer.setStyleSheet(f"color: {C.RED_LIGHT}; background: transparent;")
            self.meta.setText(f"{format_key_count(recorder.action_count)}")
            self.live.setText("● LIVE")
            self.live.setStyleSheet(f"color: {C.RED}; background: transparent; letter-spacing: 1px;")
            mode = "recording"
        elif recorder.state == "paused":
            self.status.set_status("Paused", C.AMBER)
            self.headline.setText("Recording paused")
            self.subline.setText("Resume whenever you're ready.")
            self.timer.setText(format_duration(recorder.elapsed))
            self.timer.setStyleSheet(f"color: {C.AMBER}; background: transparent;")
            self.meta.setText(format_key_count(recorder.action_count))
            self.live.setText("PAUSED")
            self.live.setStyleSheet(f"color: {C.AMBER}; background: transparent; letter-spacing: 1px;")
            mode = "recording"
        elif player.is_active:
            paused = player.state == "paused"
            self.status.set_status("Playback paused" if paused else "Playing", C.AMBER if paused else C.ACCENT_LIGHT)
            self.headline.setText("Playback paused" if paused else "Playing back")
            self.subline.setText(macro.name if macro else "Macro playback")
            duration = macro.duration if macro else 0.0
            self.timer.setText(format_duration(duration * player.progress))
            self.timer.setStyleSheet(f"color: {C.ACCENT_LIGHT}; background: transparent;")
            self.meta.setText(f"{format_key_count(macro.action_count) if macro else '0 actions'}")
            self.live.setText("PAUSED" if paused else "▶ PLAY")
            self.live.setStyleSheet(f"color: {C.AMBER if paused else C.ACCENT_LIGHT}; background: transparent; letter-spacing: 1px;")
            mode = "playing"
        else:
            self.status.set_status("Idle", C.TEXT_DIM)
            self.headline.setText("Ready to record")
            self.subline.setText("Press record or hit F9 to begin.")
            self.timer.setText("00:00.0")
            self.timer.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
            self.meta.setText("0 actions captured")
            self.live.setText("PREVIEW" if macro else "")
            self.live.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent; letter-spacing: 1px;")
            mode = "idle"

        self.record_btn.set_mode(recorder.state if recorder.is_active else "idle")

        # timeline data
        m = macro
        if recorder.is_active:
            times = self.app.recorder.recent_times(1600)
            duration = max(recorder.elapsed, 0.001)
            meta_text = f"{format_key_count(recorder.action_count)}"
            progress = None
        elif player.is_active and m is not None:
            times = [a.t for a in m.actions]
            duration = max(m.duration, 0.001)
            meta_text = f"Loop {player.loop_index} of {player.loop_total or '∞'}"
            progress = player.progress
        else:
            times = [a.t for a in (m.actions if m else [])]
            duration = max(m.duration if m else 0.001, 0.001)
            meta_text = (f"{format_duration(m.duration, False)} · {format_key_count(m.action_count)}"
                         if m else "No activity captured yet")
            progress = None
        if len(times) > 4000:
            step = len(times) // 4000 + 1
            times = times[::step]
        self.timeline.set_data(times, duration, mode, progress)
        self.timeline_meta.setText(meta_text)

        active = recorder.is_active or player.is_active
        self.record_btn.setEnabled(not player.is_active)
        self.play_btn.setEnabled(not active and macro is not None)
        self.run_btn.setEnabled(not active and macro is not None)
        self.pause_btn.setEnabled(active)
        self.stop_btn.setEnabled(active)
        if recorder.is_active:
            self.rec_hint.setText("F10 to stop")
        elif player.is_active:
            self.rec_hint.setText("F12 to stop playback")
        else:
            self.rec_hint.setText("F9 to record")
