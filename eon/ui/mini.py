"""Mini mode: a small floating remote control."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from ..models import format_duration
from ..theme import C, font
from .branding import app_icon
from .widgets import AnimatedButton, IconButton, StatusPill, ToggleSwitch, elide, label

if TYPE_CHECKING:  # pragma: no cover
    from .window import MainWindow


class MiniWindow(QWidget):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__(None)
        self.app = app
        self._drag = None
        self.setWindowTitle("EON Mini")
        self.setWindowIcon(app_icon())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._apply_flags()
        self.setFixedSize(320, 148)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 10, 12)
        root.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.status = StatusPill()
        top.addWidget(self.status)
        self.time = label("", 11, C.TEXT_DIM)
        top.addWidget(self.time)
        top.addStretch(1)
        self.pin = AnimatedButton("Pin", kind="ghost", height=26, font_size=10.5, min_width=38)
        self.pin.setToolTip("Keep on top of other windows")
        self.pin.clicked.connect(self.toggle_on_top)
        expand = IconButton("arrow-up-right", size=26, icon_size=14, tooltip="Back to full EON")
        expand.clicked.connect(self.app.exit_mini)
        top.addWidget(self.pin)
        top.addWidget(expand)
        root.addLayout(top)

        self.name = label("No macro selected", 12, C.TEXT, QFont.Weight.DemiBold)
        root.addWidget(self.name)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.record = IconButton("record", size=36, icon_size=18, kind="danger", tooltip="Record")
        self.pause = IconButton("pause", size=36, icon_size=14, kind="secondary", tooltip="Pause / resume")
        self.stop = IconButton("stop", size=36, icon_size=14, kind="secondary", tooltip="Stop")
        self.play = IconButton("play", size=36, icon_size=15, kind="soft", tooltip="Play")
        self.record.clicked.connect(self.app.start_recording)
        self.pause.clicked.connect(self.app.pause_resume)
        self.stop.clicked.connect(self.app.stop_all)
        self.play.clicked.connect(self.app.play_current)
        for button in (self.record, self.pause, self.stop, self.play):
            controls.addWidget(button)
        controls.addStretch(1)
        root.addLayout(controls)

        row = QHBoxLayout()
        row.addWidget(label("Auto clicker", 11, C.TEXT_DIM))
        self.clicks = label("", 11, C.TEXT_FAINT)
        row.addWidget(self.clicks)
        row.addStretch(1)
        self.clicker = ToggleSwitch()
        self.clicker.toggled.connect(lambda on: self.app.start_clicker() if on else self.app.stop_clicker())
        row.addWidget(self.clicker)
        root.addLayout(row)

    def _apply_flags(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window
        if self.app.settings.mini_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def toggle_on_top(self) -> None:
        self.app.settings.set("mini_on_top", not self.app.settings.mini_on_top)
        visible, position = self.isVisible(), self.pos()
        self._apply_flags()
        if visible:
            self.move(position)
            self.show()
        self.tick()

    def tick(self) -> None:
        recorder, player, clicker = self.app.recorder, self.app.player, self.app.clicker
        if recorder.is_active:
            paused = recorder.state == "paused"
            self.status.set_status("Paused" if paused else "Recording", C.AMBER if paused else C.RED)
            self.time.setText(format_duration(recorder.elapsed))
        elif player.is_active:
            paused = player.state == "paused"
            self.status.set_status("Paused" if paused else "Playing", C.AMBER if paused else C.ACCENT_LIGHT)
            self.time.setText(f"Loop {player.loop_index}")
        else:
            self.status.set_status("Idle", C.TEXT_DIM)
            self.time.setText("")
        macro = self.app.current_macro()
        self.name.setText(elide(macro.name, font(12, QFont.Weight.DemiBold), 290) if macro else "No macro selected")
        active = recorder.is_active or player.is_active
        self.record.setEnabled(not active)
        self.play.setEnabled(not active and macro is not None)
        self.pause.setEnabled(active)
        self.stop.setEnabled(active or clicker.is_active)
        self.clicker.blockSignals(True)
        if self.clicker.isChecked() != clicker.is_active:
            self.clicker.setChecked(clicker.is_active)
        self.clicker.blockSignals(False)
        self.clicks.setText(f"{clicker.total:,} clicks" if clicker.is_active else "")
        self.pin.setText("Pinned" if self.app.settings.mini_on_top else "Pin")

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        path = QPainterPath()
        path.addRoundedRect(0.5, 0.5, self.width() - 1, self.height() - 1, 14, 14)
        p.fillPath(path, QColor("#0D0E13"))
        p.setPen(QPen(QColor(124, 107, 255, 70), 1))
        p.drawPath(path)
        p.end()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.windowHandle()
            if handle is not None and handle.startSystemMove():
                return
            self._drag = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag is not None:
            self.move(event.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag = None

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self.app.is_quitting:
            event.ignore()
            self.app.exit_mini()
