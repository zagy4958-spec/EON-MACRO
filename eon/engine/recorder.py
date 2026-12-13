"""Global mouse and keyboard recorder built on pynput."""
from __future__ import annotations

import threading
import time
from typing import Any, Callable

from PySide6.QtCore import QObject, Signal

from .. import combo as combo_util
from ..models import Action, Macro
from ..settings import Settings
from . import keys as keylib

try:  # pragma: no cover - requires a desktop session
    from pynput import keyboard as pynput_keyboard
    from pynput import mouse as pynput_mouse

    AVAILABLE = True
    IMPORT_ERROR = ""
except Exception as exc:  # pragma: no cover
    pynput_keyboard = None  # type: ignore[assignment]
    pynput_mouse = None  # type: ignore[assignment]
    AVAILABLE = False
    IMPORT_ERROR = str(exc)

IDLE = "idle"
RECORDING = "recording"
PAUSED = "paused"

MAX_ACTIONS = 500_000


class Recorder(QObject):
    """Captures real input events with accurate relative timing."""

    error = Signal(str)
    limit_reached = Signal()

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.state = IDLE
        self._actions: list[Action] = []
        self._lock = threading.Lock()
        self._mouse_listener: Any = None
        self._key_listener: Any = None
        self._t0 = 0.0
        self._paused_total = 0.0
        self._pause_started = 0.0
        self._suppressed = False
        self._own_rect: tuple[float, float, float, float] | None = None
        self._own_active = False
        self._own_check = None
        self._last_move = 0.0
        self._last_move_pos: tuple[int, int] = (-1, -1)
        self._hotkey_combos: set[str] = set()
        self._mods: set[str] = set()
        self._limit_hit = False
        self.on_event: Callable[[], None] | None = None

    # ------------------------------------------------------------------ setup
    @property
    def available(self) -> bool:
        return AVAILABLE

    def set_own_window_rect(self, x: float, y: float, width: float, height: float) -> None:
        self._own_rect = (float(x), float(y), float(width), float(height))

    def set_own_window_active(self, active: bool) -> None:
        self._own_active = bool(active)

    def set_own_window_check(self, check) -> None:
        """Thread-safe callable that returns True when EON owns the foreground."""
        self._own_check = check

    def set_hotkeys(self, combos: set[str]) -> None:
        self._hotkey_combos = {combo_util.normalize(c) for c in combos if c}

    def set_suppressed(self, value: bool) -> None:
        """Ignore every event (used while EON plays a macro back)."""
        self._suppressed = bool(value)

    # ------------------------------------------------------------------ state
    @property
    def elapsed(self) -> float:
        if self.state == IDLE:
            return 0.0
        now = time.perf_counter()
        paused = self._paused_total
        if self.state == PAUSED:
            paused += now - self._pause_started
        return max(0.0, now - self._t0 - paused)

    @property
    def action_count(self) -> int:
        with self._lock:
            return len(self._actions)

    @property
    def is_active(self) -> bool:
        return self.state != IDLE

    def snapshot_actions(self) -> list[Action]:
        with self._lock:
            return list(self._actions)

    def recent_times(self, limit: int = 2000) -> list[float]:
        with self._lock:
            return [a.t for a in self._actions[-limit:]]

    # ------------------------------------------------------------ start / stop
    def start(self) -> bool:
        if self.state != IDLE:
            return False
        if not AVAILABLE:
            self.error.emit("Input hooks are unavailable. Install pynput and run on Windows.")
            return False
        with self._lock:
            self._actions.clear()
        self._limit_hit = False
        self._t0 = time.perf_counter()
        self._paused_total = 0.0
        self._last_move = 0.0
        self._last_move_pos = (-1, -1)
        self._mods.clear()
        try:
            self._mouse_listener = pynput_mouse.Listener(
                on_move=self._on_move, on_click=self._on_click, on_scroll=self._on_scroll
            )
            self._key_listener = pynput_keyboard.Listener(
                on_press=self._on_press, on_release=self._on_release
            )
            self._mouse_listener.daemon = True
            self._key_listener.daemon = True
            self._mouse_listener.start()
            self._key_listener.start()
        except Exception as exc:
            self._teardown_listeners()
            self.error.emit(f"Could not start recording: {exc}")
            return False
        self.state = RECORDING
        return True

    def pause(self) -> bool:
        if self.state != RECORDING:
            return False
        self._pause_started = time.perf_counter()
        self.state = PAUSED
        return True

    def resume(self) -> bool:
        if self.state != PAUSED:
            return False
        self._paused_total += time.perf_counter() - self._pause_started
        self.state = RECORDING
        return True

    def stop(self) -> Macro | None:
        if self.state == IDLE:
            return None
        was_active = self.state != IDLE
        self.state = IDLE
        self._teardown_listeners()
        if not was_active:
            return None
        with self._lock:
            actions = list(self._actions)
        if not actions:
            return None
        duration = max(actions[-1].t, 0.05)
        return Macro.create("", duration, actions)

    def _teardown_listeners(self) -> None:
        for listener in (self._mouse_listener, self._key_listener):
            try:
                if listener is not None:
                    listener.stop()
            except Exception:
                pass
        self._mouse_listener = None
        self._key_listener = None

    # ----------------------------------------------------------------- filters
    def _should_skip(self, x: int | None = None, y: int | None = None) -> bool:
        if self.state != RECORDING:
            return True
        if self.settings.ignore_own_window and self._own_check is not None:
            try:
                if self._own_check():
                    return True
            except Exception:
                pass
        if self.settings.ignore_own_window and self._own_active:
            if x is None and y is None:
                return True  # keyboard input while EON itself is focused
            if self._own_rect and x is not None and y is not None:
                rx, ry, rw, rh = self._own_rect
                if rx <= x <= rx + rw and ry <= y <= ry + rh:
                    return True
        if self._suppressed:
            return True
        return False

    def _stamp(self) -> float:
        return max(0.0, time.perf_counter() - self._t0 - self._paused_total)

    def _record(self, action: Action) -> None:
        with self._lock:
            if len(self._actions) >= MAX_ACTIONS:
                if not self._limit_hit:
                    self._limit_hit = True
                    self.limit_reached.emit()
                return
            self._actions.append(action)
        if self.on_event is not None:
            try:
                self.on_event()
            except Exception:
                pass

    # ------------------------------------------------------------ mouse hooks
    def _on_move(self, x: int, y: int) -> None:
        if self._should_skip(x, y) or not self.settings.record_mouse_move:
            return
        now = time.perf_counter()
        throttle = max(0.0, self.settings.move_throttle_ms / 1000.0)
        if now - self._last_move < throttle:
            return
        if abs(x - self._last_move_pos[0]) < 2 and abs(y - self._last_move_pos[1]) < 2:
            return
        self._last_move = now
        self._last_move_pos = (int(x), int(y))
        self._record(Action(self._stamp(), "move", {"x": int(x), "y": int(y)}))

    def _on_click(self, x: int, y: int, button: Any, pressed: bool) -> None:
        if self._should_skip(x, y):
            return
        name = getattr(button, "name", "left")
        self._record(Action(self._stamp(), "click", {
            "x": int(x), "y": int(y), "button": str(name), "pressed": bool(pressed)
        }))

    def _on_scroll(self, x: int, y: int, dx: int, dy: int) -> None:
        if self._should_skip(x, y):
            return
        self._record(Action(self._stamp(), "scroll", {
            "x": int(x), "y": int(y), "dx": int(dx), "dy": int(dy)
        }))

    # --------------------------------------------------------- keyboard hooks
    def _on_press(self, key: Any) -> None:
        token = keylib.token_from_pynput(key)
        if token in combo_util.MOD_ORDER:
            self._mods.add(token)
        combo = combo_util.normalize("+".join(sorted(self._mods) + [token])) if token else ""
        if combo and combo in self._hotkey_combos:
            return  # never capture EON's own shortcuts
        if self._should_skip() or not self.settings.record_keyboard:
            return
        self._record(Action(self._stamp(), "key", {"key": keylib.serialize(key), "pressed": True}))

    def _on_release(self, key: Any) -> None:
        token = keylib.token_from_pynput(key)
        combo = combo_util.normalize("+".join(sorted(self._mods) + [token])) if token else ""
        if token in combo_util.MOD_ORDER:
            self._mods.discard(token)
        if combo and combo in self._hotkey_combos:
            return
        if self._should_skip() or not self.settings.record_keyboard:
            return
        self._record(Action(self._stamp(), "key", {"key": keylib.serialize(key), "pressed": False}))
