"""Macro playback engine with speed control, looping and precise timing."""
from __future__ import annotations

import heapq
import threading
import time
from typing import Any

from PySide6.QtCore import QObject, Signal

from ..models import Action, Macro
from . import keys as keylib
from . import winutil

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
PLAYING = "playing"
PAUSED = "paused"


def _repeat_ticks(action: Action):
    """Expand a repeat action lazily, so long sessions use almost no memory."""
    data = action.data
    per_tick = 2 if data.get("style") == "double" else 1
    remaining = max(0, int(data.get("count", 0)))
    interval = max(0.001, float(data.get("interval", 0.1)))
    index = 0
    while remaining > 0:
        clicks = min(per_tick, remaining)
        yield Action(action.t + index * interval, "tick", {**data, "clicks": clicks})
        remaining -= clicks
        index += 1


def iter_events(actions: list[Action]):
    """All events of a macro in time order, with repeat actions interleaved."""
    repeats = [_repeat_ticks(a) for a in actions if a.kind == "repeat"]
    if not repeats:
        return iter(actions)
    plain = (a for a in actions if a.kind != "repeat")
    return heapq.merge(plain, *repeats, key=lambda a: a.t)


class Player(QObject):
    """Plays a macro on a background thread, emitting light-weight signals."""

    state_changed = Signal(str)
    finished = Signal()
    loop_changed = Signal(int, int)
    error = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.state = IDLE
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._run = threading.Event()
        self._run.set()
        self._macro: Macro | None = None
        self._speed = 1.0
        self._loops = 1
        self._infinite = False
        self._delay = 0.0
        self.loop_index = 0
        self.loop_total = 0
        self.progress = 0.0
        self._pos = (0, 0)
        self._mouse: Any = None
        self._keyboard: Any = None

    # ------------------------------------------------------------------ state
    @property
    def is_active(self) -> bool:
        return self.state != IDLE

    def start(
        self,
        macro: Macro,
        speed: float = 1.0,
        loops: int = 1,
        infinite: bool = False,
        start_delay: float = 0.0,
    ) -> bool:
        if not AVAILABLE:
            self.error.emit("Input hooks are unavailable. Install pynput and run on Windows.")
            return False
        if not macro.actions:
            self.error.emit("This macro has no actions to play.")
            return False
        self.stop(wait=True)
        self._macro = macro
        self._speed = max(0.1, min(10.0, float(speed or 1.0)))
        self._infinite = bool(infinite)
        self._loops = max(1, int(loops or 1))
        self._delay = max(0.0, float(start_delay or 0.0))
        self.loop_index = 0
        self.loop_total = 0 if self._infinite else self._loops
        self.progress = 0.0
        self._pos = (-1, -1)
        self._held: set = set()
        self._stop.clear()
        self._run.set()
        self._mouse = pynput_mouse.Controller()
        self._keyboard = pynput_keyboard.Controller()
        self.state = PLAYING
        self.state_changed.emit(self.state)
        self._thread = threading.Thread(target=self._playback, name="EON-Playback", daemon=True)
        self._thread.start()
        return True

    def pause(self) -> None:
        if self.state != PLAYING:
            return
        self._run.clear()
        self.state = PAUSED
        self.state_changed.emit(self.state)

    def resume(self) -> None:
        if self.state != PAUSED:
            return
        self.state = PLAYING
        self.state_changed.emit(self.state)
        self._run.set()

    def stop(self, wait: bool = False) -> None:
        self._stop.set()
        self._run.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            if wait and thread is not threading.current_thread():
                thread.join(timeout=2.0)
        self._thread = None
        if self.state != IDLE:
            self.state = IDLE
            self.state_changed.emit(self.state)

    # --------------------------------------------------------------- playback
    def _playback(self) -> None:
        macro = self._macro
        if macro is None:
            self._finish()
            return
        actions = macro.actions
        duration = max(macro.duration, 0.001)
        failed = 0
        try:
            if self._delay > 0 and not self._wait_seconds(self._delay):
                return
            loop = 0
            while not self._stop.is_set():
                loop += 1
                self.loop_index = loop
                self.loop_changed.emit(loop, 0 if self._infinite else self._loops)
                base = time.perf_counter()
                paused_total = 0.0
                last_t = 0.0
                done = 0
                for action in iter_events(actions):
                    if self._stop.is_set():
                        return
                    target = base + action.t / self._speed + paused_total
                    while True:
                        if self._stop.is_set():
                            return
                        if not self._run.is_set():
                            pause_start = time.perf_counter()
                            while not self._run.is_set():
                                if self._stop.is_set():
                                    return
                                time.sleep(0.01)
                            paused_total += time.perf_counter() - pause_start
                            target = base + action.t / self._speed + paused_total
                            continue
                        remaining = target - time.perf_counter()
                        if remaining <= 0:
                            break
                        if remaining > 0.003:
                            time.sleep(min(remaining - 0.0015, 0.02))
                        else:
                            # sub-millisecond spin keeps dense mouse paths smooth
                            pass
                    if not self._dispatch(action):
                        failed += 1
                    done += 1
                    last_t = action.t
                    self.progress = min(1.0, last_t / duration)
                self.progress = 1.0
                self._release_held()
                if self._stop.is_set():
                    return
                if not self._infinite and loop >= self._loops:
                    break
                time.sleep(0.06)
            if failed:
                self.error.emit(f"{failed} event{'s' if failed != 1 else ''} could not be played on this system")
        except Exception as exc:  # pragma: no cover - defensive
            self.error.emit(f"Playback error: {exc}")
        finally:
            self._release_held()
            self._finish()

    def _release_held(self) -> None:
        """Never leave a button or key stuck down after stopping."""
        held, self._held = getattr(self, "_held", set()), set()
        for kind, item in held:
            try:
                (self._mouse if kind == "button" else self._keyboard).release(item)
            except Exception:
                pass

    def _finish(self) -> None:
        self.state = IDLE
        self.progress = 0.0
        self.state_changed.emit(self.state)
        self.finished.emit()

    def _wait_seconds(self, seconds: float) -> bool:
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            if self._stop.is_set():
                return False
            if not self._run.is_set():
                time.sleep(0.01)
                end += 0.01
                continue
            time.sleep(0.01)
        return True

    # --------------------------------------------------------------- dispatch
    def _move(self, x: int, y: int) -> None:
        if (x, y) != self._pos:
            self._mouse.position = (x, y)
            self._pos = (x, y)

    def _dispatch(self, action: Action) -> bool:
        data = action.data
        try:
            if action.kind == "move":
                self._move(int(data.get("x", 0)), int(data.get("y", 0)))
            elif action.kind == "click":
                self._move(int(data.get("x", 0)), int(data.get("y", 0)))
                button = getattr(pynput_mouse.Button, str(data.get("button", "left")), pynput_mouse.Button.left)
                if data.get("pressed"):
                    self._mouse.press(button)
                    self._held.add(("button", button))
                else:
                    self._mouse.release(button)
                    self._held.discard(("button", button))
            elif action.kind == "scroll":
                self._move(int(data.get("x", 0)), int(data.get("y", 0)))
                self._mouse.scroll(int(data.get("dx", 0)), int(data.get("dy", 0)))
            elif action.kind == "key":
                key = keylib.deserialize(dict(data.get("key") or {}))
                if key is None:
                    return False
                if data.get("pressed"):
                    self._keyboard.press(key)
                    self._held.add(("key", key))
                else:
                    self._keyboard.release(key)
                    self._held.discard(("key", key))
            elif action.kind == "tick":
                if not data.get("follow"):
                    self._move(int(data.get("x", 0)), int(data.get("y", 0)))
                else:
                    self._pos = (-1, -1)
                button = getattr(pynput_mouse.Button, str(data.get("button", "left")), pynput_mouse.Button.left)
                for _ in range(int(data.get("clicks", 1))):
                    self._mouse.press(button)
                    self._mouse.release(button)
            else:
                return False
        except Exception:
            # A single unplayable event should never abort the whole macro.
            return False
        return True
