"""Stop pynput from crashing EON on macOS.

pynput reads the keyboard layout inside its listener thread. Recent macOS only
allows that on the main thread and kills the process otherwise. The layout is
plain bytes, so read it once here (on the main thread) and reuse it.
"""
from __future__ import annotations

import sys
from contextlib import contextmanager


def apply() -> None:
    if sys.platform != "darwin":
        return
    from pynput._util import darwin as util
    from pynput.keyboard import _darwin as keyboard

    with util.keycode_context() as context:
        cached = context

    @contextmanager
    def keycode_context():
        yield cached

    util.keycode_context = keycode_context
    keyboard.keycode_context = keycode_context
