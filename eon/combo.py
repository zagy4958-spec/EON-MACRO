"""Canonical hotkey combo helpers shared by the engine and the UI."""
from __future__ import annotations

import sys

MOD_ORDER = ("ctrl", "alt", "shift", "meta")
IS_MAC = sys.platform == "darwin"

DISPLAY = {
    "ctrl": "Ctrl",
    "alt": "Alt",
    "shift": "Shift",
    "meta": "Cmd" if IS_MAC else "Win",
    "space": "Space",
    "enter": "Enter",
    "tab": "Tab",
    "escape": "Esc",
    "backspace": "Backspace",
    "delete": "Del",
    "insert": "Ins",
    "home": "Home",
    "end": "End",
    "pageup": "PgUp",
    "pagedown": "PgDn",
    "up": "↑",
    "down": "↓",
    "left": "←",
    "right": "→",
    "minus": "-",
    "equal": "=",
    "comma": ",",
    "period": ".",
    "slash": "/",
    "semicolon": ";",
    "quote": "'",
    "bracketleft": "[",
    "bracketright": "]",
    "backslash": "\\",
    "grave": "`",
}


def normalize(combo: str) -> str:
    """Return modifiers in a stable order followed by one key token."""
    parts = [p.strip().lower() for p in combo.replace(" ", "").split("+") if p.strip()]
    if not parts:
        return ""
    mods = [m for m in MOD_ORDER if m in parts]
    keys = [p for p in parts if p not in MOD_ORDER]
    if not keys:
        return ""
    key = keys[-1]
    if len(key) == 1:
        key = key.lower()
    return "+".join(mods + [key])


def tokens(combo: str) -> list[str]:
    return [p for p in normalize(combo).split("+") if p]


def parse(combo: str) -> tuple[set[str], str]:
    parts = tokens(combo)
    if not parts:
        return set(), ""
    return set(parts[:-1]), parts[-1]


def display_token(token: str) -> str:
    if token in DISPLAY:
        return DISPLAY[token]
    if token.startswith("f") and token[1:].isdigit():
        return token.upper()
    if len(token) == 1:
        return token.upper()
    return token.capitalize()


def format_combo(combo: str, sep: str = " + ") -> str:
    parts = tokens(combo)
    if not parts:
        return "Not set"
    return sep.join(display_token(p) for p in parts)


def typing_risk(combo: str) -> bool:
    """True when a global shortcut would fire during ordinary typing."""
    mods, key = parse(combo)
    if mods:
        return False
    if key.startswith("f") and key[1:].isdigit():
        return not (1 <= int(key[1:]) <= 24)
    return key not in ("printscreen", "pause", "scrolllock")
