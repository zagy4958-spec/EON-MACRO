"""Main application window and orchestration."""
from __future__ import annotations

import os
import re
import sys
from datetime import datetime

from PySide6.QtCore import QEasingCurve, QEvent, QPointF, QPropertyAnimation, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QGuiApplication,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QMenu,
    QFrame,
    QScrollArea,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .. import combo as combo_util
from .. import macro_io
from ..engine.clicker import AutoClicker, ClickConfig
from ..engine.hotkeys import HotkeyManager
from ..engine.player import Player
from ..engine.recorder import Recorder
from ..engine.winutil import IS_WINDOWS
from ..engine import winutil
from ..models import Macro, format_key_count
from ..settings import Settings
from ..storage import MacroStore
from ..theme import C, font
from .branding import app_icon, logo_pixmap, tray_pixmap
from .chrome import Grip, Sidebar, TitleBar
from .clicker_page import ClickerPage
from .dashboard import Dashboard
from .dialogs import ConfirmDialog, InfoDialog, RenameDialog
from .library import Library
from .mini import MiniWindow
from .settings_page import SettingsPage
from .toast import ToastManager


class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.settings = Settings()
        self.store = MacroStore()
        self.macros: list[Macro] = self.store.load_all()
        self.current_id: str | None = self.macros[0].id if self.macros else None
        self.current_page = "dashboard"
        self._quitting = False
        self._hwnd = 0
        self._fade_anim = None

        self.recorder = Recorder(self.settings)
        self.player = Player()
        self.hotkeys = HotkeyManager(self.settings)
        self.hotkeys.reload(self.settings.hotkeys)
        self.clicker = AutoClicker()
        self.clicker.sink = self.recorder
        self.clicker.blocked = self._cursor_over_eon
        self._own_rects: tuple = ()
        self._clicker_from_recording = False
        self.mini: MiniWindow | None = None
        self._scrolls: dict[str, QScrollArea] = {}

        self.setWindowTitle("EON — Macro Recorder")
        self.setWindowIcon(app_icon())
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(650, 450)
        self.resize(900, 600)

        self._build()
        self._connect()
        self._setup_tray()
        self.hotkeys.start()
        self.refresh_hotkey_hints()
        self._restore_geometry()
        self.setMouseTracking(True)
        QApplication.instance().installEventFilter(self)

        self.tick_timer = QTimer(self)
        self.tick_timer.setInterval(100)
        self.tick_timer.timeout.connect(self._tick)
        self.tick_timer.start()

        self.navigate("dashboard", force=True)

    # ------------------------------------------------------------------- build
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        self.sidebar = Sidebar()
        root.addWidget(self.sidebar)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        self.titlebar = TitleBar()
        right.addWidget(self.titlebar)

        self.stack = QStackedWidget()
        self.dashboard = Dashboard(self)
        self.library = Library(self)
        self.settings_page = SettingsPage(self)
        self.clicker_page = ClickerPage(self)
        for key, page in (("dashboard", self.dashboard), ("library", self.library),
                          ("settings", self.settings_page), ("clicker", self.clicker_page)):
            if key in ("dashboard", "clicker"):
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setFrameShape(QFrame.Shape.NoFrame)
                scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                scroll.setWidget(page)
                self._scrolls[key] = scroll
                self.stack.addWidget(scroll)
            else:
                self.stack.addWidget(page)
        right.addWidget(self.stack, 1)
        root.addLayout(right, 1)

        self.grip = Grip(self)
        self.grip.raise_()
        self.toasts = ToastManager(self)

    def _connect(self) -> None:
        self.sidebar.navigate.connect(self.navigate)
        self.titlebar.min_btn.clicked.connect(self.showMinimized)
        self.titlebar.mini_btn.clicked.connect(self.enter_mini)
        self.clicker.error.connect(lambda msg: self.toast(msg, "error"))
        self.clicker.state_changed.connect(self._on_clicker_state)
        self.titlebar.max_btn.clicked.connect(self.toggle_maximize)
        self.titlebar.close_btn.clicked.connect(self.close)
        self.hotkeys.triggered.connect(self.handle_hotkey)
        self.hotkeys.error.connect(lambda msg: self.toast(msg, "error"))
        self.recorder.error.connect(lambda msg: self.toast(msg, "error"))
        self.recorder.limit_reached.connect(self._on_action_limit)
        self.player.error.connect(lambda msg: self.toast(msg, "error"))
        self.player.finished.connect(self._on_playback_finished)

    # ------------------------------------------------------------------- paint
    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        radius = 0 if self.isMaximized() else 16
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        p.setClipPath(path)

        base = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        base.setColorAt(0.0, QColor("#0C0D12"))
        base.setColorAt(1.0, QColor("#08090C"))
        p.fillPath(path, base)

        side = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        side.setColorAt(0.0, QColor("#0D0E13"))
        side.setColorAt(1.0, QColor("#090A0E"))
        p.fillRect(QRectF(0, 0, self.sidebar.width(), self.height()), side)

        glow = QRadialGradient(QPointF(150, -80), 640)
        glow.setColorAt(0.0, QColor(124, 107, 255, 34))
        glow.setColorAt(1.0, QColor(124, 107, 255, 0))
        p.fillRect(rect, glow)

        glow2 = QRadialGradient(QPointF(self.width() - 80, self.height() + 120), 700)
        glow2.setColorAt(0.0, QColor(91, 141, 255, 24))
        glow2.setColorAt(1.0, QColor(91, 141, 255, 0))
        p.fillRect(rect, glow2)

        p.setPen(QPen(QColor(255, 255, 255, 20), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.end()

    # ------------------------------------------------------------------- pages
    def navigate(self, key: str, force: bool = False) -> None:
        if key == self.current_page and not force:
            return
        mapping = {"dashboard": (0, "Dashboard"), "library": (1, "Macro library"),
                   "settings": (2, "Settings"), "clicker": (3, "Auto Clicker")}
        if key not in mapping:
            return
        index, title = mapping[key]
        self.current_page = key
        self.stack.setCurrentIndex(index)
        self.sidebar.set_active(key)
        self.titlebar.set_context(title)
        page = self.stack.widget(index)
        page.setGraphicsEffect(None)
        effect = QGraphicsOpacityEffect(page)
        effect.setOpacity(0.35)
        page.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", page)
        anim.setDuration(170)
        anim.setStartValue(0.35)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start()
        self._fade_anim = anim
        if key == "dashboard":
            self.dashboard.refresh()
        elif key == "library":
            self.library.refresh()
        elif key == "clicker":
            self.clicker_page.refresh()
        else:
            self.settings_page.refresh()
        self.toasts.reposition()

    # ---------------------------------------------------------------- helpers
    def current_macro(self) -> Macro | None:
        for macro in self.macros:
            if macro.id == self.current_id:
                return macro
        return None

    def toast(self, message: str, kind: str = "info") -> None:
        self.toasts.show(message, kind)
        if self.mini is not None and self.mini.isVisible() and kind == "error":
            self.mini.name.setText(message)

    def refresh_hotkey_hints(self) -> None:
        self.sidebar.update_hotkeys(self.settings.hotkeys)
        self.recorder.set_hotkeys(set(self.settings.hotkeys.values()))

    def _refresh_ui(self) -> None:
        self.dashboard.refresh()
        if self.current_page == "library":
            self.library.refresh()
        elif self.current_page == "clicker":
            self.clicker_page.refresh()
        if self.mini is not None:
            self.mini.tick()

    # ------------------------------------------------------------ auto clicker
    def click_config(self) -> ClickConfig:
        return ClickConfig.from_dict(self.settings.clicker)

    def cursor_position(self) -> tuple[int, int] | None:
        try:
            from pynput import mouse

            x, y = mouse.Controller().position
            return int(x), int(y)
        except Exception:
            point = QCursor.pos()
            return point.x(), point.y()

    def start_clicker(self) -> bool:
        started = self.clicker.start(self.click_config())
        self._refresh_ui()
        return started

    def stop_clicker(self) -> None:
        self.clicker.stop()
        self._clicker_from_recording = False
        self._refresh_ui()

    def toggle_clicker(self) -> None:
        if self.clicker.is_active:
            self.stop_clicker()
        else:
            self.start_clicker()

    def change_click_speed(self, direction: int) -> None:
        self.clicker.config.cps = self.clicker.config.cps if self.clicker.is_active else self.click_config().cps
        cps = self.clicker.step_speed(direction)
        config = self.click_config().to_dict()
        config["cps"] = cps
        self.settings.set("clicker", config)
        self.clicker_page.show_speed(cps)
        self.toast(f"Click speed · {'Max' if not cps else f'{cps:g} CPS'}", "info")

    def set_clicker_while_recording(self, on: bool) -> None:
        self.settings.set("clicker_while_recording", bool(on))
        if self.recorder.is_active:
            if on and not self.clicker.is_active:
                self._clicker_from_recording = self.clicker.start(self.click_config())
                if self.recorder.state == "paused":
                    self.clicker.pause()
            elif not on:
                self.stop_clicker()
        self._refresh_ui()

    def _on_clicker_state(self, active: bool) -> None:
        self._refresh_ui()

    def _cursor_over_eon(self, x: int, y: int) -> bool:
        """Called from the clicker thread, so it only reads cached values."""
        if IS_WINDOWS:
            return winutil.own_process_at(x, y)
        return any(left <= x <= left + w and top <= y <= top + h for left, top, w, h in self._own_rects)

    def _sync_own_windows(self) -> None:
        rects = []
        active = False
        for window in (self, self.mini):
            if window is None or not window.isVisible() or window.isMinimized():
                continue
            geo = window.frameGeometry()
            on_top = window is self.mini and self.settings.mini_on_top
            if window.isActiveWindow() or on_top:
                scale = window.devicePixelRatioF() if sys.platform.startswith("linux") else 1.0
                rect = (geo.x() * scale, geo.y() * scale, geo.width() * scale, geo.height() * scale)
                rects.append(rect)
                active = active or window.isActiveWindow()
        dialog = QApplication.activeModalWidget()
        if dialog is not None:
            active = True
        self._own_rects = tuple(rects)
        if rects:
            self.recorder.set_own_window_rect(*rects[0])
        self.recorder.set_own_window_active(active)

    # --------------------------------------------------------------- mini mode
    def enter_mini(self) -> None:
        if self.mini is None:
            self.mini = MiniWindow(self)
        screen = self.screen().availableGeometry()
        self._save_geometry()
        self.mini.move(screen.right() - self.mini.width() - 24, screen.bottom() - self.mini.height() - 24)
        self.mini.tick()
        self.mini.show()
        self.hide()
        self._sync_own_windows()

    def exit_mini(self) -> None:
        if self.mini is not None:
            self.mini.hide()
        self.show_window()
        self._refresh_ui()

    @property
    def is_quitting(self) -> bool:
        return self._quitting

    # --------------------------------------------------- layout and geometry
    def apply_layout(self) -> None:
        compact = bool(self.settings.compact_mode)
        rail = self.width() < 820
        self.sidebar.set_rail(rail, compact, self.height())
        self.dashboard.set_compact(compact)
        for page in (self.library, self.settings_page, self.clicker_page):
            layout = page.layout()
            margins = 12 if compact or rail else 20
            layout.setContentsMargins(margins, 6 if compact else 8, margins,
                                      0 if page is self.settings_page else margins)
        self.update()

    def set_compact_mode(self, on: bool) -> None:
        self.settings.set("compact_mode", bool(on))
        self.apply_layout()

    def _restore_geometry(self) -> None:
        saved = self.settings.window_geometry
        if len(saved) == 4 and all(isinstance(v, int) for v in saved):
            rect = QRect(*saved)
            # Only restore a position that is still on a connected screen.
            if any(s.availableGeometry().intersects(rect) for s in QGuiApplication.screens()):
                self.setGeometry(rect)
        else:
            screen = QGuiApplication.primaryScreen()
            if screen is not None:
                area = screen.availableGeometry()
                self.resize(min(900, area.width()), min(600, area.height()))
                self.move(area.center() - self.rect().center())
        if self.settings.window_maximized:
            self.setWindowState(Qt.WindowState.WindowMaximized)
            self.titlebar.max_btn.set_icon("restore")
        self.apply_layout()

    def _save_geometry(self) -> None:
        self.settings.set("window_maximized", self.isMaximized())
        if not self.isMaximized() and not self.isMinimized():
            geo = self.geometry()
            self.settings.set("window_geometry", [geo.x(), geo.y(), geo.width(), geo.height()])

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        """Let the frameless window be resized from any edge."""
        if (event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton
                and isinstance(obj, QWidget) and obj.window() is self and not self.isMaximized()):
            point = self.mapFromGlobal(event.globalPosition().toPoint())
            margin = 5
            edges = Qt.Edge(0)
            if point.x() <= margin:
                edges |= Qt.Edge.LeftEdge
            if point.x() >= self.width() - margin:
                edges |= Qt.Edge.RightEdge
            if point.y() <= margin:
                edges |= Qt.Edge.TopEdge
            if point.y() >= self.height() - margin:
                edges |= Qt.Edge.BottomEdge
            handle = self.windowHandle()
            if edges and handle is not None and handle.startSystemResize(edges):
                return True
        return False

    # --------------------------------------------------------------- recording
    def start_recording(self) -> None:
        if self.player.is_active:
            self.toast("Stop playback before recording", "error")
            return
        if self.recorder.is_active:
            self.toast("Already recording", "info")
            return
        self.recorder.set_hotkeys(set(self.settings.hotkeys.values()))
        if self.recorder.start():
            if self.settings.clicker_while_recording and not self.clicker.is_active:
                self._clicker_from_recording = self.clicker.start(self.click_config())
            self._refresh_ui()
            if self.settings.minimize_on_record:
                self.showMinimized()

    def stop_recording(self, notify: bool = True) -> None:
        if not self.recorder.is_active:
            return
        # Release any held click before the hooks are removed.
        if self._clicker_from_recording:
            self.clicker.stop()
            self._clicker_from_recording = False
        macro = self.recorder.stop()
        if macro is None or not macro.actions:
            if notify:
                self.toast("Nothing captured — no macro saved", "info")
            self._refresh_ui()
            return
        macro.name = datetime.now().strftime("Recording %b %d · %H:%M")
        try:
            self.store.save(macro)
        except OSError as exc:
            self.toast(f"Could not save macro: {exc}", "error")
            return
        self.macros.insert(0, macro)
        self.current_id = macro.id
        if notify:
            self.toast(f"Macro saved · {format_key_count(macro.action_count)}", "success")
        self._refresh_ui()

    def toggle_recording(self) -> None:
        if self.recorder.is_active:
            self.stop_recording()
        else:
            self.start_recording()

    def pause_recording(self) -> None:
        if self.recorder.state != "recording":
            return
        if self._clicker_from_recording:
            self.clicker.pause()
        self.recorder.pause()

    def resume_recording(self) -> None:
        if self.recorder.state != "paused":
            return
        self.recorder.resume()
        self.clicker.resume()

    def pause_resume(self) -> None:
        if self.recorder.state == "recording":
            self.pause_recording()
        elif self.recorder.state == "paused":
            self.resume_recording()
        elif self.player.state == "playing":
            self.player.pause()
        elif self.player.state == "paused":
            self.player.resume()
        self.dashboard.tick()

    def stop_all(self) -> None:
        self.clicker.stop()  # first: clicking must end immediately
        self._clicker_from_recording = False
        if self.player.is_active:
            self.player.stop()
        if self.recorder.is_active:
            self.stop_recording()
        self._refresh_ui()

    # ---------------------------------------------------------------- playback
    def play_current(self) -> None:
        macro = self.current_macro()
        if macro is None:
            self.toast("Select a macro to play", "error")
            return
        if self.recorder.is_active:
            self.toast("Stop recording before playback", "error")
            return
        if self.player.is_active:
            self.toast("Playback is already running", "info")
            return
        started = self.player.start(
            macro,
            speed=self.settings.playback_speed,
            loops=self.settings.loop_count,
            infinite=self.settings.loop_infinite,
            start_delay=self.settings.start_delay,
        )
        if started:
            self._refresh_ui()

    def play_macro_id(self, macro_id: str) -> None:
        self.select_macro(macro_id)
        self.play_current()

    def _on_playback_finished(self) -> None:
        self.dashboard.refresh()

    def _on_action_limit(self) -> None:
        if self.recorder.is_active:
            self.stop_recording()
            self.toast("Action limit reached · recording saved", "info")

    def set_speed(self, value) -> None:
        self.settings.set("playback_speed", float(value))

    def set_loops(self, value: int) -> None:
        self.settings.set("loop_count", int(value))

    def set_infinite(self, value: bool) -> None:
        self.settings.set("loop_infinite", bool(value))
        self.dashboard.loops.setEnabled(not value)

    def set_start_delay(self, value: int) -> None:
        self.settings.set("start_delay", float(value))

    # ----------------------------------------------------------------- library
    def select_macro(self, macro_id: str) -> None:
        if not any(m.id == macro_id for m in self.macros):
            return
        self.current_id = macro_id
        self.dashboard.refresh()
        if self.current_page == "library":
            self.library.refresh()

    def cycle_macro(self, delta: int) -> None:
        if not self.macros:
            return
        ids = [m.id for m in self.macros]
        try:
            index = ids.index(self.current_id) if self.current_id else 0
        except ValueError:
            index = 0
        index = (index + delta) % len(ids)
        self.select_macro(ids[index])

    def rename_macro(self, macro_id: str) -> None:
        macro = next((m for m in self.macros if m.id == macro_id), None)
        if macro is None:
            return
        dialog = RenameDialog(self, macro.name)
        if dialog.exec() and dialog.value():
            updated = self.store.rename(macro_id, dialog.value())
            if updated is not None:
                macro.name = updated.name
                self._refresh_ui()
                self.toast("Macro renamed", "success")

    def duplicate_macro(self, macro_id: str) -> None:
        copy = self.store.duplicate(macro_id)
        if copy is None:
            self.toast("Could not duplicate that macro", "error")
            return
        self.macros.insert(0, copy)
        self.current_id = copy.id
        self._refresh_ui()
        self.toast("Macro duplicated", "success")

    def delete_macro(self, macro_id: str) -> None:
        macro = next((m for m in self.macros if m.id == macro_id), None)
        if macro is None:
            return
        if self.settings.confirm_delete:
            dialog = ConfirmDialog(
                self,
                "Delete macro?",
                f"“{macro.name}” will be permanently removed from this computer.",
                "Delete",
            )
            if not dialog.exec():
                return
        self.store.delete(macro_id)
        self.macros = [m for m in self.macros if m.id != macro_id]
        if self.current_id == macro_id:
            self.current_id = self.macros[0].id if self.macros else None
        self._refresh_ui()
        self.toast("Macro deleted", "info")

    def export_macro(self, macro_id: str) -> None:
        macro = next((m for m in self.macros if m.id == macro_id), None)
        if macro is None:
            return
        safe = re.sub(r'[\\/:*?"<>|]', "", macro.name).strip() or "eon-macro"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export macro", os.path.join(os.path.expanduser("~"), f"{safe}.eon.json"),
            "EON macro (*.eon.json);;JSON (*.json)",
        )
        if not path:
            return
        payload = macro_io.build_payload(macro, {
            "playback_speed": self.settings.playback_speed,
            "loop_count": self.settings.loop_count,
            "loop_infinite": self.settings.loop_infinite,
            "start_delay": self.settings.start_delay,
        })
        ok, error = macro_io.write_payload(path, payload)
        if ok:
            self.toast("Macro exported", "success")
        else:
            self.toast(f"Export failed: {error}", "error")

    def import_macro(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import macro", os.path.expanduser("~"),
            "EON macro (*.eon.json *.json);;All files (*)",
        )
        if not path:
            return
        payload, error = macro_io.read_payload(path)
        if payload is None:
            self.toast(error, "error")
            return
        macro, warnings, playback = macro_io.parse_payload(payload)
        if macro is None:
            self.toast(warnings[0] if warnings else "Could not import that macro", "error")
            return
        macro.name = self._unique_name(macro.name)
        try:
            self.store.save(macro)
        except OSError as exc:
            self.toast(f"Could not save import: {exc}", "error")
            return
        self.macros.insert(0, macro)
        self.current_id = macro.id
        for key, value in playback.items():
            self.settings.set(key, value)
        self._refresh_ui()
        if warnings:
            InfoDialog(self, "Macro imported", "\n".join(warnings)).exec()
        else:
            self.toast(f"Macro imported · {format_key_count(macro.action_count)}", "success")

    def _unique_name(self, name: str) -> str:
        existing = {m.name for m in self.macros}
        if name not in existing:
            return name
        index = 2
        while f"{name} ({index})" in existing:
            index += 1
        return f"{name} ({index})"

    # ----------------------------------------------------------------- hotkeys
    def handle_hotkey(self, action: str) -> None:
        if action == "record_start":
            if self.recorder.is_active:
                self.toast("Already recording", "info")
            else:
                self.start_recording()
        elif action == "record_pause":
            if self.recorder.state == "recording":
                self.pause_recording()
                self.dashboard.tick()
        elif action == "record_resume":
            if self.recorder.state == "paused":
                self.resume_recording()
                self.dashboard.tick()
        elif action == "record_stop":
            self.stop_recording()
        elif action == "play_selected":
            self.play_current()
        elif action == "playback_pause":
            if self.player.state == "playing":
                self.player.pause()
            elif self.player.state == "paused":
                self.player.resume()
            self.dashboard.tick()
        elif action == "playback_stop":
            if self.player.is_active:
                self.player.stop()
                self.dashboard.refresh()
        elif action == "next_macro":
            self.cycle_macro(1)
        elif action == "prev_macro":
            self.cycle_macro(-1)
        elif action == "loop_infinite":
            macro = self.current_macro()
            if macro is None:
                self.toast("Select a macro to loop", "error")
                return
            if self.player.is_active:
                self.toast("Playback is already running", "info")
                return
            if self.recorder.is_active:
                self.toast("Stop recording before playback", "error")
                return
            self.player.start(macro, speed=self.settings.playback_speed, loops=1,
                              infinite=True, start_delay=self.settings.start_delay)
            self._refresh_ui()
        elif action == "clicker_toggle":
            self.toggle_clicker()
        elif action == "clicker_start":
            if not self.clicker.is_active:
                self.start_clicker()
        elif action == "clicker_stop":
            self.stop_clicker()
        elif action == "clicker_faster":
            self.change_click_speed(1)
        elif action == "clicker_slower":
            self.change_click_speed(-1)
        elif action == "stop_all":
            active = self.player.is_active or self.recorder.is_active or self.clicker.is_active
            self.stop_all()
            if active:
                self.toast("All activity stopped", "info")

    # -------------------------------------------------------------------- tray
    def _setup_tray(self) -> None:
        self.tray: QSystemTrayIcon | None = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(tray_pixmap(32), self)
        self.tray.setToolTip("EON — Macro Recorder")
        menu = QMenu()
        show_action = QAction("Show EON", menu)
        show_action.triggered.connect(self.show_window)
        menu.addAction(show_action)
        menu.addSeparator()
        record_action = QAction("Start / stop recording", menu)
        record_action.triggered.connect(self.toggle_recording)
        menu.addAction(record_action)
        play_action = QAction("Play selected macro", menu)
        play_action.triggered.connect(self.play_current)
        menu.addAction(play_action)
        clicker_action = QAction("Start / stop auto clicker", menu)
        clicker_action.triggered.connect(self.toggle_clicker)
        menu.addAction(clicker_action)
        stop_action = QAction("Stop all activity", menu)
        stop_action.triggered.connect(self.stop_all)
        menu.addAction(stop_action)
        menu.addSeparator()
        quit_action = QAction("Quit EON", menu)
        quit_action.triggered.connect(self.quit_app)
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_window()

    def show_window(self) -> None:
        if self.mini is not None:
            self.mini.hide()
        self.showMaximized() if self.settings.window_maximized else self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_app(self) -> None:
        self._quitting = True
        self.close()

    # ------------------------------------------------------------------ events
    def toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
            self.titlebar.max_btn.set_icon("square")
            self.titlebar.max_btn.setToolTip("Maximize")
        else:
            self.showMaximized()
            self.titlebar.max_btn.set_icon("restore")
            self.titlebar.max_btn.setToolTip("Restore")
        self.update()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.grip.move(self.width() - 22, self.height() - 22)
        self.grip.setVisible(not self.isMaximized())
        self.apply_layout()
        self.toasts.reposition()
        self._update_own_geometry()

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        self._update_own_geometry()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if IS_WINDOWS and not self._hwnd:
            self._hwnd = int(self.winId())
            hwnd = self._hwnd
            self.recorder.set_own_window_check(winutil.own_process_foreground)
        self._update_own_geometry()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() == event.Type.ActivationChange:
            self._sync_own_windows()
        if event.type() == event.Type.WindowStateChange:
            self.grip.setVisible(not self.isMaximized())
            self.update()

    def _update_own_geometry(self) -> None:
        self._sync_own_windows()

    def _tick(self) -> None:
        if self.current_page == "dashboard" and (self.recorder.is_active or self.player.is_active):
            self.dashboard.tick()
        if self.clicker.is_active or self.recorder.is_active:
            self._sync_own_windows()
        if self.current_page == "clicker" and self.clicker.is_active:
            self.clicker_page.tick()
        if self.mini is not None and self.mini.isVisible():
            self.mini.tick()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.isVisible():
            self._save_geometry()
        if not self._quitting and self.settings.minimize_to_tray and self.tray is not None:
            event.ignore()
            self.hide()
            self.tray.showMessage(
                "EON is still running",
                "Global hotkeys stay active. Double-click the tray icon to reopen.",
                QSystemTrayIcon.MessageIcon.Information,
                2600,
            )
            return
        self._quitting = True
        self.clicker.stop()
        self.player.stop(wait=True)
        if self.recorder.is_active:
            self.stop_recording(notify=False)
        self.hotkeys.stop()
        if self.mini is not None:
            self.mini.close()
        QApplication.instance().removeEventFilter(self)
        if self.tray is not None:
            self.tray.hide()
        event.accept()
        app = QApplication.instance()
        if app is not None:
            app.quit()
