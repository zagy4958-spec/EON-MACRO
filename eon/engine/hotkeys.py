"""Fully customisable global hotkeys, active even when EON is minimised."""
from __future__ import annotations

import threading
import time
from typing import Any

from PySide6.QtCore import QObject, Signal

from .. import combo as combo_util
from ..settings import Settings
from . import keys as keylib

try:  # pragma: no cover - requires a desktop session
    from pynput import keyboard as pynput_keyboard

    AVAILABLE = True
except Exception:  # pragma: no cover
    pynput_keyboard = None  # type: ignore[assignment]
    AVAILABLE = False

DEBOUNCE_SECONDS = 0.35


class HotkeyManager(QObject):
    """Listens once for every shortcut; emits a simple action id."""

    triggered = Signal(str)
    error = Signal(str)

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self._bindings: dict[str, str] = {}
        self._listener: Any = None
        self._mods: set[str] = set()
        self._down: set[str] = set()
        self._last_fire: dict[str, float] = {}
        self._suspended = False
        self._lock = threading.Lock()
        self.reload()

    @property
    def available(self) -> bool:
        return AVAILABLE

    def reload(self, hotkeys: dict[str, str] | None = None) -> None:
        source = hotkeys if hotkeys is not None else getattr(self.settings, "hotkeys", {})
        with self._lock:
            self._bindings = {
                action: combo_util.normalize(combo)
                for action, combo in source.items()
                if combo
            }

    def set_suspended(self, value: bool) -> None:
        """Pause matching while the user is capturing a new shortcut."""
        self._suspended = bool(value)
        if value:
            self._mods.clear()

    def start(self) -> None:
        if not AVAILABLE or self._listener is not None:
            return
        try:
            listener = pynput_keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
            listener.daemon = True
            listener.start()
            self._listener = listener
        except Exception as exc:  # pragma: no cover
            self.error.emit(f"Global hotkeys unavailable: {exc}")

    def stop(self) -> None:
        listener = self._listener
        self._listener = None
        if listener is not None:
            try:
                listener.stop()
            except Exception:
                pass

    # -------------------------------------------------------------- internals
    def _on_press(self, key: Any) -> None:
        if self._suspended:
            return
        token = keylib.token_from_pynput(key)
        if not token:
            return
        if token in combo_util.MOD_ORDER:
            self._mods.add(token)
            return
        if token in self._down:
            return  # ignore OS auto-repeat
        self._down.add(token)
        combo = combo_util.normalize("+".join(sorted(self._mods) + [token]))
        action = self._match(combo)
        if action:
            now = time.perf_counter()
            if now - self._last_fire.get(action, 0.0) < DEBOUNCE_SECONDS:
                return
            self._last_fire[action] = now
            self.triggered.emit(action)

    def _on_release(self, key: Any) -> None:
        token = keylib.token_from_pynput(key)
        if not token:
            return
        if token in combo_util.MOD_ORDER:
            self._mods.discard(token)
        self._down.discard(token)

    def _match(self, combo: str) -> str | None:
        with self._lock:
            for action, binding in self._bindings.items():
                if binding and binding == combo:
                    return action
        return None
