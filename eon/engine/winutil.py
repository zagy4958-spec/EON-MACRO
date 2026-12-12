"""Small Windows helpers used by the recording engine."""
from __future__ import annotations

import ctypes
import os

IS_WINDOWS = os.name == "nt"

if IS_WINDOWS:
    try:
        _user32 = ctypes.windll.user32
        _winmm = ctypes.windll.winmm
    except Exception:  # pragma: no cover - non standard environments
        _user32 = None
        _winmm = None
else:
    _user32 = None
    _winmm = None


def foreground_hwnd() -> int:
    if _user32 is None:
        return 0
    try:
        return int(_user32.GetForegroundWindow())
    except Exception:
        return 0


def is_foreground(hwnd: int) -> bool:
    if not hwnd or _user32 is None:
        return False
    fg = foreground_hwnd()
    if not fg:
        return False
    if fg == hwnd:
        return True
    try:
        # Qt may hand us a child handle; walk up to the root window.
        root = int(_user32.GetAncestor(fg, 2))  # GA_ROOT
        return root == hwnd
    except Exception:
        return False


def set_precise_timer(enabled: bool = True) -> None:
    """Ask Windows for 1 ms timer resolution so playback timing stays tight."""
    if _winmm is None:
        return
    try:
        _winmm.timeBeginPeriod(1) if enabled else _winmm.timeEndPeriod(1)
    except Exception:
        pass


def own_process_at(x: int, y: int) -> bool:
    """True when the window under the point belongs to EON (Windows only)."""
    if _user32 is None:
        return False
    try:
        from ctypes import wintypes

        hwnd = _user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value == os.getpid()
    except Exception:
        return False


def own_process_foreground() -> bool:
    if _user32 is None:
        return False
    try:
        from ctypes import wintypes

        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(_user32.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value == os.getpid()
    except Exception:
        return False
