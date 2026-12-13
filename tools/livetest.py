"""Real input test for EON 1.0: actual clicks and key presses. Not part of the app."""
import faulthandler
import os
import sys
import tempfile
import time

os.environ["EON_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication
from pynput import keyboard, mouse

from eon.engine.hotkeys import HotkeyManager
from eon.engine.player import Player
from eon.engine.recorder import Recorder
from eon.settings import Settings
from eon.theme import GLOBAL_QSS, font
from eon.ui.window import MainWindow

faulthandler.dump_traceback_later(150, exit=True, file=sys.stdout)
app = QApplication(sys.argv)
app.setStyleSheet(GLOBAL_QSS)
app.setFont(font(13))
app.setQuitOnLastWindowClosed(False)
FAILURES = []
K = keyboard.Key


def ok(name, condition, detail=""):
    print(f"{'PASS' if condition else 'FAIL'} {name} {detail}".rstrip(), flush=True)
    if not condition:
        FAILURES.append(name)


def wait(ms):
    end = time.time() + ms / 1000
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


keys, ctl = keyboard.Controller(), mouse.Controller()


def press(*combo):
    for key in combo:
        keys.press(key)
    for key in reversed(combo):
        keys.release(key)
    wait(450)


settings = Settings()

manager = HotkeyManager(settings)
fired = []
manager.triggered.connect(fired.append)
manager.start()
wait(700)
for action, combo in settings.hotkeys.items():
    *mods, last = combo.split("+")
    fired.clear()
    press(*[getattr(K, {"meta": "cmd"}.get(m, m)) for m in mods], getattr(K, last) if len(last) > 1 else last)
    ok(f"shortcut {combo}", fired == [action], f"(got {fired})")
manager.stop()

seen = []
watch_mouse = mouse.Listener(on_click=lambda x, y, b, p, *_: seen.append(("click", b.name, p)),
                             on_scroll=lambda x, y, dx, dy, *_: seen.append(("scroll", dy > 0)))
watch_keys = keyboard.Listener(on_press=lambda k, *_: seen.append(("key", str(k))))
watch_mouse.start()
watch_keys.start()
wait(500)


def user_actions():
    ctl.position = (300, 300)
    wait(200)
    for button in (mouse.Button.left, mouse.Button.right, mouse.Button.middle):
        ctl.click(button)
        wait(200)
    ctl.scroll(0, -2)
    wait(200)
    for char in "abc":
        press(char)
    press(K.ctrl, "b")


def summary():
    clicks = [e[1] for e in seen if e[0] == "click" and e[2]]
    typed = [e[1] for e in seen if e[0] == "key"]
    return clicks, sum(1 for e in seen if e[0] == "scroll") > 0, typed


recorder = Recorder(settings)
recorder.start()
wait(600)
seen.clear()
user_actions()
original = summary()
macro = recorder.stop()
ok("recording captures input", macro is not None and len(macro.actions) >= 12,
   f"({len(macro.actions) if macro else 0} actions)")
if macro:
    seen.clear()
    done = []
    player = Player()
    player.finished.connect(lambda: done.append(1))
    player.start(macro)
    began = time.time()
    while not done and time.time() - began < 20:
        wait(50)
    wait(500)
    ok("playback repeats clicks, scroll and keys", summary() == original, f"(did {original}, replayed {summary()})")
watch_mouse.stop()
watch_keys.stop()

window = MainWindow()
window.show()
wait(1200)
window.showMinimized()  # small screens: keep EON from covering the test area
wait(800)
ctl.position = (20, 700)
press(K.f9)
ok("F9 starts recording", window.recorder.state == "recording", f"({window.recorder.state})")
for x in range(100, 400, 10):
    ctl.position = (x, 700)
    wait(60)
press(K.f10)
ok("F10 stops and saves", not window.recorder.is_active and window.current_macro() is not None)
press(K.f11)
ok("F11 plays", window.player.is_active)
press(K.ctrl, K.alt, "s")
ok("Ctrl+Alt+S emergency stop", not window.player.is_active, f"({window.player.state})")
window.player.stop(wait=True)
window.quit_app()
print(f"{len(FAILURES)} failure(s)", flush=True)
sys.exit(1 if FAILURES else 0)
