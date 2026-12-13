"""Real input test: actual clicks, key presses, global hooks and windows. No fakes.

Needs an interactive desktop (Windows, or Linux with an X server). It moves the
mouse and clicks, so do not touch the computer while it runs.
"""
from __future__ import annotations

import faulthandler
import os
import sys
import tempfile
import time

os.environ["EON_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402
from pynput import keyboard, mouse  # noqa: E402

from eon.engine.clicker import AutoClicker, ClickConfig  # noqa: E402
from eon.engine.hotkeys import HotkeyManager  # noqa: E402
from eon.engine.player import Player  # noqa: E402
from eon.engine.recorder import Recorder  # noqa: E402
from eon.settings import Settings  # noqa: E402
from eon.theme import GLOBAL_QSS, font  # noqa: E402
from eon.ui.window import MainWindow  # noqa: E402

FAILURES: list[str] = []
app = QApplication(sys.argv)
app.setStyle("Fusion")
app.setFont(font(13))
app.setStyleSheet(GLOBAL_QSS)
app.setQuitOnLastWindowClosed(False)


def ok(name: str, condition: bool, detail: str = "") -> None:
    print(f"{'PASS' if condition else 'FAIL'} {name} {detail}".rstrip(), flush=True)
    if not condition:
        FAILURES.append(name)


def wait(ms: int) -> None:
    end = time.time() + ms / 1000
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


def engine_tests(ctl: mouse.Controller) -> None:
    seen: list = []
    observer = mouse.Listener(on_click=lambda x, y, b, p, *_: seen.append((b.name, p)))
    observer.start()
    observer.wait()
    ctl.position = (300, 300)
    wait(400)
    presses = lambda: sum(1 for event in seen if event[1])  # noqa: E731
    settings = Settings()
    clicker = AutoClicker()

    for cps in (1, 10, 50, 100, 0):
        seen.clear()
        clicker.start(ClickConfig(cps=cps, repeat="duration", seconds=2))
        wait(2600)
        right_rate = cps == 0 or abs(clicker.total - cps * 2) <= max(1, cps * 0.4)
        ok(f"auto click at {cps or 'max'} CPS", right_rate and presses() == clicker.total,
           f"(sent {clicker.total}, seen {presses()} in 2 s)")

    seen.clear()
    clicker.start(ClickConfig(cps=50, repeat="count", count=25, style="double", button="right"))
    wait(1500)
    ok("click count limit, double, right button",
       clicker.total == 25 and presses() == 25 and {e[0] for e in seen} == {"right"})

    clicker.start(ClickConfig(cps=1, style="hold"))
    wait(300)
    started = time.perf_counter()
    clicker.stop()
    took = (time.perf_counter() - started) * 1000
    wait(200)
    ok("stop releases a held button at once", took < 200 and seen[-1] == ("left", False), f"({took:.0f} ms)")

    recorder = Recorder(settings)
    clicker.sink = recorder
    for mode, style in (("every", "single"), ("smart", "single"), ("smart", "double"), ("smart", "hold")):
        settings.record_click_mode = mode
        recorder.start()
        wait(500)
        clicker.start(ClickConfig(cps=50, style=style, position="fixed", x=410, y=220))
        wait(1000)
        clicker.stop()
        wait(600)
        macro = recorder.stop()
        seen.clear()
        done: list = []
        player = Player()
        player.finished.connect(lambda: done.append(1))
        began = time.time()
        player.start(macro)
        while not done and time.time() - began < 10:
            wait(50)
        wait(400)
        ok(f"record and replay ({mode}, {style})", bool(done) and presses() == clicker.total,
           f"(recorded {clicker.total}, replayed {presses()})")
    observer.stop()


def keyboard_tests() -> None:
    """Every default shortcut, and a Ctrl combination inside a recording."""
    settings = Settings()
    keys = keyboard.Controller()
    K = keyboard.Key
    manager = HotkeyManager(settings)
    fired: list = []
    manager.triggered.connect(fired.append)
    manager.start()
    wait(600)
    for action, combo in settings.hotkeys.items():
        *mods, last = combo.split("+")
        sequence = [getattr(K, {"meta": "cmd"}.get(m, m)) for m in mods]
        sequence.append(getattr(K, last) if len(last) > 1 else last)
        fired.clear()
        for key in sequence:
            keys.press(key)
        for key in reversed(sequence):
            keys.release(key)
        wait(450)
        ok(f"hotkey {combo}", fired == [action], f"(got {fired})")
    manager.stop()

    recorder = Recorder(settings)
    recorder.start()
    wait(600)
    keys.press(K.ctrl)
    keys.press("b")
    keys.release("b")
    keys.release(K.ctrl)
    wait(400)
    macro = recorder.stop()
    typed = [a.data["key"].get("v") for a in macro.actions if a.kind == "key"] if macro else []
    ok("Ctrl+B is recorded as B", "b" in typed, f"({typed!r})")


def app_tests(ctl: mouse.Controller, shots: str) -> None:
    keys = keyboard.Controller()
    K = keyboard.Key

    def press(*combo) -> None:
        for key in combo:
            keys.press(key)
        for key in reversed(combo):
            keys.release(key)
        wait(300)

    window = MainWindow()
    window.show()
    window.move(0, 0)
    window.activateWindow()
    window.raise_()
    wait(1000)
    screen = window.screen().size()
    ratio = window.devicePixelRatioF()
    outside = (int(screen.width() * ratio) - 40, int(screen.height() * ratio) - 90)
    centre = window.geometry().center()

    ctl.position = (int(centre.x() * ratio), int(centre.y() * ratio))
    wait(300)
    press(K.f6)
    wait(400)
    ok("never clicks on EON itself", window.clicker.total == 0 and window.clicker.waiting)
    ctl.position = outside
    wait(800)
    ok("F6 starts clicking", window.clicker.total > 0)
    press(K.f8)
    ok("faster hotkey", window.clicker.config.cps == 20)
    press(K.ctrl, K.f8)
    ok("slower hotkey", window.clicker.config.cps == 10)
    press(K.f7)
    ok("F7 stops clicking", not window.clicker.is_active)

    window.set_clicker_while_recording(True)
    press(K.f9)
    wait(1000)
    ok("F9 records with the auto clicker", window.recorder.state == "recording" and window.clicker.is_active)
    press(K.ctrl, K.f9)
    before = window.clicker.total
    wait(500)
    ok("pause halts clicking", window.clicker.total == before)
    press(K.ctrl, K.f10)
    wait(500)
    ok("resume continues", window.clicker.total > before)
    press(K.f10)
    ok("F10 stops and saves", not window.recorder.is_active and not window.clicker.is_active)
    macro = window.current_macro()
    saved = sum(a.data["count"] for a in macro.actions if a.kind == "repeat") if macro else -1
    ok("saved macro holds every click", saved == window.clicker.total, f"(saved {saved}, clicked {window.clicker.total})")
    press(K.f11)
    ok("F11 plays", window.player.is_active)
    press(K.f6)
    ok("clicker runs beside playback", window.clicker.is_active)
    press(K.ctrl, K.alt, "s")
    wait(300)
    ok("emergency stop", not window.player.is_active and not window.clicker.is_active,
       f"(player {window.player.state}, clicking {window.clicker.is_active})")
    for _ in range(5):
        for key in (K.f9, K.f10, K.f11, K.f12):
            press(key)
    ok("repeated record and play", not window.recorder.is_active and not window.player.is_active)

    window.grab().save(os.path.join(shots, "dashboard.png"))
    window.navigate("clicker")
    wait(400)
    window.grab().save(os.path.join(shots, "clicker.png"))
    window.clicker_page.save_preset("Fast")
    window.enter_mini()
    wait(500)
    ok("mini mode opens", window.mini.isVisible() and not window.isVisible())
    window.mini.grab().save(os.path.join(shots, "mini.png"))
    window.exit_mini()
    wait(500)
    ok("returns to the full window", window.isVisible())
    window.resize(760, 500)
    wait(300)
    window.close()
    wait(300)
    again = MainWindow()
    again.show()
    wait(400)
    ok("window size remembered", (again.width(), again.height()) == (760, 500),
       f"({again.width()}x{again.height()})")
    ok("preset remembered", "Fast" in again.settings.clicker_presets)
    again.quit_app()


if __name__ == "__main__":
    # A hang prints every thread's position and ends the run instead of stalling.
    faulthandler.dump_traceback_later(150, exit=True, file=sys.stdout)
    shots_dir = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
    os.makedirs(shots_dir, exist_ok=True)
    pointer = mouse.Controller()
    engine_tests(pointer)
    keyboard_tests()
    app_tests(pointer, shots_dir)
    print(f"{len(FAILURES)} failure(s)")
    sys.exit(1 if FAILURES else 0)
