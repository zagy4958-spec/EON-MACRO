"""Dev helper: seed sample macros and render UI screenshots offscreen."""
from __future__ import annotations

import os
import random
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(tempfile.mkdtemp(prefix="eon-preview-"))
os.environ["EON_DATA_DIR"] = str(BASE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from eon.models import Action, Macro  # noqa: E402
from eon.storage import MacroStore  # noqa: E402
from eon.theme import GLOBAL_QSS, font  # noqa: E402
from eon.ui.branding import app_icon  # noqa: E402
from eon.ui.window import MainWindow  # noqa: E402

SAMPLES = [
    ("Daily invoice export", 42.8, 214, 0),
    ("Figma handoff checklist", 118.4, 512, 1),
    ("CRM lead cleanup", 27.2, 138, 2),
    ("Morning workspace setup", 64.9, 301, 5),
    ("Weekly report assembly", 205.6, 886, 9),
    ("Slack standup notes", 18.3, 96, 12),
]


def build_actions(duration: float, count: int, seed: int) -> list[Action]:
    rnd = random.Random(seed)
    actions: list[Action] = []
    t = 0.0
    step = duration / max(1, count)
    for i in range(count):
        t += step * rnd.uniform(0.4, 1.6)
        if t > duration:
            break
        roll = rnd.random()
        if roll < 0.55:
            actions.append(Action(t, "move", {"x": rnd.randint(200, 1600), "y": rnd.randint(120, 900)}))
        elif roll < 0.8:
            actions.append(Action(t, "click", {"x": rnd.randint(200, 1600), "y": rnd.randint(120, 900),
                                               "button": "left", "pressed": True}))
            actions.append(Action(t + 0.05, "click", {"x": 400, "y": 400, "button": "left", "pressed": False}))
        elif roll < 0.92:
            actions.append(Action(t, "key", {"key": {"t": "char", "v": "a"}, "pressed": True}))
            actions.append(Action(t + 0.06, "key", {"key": {"t": "char", "v": "a"}, "pressed": False}))
        else:
            actions.append(Action(t, "scroll", {"x": 800, "y": 500, "dx": 0, "dy": -2}))
    return actions


def main() -> None:
    store = MacroStore()
    now = datetime.now()
    for i, (name, duration, count, hours) in enumerate(SAMPLES):
        actions = build_actions(duration, count, i + 3)
        macro = Macro(
            id=f"demo{i}",
            name=name,
            created=(now - timedelta(hours=hours, minutes=7 * i)).isoformat(timespec="seconds"),
            duration=duration,
            actions=actions,
        )
        store.save(macro)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(font(13))
    app.setStyleSheet(GLOBAL_QSS)
    app.setWindowIcon(app_icon())
    window = MainWindow()
    window.resize(1240, 820)
    window.show()
    for _ in range(6):
        app.processEvents()

    out = Path(__file__).resolve().parents[1] / "preview"
    for key, name in (("dashboard", "dashboard"), ("library", "library"), ("settings", "settings")):
        window.navigate(key, force=True)
        QTest.qWait(420)
        window.grab().save(str(out / f"{name}.png"))

    # recording state on dashboard
    window.navigate("dashboard", force=True)
    window.recorder.state = "recording"
    window.recorder._t0 = __import__("time").perf_counter() - 12.4
    window.recorder._actions = build_actions(12.4, 90, 11)
    window.dashboard.tick()
    QTest.qWait(300)
    window.grab().save(str(out / "dashboard-recording.png"))

    # minimum supported window size
    window.recorder.state = "idle"
    window.resize(1080, 700)
    window.navigate("dashboard", force=True)
    QTest.qWait(420)
    window.grab().save(str(out / "dashboard-small.png"))
    window.navigate("library", force=True)
    QTest.qWait(420)
    window.grab().save(str(out / "library-small.png"))
    window.navigate("settings", force=True)
    QTest.qWait(420)
    window.grab().save(str(out / "settings-small.png"))
    print("preview written to", out, "data", BASE)


if __name__ == "__main__":
    main()
