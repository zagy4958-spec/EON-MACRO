"""Settings: fully customisable hotkeys, recording behaviour and storage."""
from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Callable

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .. import combo as combo_util
from ..settings import DEFAULT_HOTKEYS
from ..theme import C, display_font, font
from .hotkey_field import HotkeyField
from .widgets import AnimatedButton, Card, Divider, ToggleSwitch, label

if TYPE_CHECKING:  # pragma: no cover
    from .window import MainWindow

HOTKEY_GROUPS: list[tuple[str, list[tuple[str, str, str]]]] = [
    ("RECORDING", [
        ("record_start", "Start recording", "Begin capturing mouse and keyboard"),
        ("record_pause", "Pause recording", "Temporarily hold the current take"),
        ("record_resume", "Resume recording", "Continue a paused recording"),
        ("record_stop", "Stop & save", "Finish the take and save the macro"),
    ]),
    ("PLAYBACK", [
        ("play_selected", "Play selected macro", "Run the highlighted macro"),
        ("playback_pause", "Pause / resume playback", "Toggle playback without stopping"),
        ("playback_stop", "Stop playback", "End playback immediately"),
        ("loop_infinite", "Loop forever", "Play the selected macro non-stop"),
    ]),
    ("LIBRARY", [
        ("next_macro", "Next macro", "Cycle forward through saved macros"),
        ("prev_macro", "Previous macro", "Cycle backward through saved macros"),
    ]),
    ("AUTO CLICKER", [
        ("clicker_toggle", "Toggle auto clicker", "Start or stop clicking"),
        ("clicker_start", "Start auto clicker", "Begin clicking"),
        ("clicker_stop", "Stop auto clicker", "Stop clicking immediately"),
        ("clicker_faster", "Increase click speed", "Next faster speed"),
        ("clicker_slower", "Decrease click speed", "Next slower speed"),
    ]),
    ("SAFETY", [
        ("stop_all", "Emergency stop", "Halt recording, playback and clicking"),
    ]),
]

ACTION_LABELS = {key: title for _, items in HOTKEY_GROUPS for key, title, _ in items}


class SettingsPage(QWidget):
    def __init__(self, app: "MainWindow", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self.fields: dict[str, HotkeyField] = {}
        self._build()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 14, 28, 0)
        root.setSpacing(14)

        header = QVBoxLayout()
        header.setSpacing(3)
        title = QLabel("Settings")
        title.setFont(display_font(25, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        subtitle = QLabel("Shortcuts, capture behaviour and local storage.")
        subtitle.setFont(font(12))
        subtitle.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        header.addWidget(title)
        header.addWidget(subtitle)
        root.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        self.content_layout = QVBoxLayout(content)
        self.content_layout.setContentsMargins(0, 2, 0, 24)
        self.content_layout.setSpacing(16)
        self.content_layout.addWidget(self._build_appearance())
        self.content_layout.addWidget(self._build_hotkeys())
        self.content_layout.addWidget(self._build_recording())
        self.content_layout.addWidget(self._build_storage())
        self.content_layout.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

    def _card_header(self, title: str, subtitle: str, action: QWidget | None = None) -> QVBoxLayout:
        head = QHBoxLayout()
        texts = QVBoxLayout()
        texts.setSpacing(3)
        t = QLabel(title)
        t.setFont(display_font(15, QFont.Weight.DemiBold))
        t.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        s = QLabel(subtitle)
        s.setWordWrap(True)
        s.setFont(font(11.5))
        s.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        texts.addWidget(t)
        texts.addWidget(s)
        head.addLayout(texts)
        head.addStretch(1)
        if action is not None:
            head.addWidget(action, 0, Qt.AlignmentFlag.AlignVCenter)
        wrapper = QVBoxLayout()
        wrapper.setSpacing(0)
        wrapper.addLayout(head)
        return wrapper

    def _build_appearance(self) -> QWidget:
        card = Card(radius=16)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 14, 22, 10)
        layout.setSpacing(0)
        self._toggle(layout, "Compact mode", "Less padding and smaller controls.",
                     "compact_mode", self.app.set_compact_mode)
        return card

    def _build_hotkeys(self) -> QWidget:
        card = Card(radius=16)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 20, 22, 22)
        layout.setSpacing(0)
        reset = AnimatedButton("Reset defaults", "repeat", kind="ghost", height=30, font_size=11)
        reset.clicked.connect(self._reset_hotkeys)
        layout.addLayout(self._card_header(
            "Global hotkeys",
            "Work system-wide, even when EON is minimised.",
            reset,
        ))
        layout.addSpacing(14)

        note = QLabel("Click a shortcut, then press the key combination you want. Esc cancels.")
        note.setWordWrap(True)
        note.setFont(font(10.5))
        note.setStyleSheet(
            f"color: {C.TEXT_DIM}; background: rgba(255,255,255,0.03);"
            " border: 1px solid rgba(255,255,255,0.05); border-radius: 8px; padding: 8px 10px;"
        )
        layout.addWidget(note)
        layout.addSpacing(8)

        for group, items in HOTKEY_GROUPS:
            layout.addSpacing(10)
            caption = QLabel(group)
            caption.setFont(font(9, QFont.Weight.DemiBold))
            caption.setStyleSheet(f"color: {C.TEXT_FAINT}; letter-spacing: 1.3px; background: transparent;")
            layout.addWidget(caption)
            layout.addSpacing(4)
            for key, title, desc in items:
                row = QWidget()
                row.setFixedHeight(52)
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(0, 0, 0, 0)
                row_layout.setSpacing(16)
                texts = QVBoxLayout()
                texts.setSpacing(2)
                name = QLabel(title)
                name.setFont(font(12.5, QFont.Weight.Medium))
                name.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
                sub = QLabel(desc)
                sub.setWordWrap(True)
                sub.setFont(font(10.5))
                sub.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
                texts.addWidget(name)
                texts.addWidget(sub)
                row_layout.addLayout(texts, 1)
                field = HotkeyField(self.app.settings.hotkeys.get(key, ""))
                field.captured.connect(lambda combo, k=key: self._assign(k, combo))
                field.capture_started.connect(lambda: self.app.hotkeys.set_suspended(True))
                field.capture_finished.connect(lambda: self.app.hotkeys.set_suspended(False))
                field.rejected.connect(lambda msg: self.app.toast(msg, "error"))
                self.fields[key] = field
                row_layout.addWidget(field, 0, Qt.AlignmentFlag.AlignVCenter)
                layout.addWidget(row)
                if (key, title, desc) != items[-1]:
                    layout.addWidget(Divider(color="#191C23"))
        return card

    def _build_recording(self) -> QWidget:
        card = Card(radius=16)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(0)
        layout.addLayout(self._card_header("Recording", "Choose what EON captures and how it behaves."))
        layout.addSpacing(12)

        self._toggle(layout, "Record mouse movement",
                     "Capture cursor paths, clicks and scrolling.",
                     "record_mouse_move", lambda v: self._set_setting("record_mouse_move", v))
        layout.addWidget(Divider(color="#191C23"))
        self._toggle(layout, "Record keyboard input",
                     "Capture key presses and releases.",
                     "record_keyboard", lambda v: self._set_setting("record_keyboard", v))
        layout.addWidget(Divider(color="#191C23"))
        self._toggle(layout, "Ignore EON's own window",
                     "Keeps EON's buttons and controls out of your recordings.",
                     "ignore_own_window", lambda v: self._set_setting("ignore_own_window", v))
        layout.addWidget(Divider(color="#191C23"))
        self._toggle(layout, "Minimise while recording",
                     "Get EON out of the way the moment capture starts.",
                     "minimize_on_record", lambda v: self._set_setting("minimize_on_record", v))
        layout.addWidget(Divider(color="#191C23"))
        self._toggle(layout, "Minimise to tray on close",
                     "Keep hotkeys alive in the background instead of quitting.",
                     "minimize_to_tray", lambda v: self._set_setting("minimize_to_tray", v))
        layout.addWidget(Divider(color="#191C23"))

        sample = QWidget()
        sample.setFixedHeight(56)
        row = QHBoxLayout(sample)
        row.setContentsMargins(0, 0, 0, 0)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        name = QLabel("Mouse sampling")
        name.setFont(font(12.5, QFont.Weight.Medium))
        name.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        sub = QLabel("Lower intervals are smoother but use more storage.")
        sub.setFont(font(10.5))
        sub.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        texts.addWidget(name)
        texts.addWidget(sub)
        row.addLayout(texts, 1)
        self.sample = QComboBox()
        self.sample.setFixedSize(160, 32)
        for text, value in (("Smooth · 6 ms", 6), ("Balanced · 12 ms", 12), ("Light · 20 ms", 20)):
            self.sample.addItem(text, value)
        idx = self.sample.findData(self.app.settings.move_throttle_ms)
        self.sample.setCurrentIndex(max(0, idx))
        self.sample.currentIndexChanged.connect(
            lambda _: self._set_setting("move_throttle_ms", int(self.sample.currentData()))
        )
        row.addWidget(self.sample, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(sample)

        layout.addSpacing(10)
        layout.addWidget(self._platform_note())
        return card

    def _build_storage(self) -> QWidget:
        card = Card(radius=16)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(0)
        layout.addLayout(self._card_header("Storage", "Macros are portable JSON files stored on this computer."))
        layout.addSpacing(12)
        path_row = QHBoxLayout()
        path_row.setSpacing(12)
        path = QLabel(str(self.app.store.base))
        path.setFont(font(11, mono=True))
        path.setMinimumWidth(80)
        path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        path.setStyleSheet(
            f"color: {C.TEXT_DIM}; background: rgba(255,255,255,0.03);"
            " border: 1px solid rgba(255,255,255,0.05); border-radius: 8px; padding: 9px 11px;"
        )
        path_row.addWidget(path, 1)
        open_btn = AnimatedButton("Open folder", "folder", kind="secondary", height=38, font_size=11.5)
        open_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.app.store.base)))
        )
        path_row.addWidget(open_btn)
        layout.addLayout(path_row)
        layout.addSpacing(10)
        hint = QLabel("Use Import and Export in the Macro library to move recordings between computers.")
        hint.setWordWrap(True)
        hint.setFont(font(10.5))
        hint.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent;")
        layout.addWidget(hint)
        return card

    def _platform_note(self) -> QWidget:
        if sys.platform == "darwin":
            text = ("macOS requires Accessibility and Input Monitoring permission for EON in System "
                    "Settings → Privacy & Security. Without it, global hooks stay inactive.")
        elif sys.platform.startswith("linux"):
            text = ("Global capture uses X11. Wayland sessions may block input recording or global "
                    "hotkeys depending on the compositor; ChromeOS Linux containers vary by device.")
        else:
            text = ("EON is optimised for Windows 10 and 11. Global hotkeys work system-wide, including "
                    "while EON is in the system tray.")
        note = QLabel(text)
        note.setWordWrap(True)
        note.setFont(font(10.5))
        note.setStyleSheet(
            f"color: {C.TEXT_DIM}; background: rgba(124,107,255,0.07);"
            " border: 1px solid rgba(124,107,255,0.16); border-radius: 9px; padding: 10px 12px;"
        )
        return note

    def _toggle(self, layout: QVBoxLayout, title: str, desc: str, key: str,
                callback: Callable[[bool], None]) -> None:
        row = QWidget()
        row.setFixedHeight(56)
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        name = QLabel(title)
        name.setFont(font(12.5, QFont.Weight.Medium))
        name.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        sub = QLabel(desc)
        sub.setWordWrap(True)
        sub.setFont(font(10.5))
        sub.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        texts.addWidget(name)
        texts.addWidget(sub)
        row_layout.addLayout(texts, 1)
        switch = ToggleSwitch()
        switch.setChecked(bool(getattr(self.app.settings, key)))
        switch.toggled.connect(callback)
        row_layout.addWidget(switch, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(row)

    # ----------------------------------------------------------------- actions
    def _set_setting(self, key: str, value) -> None:
        self.app.settings.set(key, value)

    def _assign(self, action: str, combo: str) -> None:
        if combo_util.typing_risk(combo):
            self.fields[action].set_combo(self.app.settings.hotkeys.get(action, ""))
            self.fields[action].flash_error()
            self.app.toast("Add Ctrl, Alt or Shift so normal typing isn't affected", "error")
            return
        hotkeys = dict(self.app.settings.hotkeys)
        for other, existing in hotkeys.items():
            if other != action and combo_util.normalize(existing) == combo:
                self.fields[action].set_combo(hotkeys.get(action, ""))
                self.fields[action].flash_error()
                self.app.toast(
                    f"Already used by “{ACTION_LABELS.get(other, other)}”", "error"
                )
                return
        hotkeys[action] = combo
        self.app.settings.set("hotkeys", hotkeys)
        self.app.hotkeys.reload(hotkeys)
        self.fields[action].set_combo(combo)
        self.app.refresh_hotkey_hints()
        self.app.toast(f"Shortcut saved · {combo_util.format_combo(combo)}", "success")

    def _reset_hotkeys(self) -> None:
        hotkeys = dict(DEFAULT_HOTKEYS)
        self.app.settings.set("hotkeys", hotkeys)
        self.app.hotkeys.reload(hotkeys)
        for key, field in self.fields.items():
            field.set_combo(hotkeys.get(key, ""))
        self.app.refresh_hotkey_hints()
        self.app.toast("Global shortcuts reset to defaults", "success")

    def refresh(self) -> None:
        for key, field in self.fields.items():
            field.set_combo(self.app.settings.hotkeys.get(key, ""))
