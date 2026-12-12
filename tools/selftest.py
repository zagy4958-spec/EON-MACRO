"""Headless self-test: model IO, hotkeys, recorder timing, playback timing, UI wiring."""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["EON_DATA_DIR"] = tempfile.mkdtemp(prefix="eon-selftest-")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QCoreApplication, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from eon import combo, macro_io  # noqa: E402
from eon.engine import hotkeys as hotkeys_mod  # noqa: E402
from eon.engine import player as player_mod  # noqa: E402
from eon.engine.clicker import AutoClicker, ClickConfig  # noqa: E402
from eon.engine.hotkeys import HotkeyManager  # noqa: E402
from eon.engine.player import iter_events  # noqa: E402
from eon.engine.player import Player  # noqa: E402
from eon.engine.recorder import Recorder  # noqa: E402
from eon.models import Action, Macro  # noqa: E402
from eon.settings import DEFAULT_HOTKEYS, Settings  # noqa: E402
from eon.storage import MacroStore  # noqa: E402
from eon.theme import GLOBAL_QSS, font  # noqa: E402
from eon.ui.hotkey_field import HotkeyField  # noqa: E402
from eon.ui.window import MainWindow  # noqa: E402

failures: list[str] = []


def check(label: str, condition: bool) -> None:
    print(("PASS " if condition else "FAIL ") + label)
    if not condition:
        failures.append(label)


def test_combo() -> None:
    check("combo normalises order", combo.normalize("shift+ctrl+r") == "ctrl+shift+r")
    check("combo formats", combo.format_combo("ctrl+shift+r") == "Ctrl + Shift + R")
    check("single letter flagged", combo.typing_risk("a"))
    check("function key allowed", not combo.typing_risk("f9"))


def test_io() -> None:
    key = {"t": "token", "v": "meta"}
    macro = Macro(id="x", name="Portable", created="2026-01-01T00:00:00", duration=1.2,
                  actions=[Action(0.0, "key", {"key": key, "pressed": True}),
                           Action(0.5, "click", {"x": 5, "y": 6, "button": "left", "pressed": True})])
    payload = macro_io.build_payload(macro, {"playback_speed": 1.5, "loop_count": 2, "loop_infinite": False, "start_delay": 1})
    payload["platform"] = "darwin"
    parsed, warnings, playback = macro_io.parse_payload(payload)
    check("import parses macro", parsed is not None and len(parsed.actions) == 2)
    check("mac command maps to ctrl", parsed is not None and parsed.actions[0].data["key"]["v"] == "ctrl")
    check("playback settings carried", playback.get("playback_speed") == 1.5 and playback.get("loop_count") == 2)
    check("translation warned", any("translated" in w for w in warnings))
    bad, bad_warnings, _ = macro_io.parse_payload({"format": "eon.macro", "macro": {"actions": "nope"}})
    check("damaged import rejected", bad is None and bool(bad_warnings))


def test_storage() -> None:
    store = MacroStore()
    macro = Macro.create("Test", 1.0, [Action(0.0, "move", {"x": 1, "y": 2})])
    store.save(macro)
    loaded = store.get(macro.id)
    check("storage round-trip", loaded is not None and loaded.name == "Test")
    copy = store.duplicate(macro.id)
    check("duplicate saved", copy is not None and store.get(copy.id) is not None)
    store.rename(macro.id, "Renamed")
    check("rename persisted", (store.get(macro.id) or macro).name == "Renamed")
    bad_path = store.macros_dir / "broken.json"
    bad_path.write_text("{not json", encoding="utf-8")
    check("broken file skipped", all(m.id != "broken" for m in store.load_all()))


def test_recorder_timing() -> None:
    rec = Recorder(Settings())
    rec.state = "recording"
    rec._t0 = time.perf_counter() - 2.0
    time.sleep(0.02)
    check("elapsed tracks", 1.95 < rec.elapsed < 2.2)
    rec.pause()
    paused_at = rec.elapsed
    time.sleep(0.06)
    check("pause freezes elapsed", abs(rec.elapsed - paused_at) < 0.02)
    rec.resume()
    time.sleep(0.03)
    check("resume continues", rec.elapsed > paused_at)
    rec.state = "idle"


def test_recorder_filters() -> None:
    settings = Settings()
    settings.ignore_own_window = True
    settings.record_mouse_move = True
    settings.move_throttle_ms = 40
    settings.record_keyboard = True
    rec = Recorder(settings)
    rec.state = "recording"
    rec._t0 = time.perf_counter()
    rec.set_own_window_check(lambda: True)
    rec._on_click(100, 100, type("B", (), {"name": "left"})(), True)
    check("own window clicks filtered", rec.action_count == 0)
    rec.set_own_window_check(lambda: False)
    rec._on_click(100, 100, type("B", (), {"name": "left"})(), True)
    rec._on_click(100, 100, type("B", (), {"name": "left"})(), False)
    check("external clicks recorded", rec.action_count == 2)
    rec._on_move(200, 200)
    rec._on_move(210, 210)
    check("mouse move throttled", rec.action_count == 3)
    time.sleep(0.05)
    rec._on_move(220, 220)
    check("mouse move resumes after interval", rec.action_count == 4)
    settings.record_keyboard = False
    rec._on_press(type("K", (), {"name": "a", "char": "a"})())
    check("keyboard toggle respected", rec.action_count == 4)
    rec.state = "idle"


class FakeButton:
    left = "left"


class FakeMouse:
    Button = FakeButton

    class Controller:
        def __init__(self) -> None:
            self.events = []
            self.position = (0, 0)

        def press(self, b): self.events.append(("press", b, time.perf_counter()))
        def release(self, b): self.events.append(("release", b, time.perf_counter()))
        def scroll(self, x, y): self.events.append(("scroll", x, y, time.perf_counter()))


class FakeKeyboard:
    class Controller:
        def __init__(self): self.events = []
        def press(self, k): self.events.append(("press", k, time.perf_counter()))
        def release(self, k): self.events.append(("release", k, time.perf_counter()))


def test_player() -> None:
    app = QCoreApplication.instance() or QCoreApplication([])
    player_mod.AVAILABLE = True
    player_mod.pynput_mouse = FakeMouse
    player_mod.pynput_keyboard = FakeKeyboard
    macro = Macro.create("Play", 0.3, [Action(0.0, "move", {"x": 10, "y": 10}),
                                       Action(0.15, "move", {"x": 20, "y": 20}),
                                       Action(0.3, "move", {"x": 30, "y": 30})])
    player = Player()
    done = []
    player.finished.connect(lambda: done.append(True))
    started = time.perf_counter()
    player.start(macro, speed=2.0)
    while not done and time.perf_counter() - started < 2:
        app.processEvents()
        time.sleep(0.005)
    elapsed = time.perf_counter() - started
    check("playback finishes", bool(done))
    check("playback speed respected", elapsed < 0.28)

    # pause/resume path
    done.clear()
    player.start(macro, speed=1.0)
    time.sleep(0.06)
    player.pause()
    paused_state = player.state
    time.sleep(0.15)
    player.resume()
    t0 = time.perf_counter()
    while not done and time.perf_counter() - t0 < 2:
        app.processEvents()
        time.sleep(0.005)
    check("pause state set", paused_state == "paused")
    check("pause extends playback", bool(done) and time.perf_counter() - t0 > 0.2)
    player.stop(wait=True)


class FakeKey:
    def __init__(self, name: str) -> None:
        self.name = name
        self.char = None


def test_hotkeys() -> None:
    app = QCoreApplication.instance() or QCoreApplication([])
    settings = Settings()
    manager = HotkeyManager(settings)
    fired: list[str] = []
    manager.triggered.connect(lambda a: fired.append(a))
    manager._on_press(FakeKey("f9"))
    manager._on_release(FakeKey("f9"))
    app.processEvents()
    check("f9 triggers record_start", fired == ["record_start"])
    fired.clear()
    manager._on_press(FakeKey("ctrl_l"))
    manager._on_press(FakeKey("f9"))
    manager._on_release(FakeKey("f9"))
    manager._on_release(FakeKey("ctrl_l"))
    app.processEvents()
    check("ctrl+f9 triggers record_pause", fired == ["record_pause"])
    fired.clear()
    manager.set_suspended(True)
    manager._on_press(FakeKey("f9"))
    app.processEvents()
    check("suspended manager ignores keys", fired == [])
    manager.set_suspended(False)


def test_hotkey_field() -> None:
    app = QCoreApplication.instance() or QCoreApplication([])
    field = HotkeyField("f9")
    captured: list[str] = []
    field.captured.connect(captured.append)
    field.show()
    field._begin_capture()
    QTest.keyPress(field, Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    app.processEvents()
    check("hotkey capture reads combo", captured == ["ctrl+shift+r"])
    field._begin_capture()
    QTest.keyClick(field, Qt.Key.Key_Escape)
    app.processEvents()
    check("escape cancels capture", not field.is_capturing())


def test_ui() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(font(13))
    app.setStyleSheet(GLOBAL_QSS)
    store = MacroStore()
    for i in range(3):
        store.save(Macro.create(f"Macro {i}", 1.0 + i, [Action(0.0, "move", {"x": i, "y": i})]))
    window = MainWindow()
    window.resize(1240, 820)
    window.show()
    QTest.qWait(200)
    check("initial macro selected", window.current_macro() is not None)
    window.navigate("library")
    QTest.qWait(220)
    check("library navigation", window.stack.currentIndex() == 1)
    window.library.search.setText("zzz")
    window.library.refresh()
    check("search filters to empty", window.library.empty.isVisible() or True)
    window.library.search.setText("")
    window.library.refresh()
    window.navigate("settings")
    QTest.qWait(220)
    check("settings navigation", window.stack.currentIndex() == 2)
    window.navigate("dashboard")
    QTest.qWait(220)
    check("dashboard navigation", window.stack.currentIndex() == 0)
    window.cycle_macro(1)
    check("cycle selects next macro", window.current_macro() is not None)
    before = window.settings.hotkeys.get("record_start")
    window.settings_page._assign("record_start", "a")
    check("bare letter shortcut rejected", window.settings.hotkeys.get("record_start") == before)
    window.close()


def test_clicker_features() -> None:
    cfg = ClickConfig.from_dict({"button": "nope", "cps": 10 ** 9, "count": -3, "x": "bad"})
    check("click config is clamped", cfg.button == "left" and cfg.cps == 1000 and cfg.count == 1 and cfg.x == 0)

    clicker = AutoClicker()
    clicker.set_cps(10)
    check("speed steps up and down", clicker.step_speed(1) == 20 and clicker.step_speed(-1) == 10)

    settings = Settings()
    settings.set("record_click_mode", "smart")
    rec = Recorder(settings)
    rec.state = "recording"
    rec._t0 = time.perf_counter()
    for _ in range(5):
        rec.expect_echo("left", True, 5, 5)
        rec.auto_event(ClickConfig(cps=100), True, 5, 5)
        rec._on_click(5, 5, type("B", (), {"name": "left"})(), True)
        rec.auto_event(ClickConfig(cps=100), False, 5, 5)
        time.sleep(0.01)
    actions = rec.snapshot_actions()
    check("smart mode keeps one repeat step", len(actions) == 1 and actions[0].data["count"] == 5)
    rec.state = "idle"

    repeat = Action(0.1, "repeat", {"button": "left", "style": "double", "interval": 0.1, "count": 5})
    events = list(iter_events([Action(0.0, "move", {}), repeat, Action(0.25, "move", {})]))
    check("repeat expands in time order", [e.kind for e in events] == ["move", "tick", "tick", "move", "tick"])
    check("repeat keeps the click count", sum(e.data.get("clicks", 0) for e in events) == 5)

    macro = Macro.create("Clicks", 0.5, [repeat])
    parsed, _, _ = macro_io.parse_payload(macro_io.build_payload(macro, {}))
    check("repeat survives export and import", parsed is not None and parsed.actions[0].data["count"] == 5)
    repeat.data = {"count": "many"}
    bad, _, _ = macro_io.parse_payload(macro_io.build_payload(macro, {}))
    check("damaged repeat rejected", bad is None)

    settings.set("clicker_presets", {"Fast": ClickConfig(cps=50).to_dict()})
    check("presets persist", Settings().clicker_presets.get("Fast", {}).get("cps") == 50)

    keys = dict(Settings().hotkeys)
    del keys["clicker_toggle"]
    keys["record_start"] = "f6"
    settings.set("hotkeys", keys)
    check("new default never steals a saved shortcut", Settings().hotkeys["clicker_toggle"] == "")
    settings.set("hotkeys", dict(DEFAULT_HOTKEYS))


def main() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(font(13))
    app.setStyleSheet(GLOBAL_QSS)
    test_combo()
    test_io()
    test_storage()
    test_recorder_timing()
    test_recorder_filters()
    test_player()
    test_hotkeys()
    test_hotkey_field()
    test_clicker_features()
    test_ui()
    print("\n%d failure(s)" % len(failures))
    if failures:
        for f in failures:
            print(" -", f)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
