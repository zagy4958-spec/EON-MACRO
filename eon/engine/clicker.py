"""Auto clicker engine: one background thread, immediate stop, low CPU."""
from __future__ import annotations

import threading
import time
from dataclasses import asdict, dataclass
from typing import Any, Callable

from PySide6.QtCore import QObject, Signal

try:  # pragma: no cover - requires a desktop session
    from pynput import mouse as pynput_mouse

    AVAILABLE = True
except Exception:  # pragma: no cover
    pynput_mouse = None  # type: ignore[assignment]
    AVAILABLE = False

MAX_CPS = 1000.0
MIN_CPS = 1.0 / 3600.0
SPEED_LADDER = (1.0, 2.0, 5.0, 10.0, 20.0, 30.0, 50.0, 75.0, 100.0, 200.0, 500.0, 0.0)


def _number(value: Any, default: float, low: float, high: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if number != number:  # NaN
        return default
    return max(low, min(high, number))


@dataclass
class ClickConfig:
    button: str = "left"      # left | right | middle
    style: str = "single"     # single | double | hold
    position: str = "cursor"  # cursor | fixed
    x: int = 0
    y: int = 0
    cps: float = 10.0         # 0 = maximum
    repeat: str = "infinite"  # infinite | count | duration
    count: int = 100
    seconds: float = 30.0
    delay: float = 0.0

    @classmethod
    def from_dict(cls, raw: Any) -> "ClickConfig":
        raw = raw if isinstance(raw, dict) else {}
        base = cls()

        def pick(key: str, allowed: tuple[str, ...]) -> str:
            value = raw.get(key)
            return value if value in allowed else getattr(base, key)

        cps = _number(raw.get("cps"), base.cps, 0.0, MAX_CPS)
        return cls(
            button=pick("button", ("left", "right", "middle")),
            style=pick("style", ("single", "double", "hold")),
            position=pick("position", ("cursor", "fixed")),
            x=int(_number(raw.get("x"), 0, -100000, 100000)),
            y=int(_number(raw.get("y"), 0, -100000, 100000)),
            cps=cps if cps == 0 else max(MIN_CPS, cps),
            repeat=pick("repeat", ("infinite", "count", "duration")),
            count=int(_number(raw.get("count"), base.count, 1, 10_000_000)),
            seconds=_number(raw.get("seconds"), base.seconds, 0.1, 86400),
            delay=_number(raw.get("delay"), 0.0, 0.0, 600),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def interval(self) -> float:
        return 1.0 / (self.cps or MAX_CPS)


class AutoClicker(QObject):
    """Generates clicks. ``sink`` receives every generated event for recording."""

    state_changed = Signal(bool)
    error = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.config = ClickConfig()
        self.sink: Any = None  # object with expect_echo / auto_event / close_segment
        self.blocked: Callable[[int, int], bool] | None = None
        self.total = 0
        self.waiting = False  # True while the cursor is over EON
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._paused = threading.Event()
        self._lock = threading.Lock()
        self._tick = threading.Lock()  # held while a click is being sent
        self._started = 0.0
        self._mouse: Any = None

    @property
    def is_active(self) -> bool:
        thread = self._thread
        return thread is not None and thread.is_alive() and not self._stop.is_set()

    @property
    def measured_cps(self) -> float:
        if not self.is_active or not self._started:
            return 0.0
        elapsed = time.perf_counter() - self._started
        return self.total / elapsed if elapsed > 0.2 else 0.0

    def set_cps(self, cps: float) -> None:
        self.config.cps = 0.0 if cps == 0 else max(MIN_CPS, min(MAX_CPS, float(cps)))

    def step_speed(self, direction: int) -> float:
        """Move up or down the speed ladder; returns the new CPS (0 = max)."""
        current = self.config.cps or MAX_CPS
        ladder = [value or MAX_CPS for value in SPEED_LADDER]
        if direction > 0:
            target = next((v for v in ladder if v > current), MAX_CPS)
        else:
            target = next((v for v in reversed(ladder) if v < current), ladder[0])
        self.set_cps(0.0 if target == MAX_CPS else target)
        return self.config.cps

    def start(self, config: ClickConfig) -> bool:
        with self._lock:
            if self.is_active:
                return False  # never run two click loops
            if not AVAILABLE:
                self.error.emit("Input hooks are unavailable, so the auto clicker cannot run.")
                return False
            if self._thread is not None:
                self._thread.join(timeout=1.0)
            if self._mouse is None:
                try:
                    self._mouse = pynput_mouse.Controller()
                except Exception as exc:  # pragma: no cover
                    self.error.emit(f"Auto clicker could not start: {exc}")
                    return False
            self.config = ClickConfig.from_dict(config.to_dict())
            self.total = 0
            self.waiting = False
            self._started = 0.0
            self._stop = threading.Event()
            self._paused = threading.Event()
            self._thread = threading.Thread(
                target=self._run, args=(self._stop, self._paused), name="EON-Clicker", daemon=True
            )
            self._thread.start()
        self.state_changed.emit(True)
        return True

    def stop(self) -> None:
        """Interrupt immediately and wait until any held button is released."""
        thread = self._thread
        self._stop.set()
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=2.0)

    def pause(self) -> None:
        """Returns once any click already being sent has been recorded."""
        self._paused.set()
        with self._tick:
            pass

    def resume(self) -> None:
        self._paused.clear()

    # --------------------------------------------------------------- worker
    @staticmethod
    def _sleep_until(deadline: float, stop: threading.Event) -> bool:
        while not stop.is_set():
            remaining = deadline - time.perf_counter()
            if remaining <= 0:
                return True
            time.sleep(min(remaining, 0.01))
        return False

    def _emit(self, mouse: Any, button: Any, pressed: bool, x: int, y: int, cfg: ClickConfig) -> None:
        sink = self.sink
        if sink is not None:
            sink.expect_echo(cfg.button, pressed, x, y)
        (mouse.press if pressed else mouse.release)(button)
        if sink is not None:
            sink.auto_event(cfg, pressed, x, y)

    def _position(self, mouse: Any, cfg: ClickConfig) -> tuple[int, int]:
        if cfg.position == "fixed":
            return cfg.x, cfg.y
        x, y = mouse.position
        return int(x), int(y)

    def _is_blocked(self, x: int, y: int) -> bool:
        check = self.blocked
        if check is None:
            return False
        try:
            return bool(check(x, y))
        except Exception:
            return False

    def _run(self, stop: threading.Event, paused: threading.Event) -> None:
        cfg = self.config
        held = None
        mouse = self._mouse
        try:
            button = getattr(pynput_mouse.Button, cfg.button)
            if cfg.delay and not self._sleep_until(time.perf_counter() + cfg.delay, stop):
                return
            self._started = time.perf_counter()
            deadline = self._started + cfg.seconds if cfg.repeat == "duration" else None
            next_at = self._started
            while not stop.is_set():
                if deadline is not None and time.perf_counter() >= deadline:
                    break
                if paused.is_set():
                    if held is not None:
                        self._emit(mouse, held, False, *self._position(mouse, cfg), cfg)
                        held = None
                    time.sleep(0.01)
                    next_at = time.perf_counter()
                    continue
                x, y = self._position(mouse, cfg)
                self.waiting = held is None and self._is_blocked(x, y)
                if self.waiting:
                    time.sleep(0.03)
                    next_at = time.perf_counter()
                    continue
                if cfg.position == "fixed" and held is None:
                    mouse.position = (x, y)
                if cfg.style == "hold":
                    if held is None:
                        held = button
                        self._emit(mouse, button, True, x, y, cfg)
                        self.total += 1
                    time.sleep(0.01)
                    continue
                clicks = 2 if cfg.style == "double" else 1
                if cfg.repeat == "count":
                    clicks = min(clicks, cfg.count - self.total)
                with self._tick:
                    if paused.is_set() or stop.is_set():
                        continue
                    for _ in range(clicks):
                        self._emit(mouse, button, True, x, y, cfg)
                        self._emit(mouse, button, False, x, y, cfg)
                        self.total += 1
                if cfg.repeat == "count" and self.total >= cfg.count:
                    break
                interval = cfg.interval  # re-read so speed hotkeys apply live
                next_at += interval
                now = time.perf_counter()
                if next_at < now - max(0.05, interval):
                    next_at = now  # fell behind: never burst to catch up
                end = next_at if deadline is None else min(next_at, deadline)
                # Wake regularly so a speed change applies during long intervals.
                while not stop.is_set() and not paused.is_set() and time.perf_counter() < end:
                    if cfg.interval != interval:
                        next_at = time.perf_counter()
                        break
                    time.sleep(max(0.0, min(end - time.perf_counter(), 0.01)))
        except Exception as exc:  # pragma: no cover - defensive
            self.error.emit(f"Auto clicker stopped: {exc}")
        finally:
            if held is not None and mouse is not None:
                try:
                    self._emit(mouse, held, False, *self._position(mouse, cfg), cfg)
                except Exception:
                    pass
            if self.sink is not None:
                self.sink.close_segment()
            self.waiting = False
            stop.set()
            self.state_changed.emit(False)
