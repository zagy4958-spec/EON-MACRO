"""Portable keyboard (de)serialisation.

Keys are stored as platform-neutral tokens so a macro recorded on Windows can
be replayed on macOS or Linux. ``meta`` represents Windows/Linux Super and the
macOS Command key.
"""
from __future__ import annotations

from typing import Any

try:  # pynput needs a desktop session; the UI can still run without it.
    from pynput.keyboard import Key, KeyCode

    AVAILABLE = True
except Exception:  # pragma: no cover - headless environments
    Key = None  # type: ignore[assignment]
    KeyCode = None  # type: ignore[assignment]
    AVAILABLE = False

MODIFIER_MAP = {
    "ctrl": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl",
    "alt": "alt", "alt_l": "alt", "alt_r": "alt", "alt_gr": "alt",
    "shift": "shift", "shift_l": "shift", "shift_r": "shift",
    "cmd": "meta", "cmd_l": "meta", "cmd_r": "meta", "super": "meta", "win": "meta",
}

TOKEN_TO_ATTR = {
    "ctrl": "ctrl",
    "alt": "alt",
    "shift": "shift",
    "meta": "cmd",
    "space": "space",
    "enter": "enter",
    "tab": "tab",
    "escape": "esc",
    "backspace": "backspace",
    "delete": "delete",
    "insert": "insert",
    "home": "home",
    "end": "end",
    "pageup": "page_up",
    "pagedown": "page_down",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "capslock": "caps_lock",
    "numlock": "num_lock",
    "scrolllock": "scroll_lock",
    "printscreen": "print_screen",
    "pause": "pause",
}

PUNCT_TO_CHAR = {
    "minus": "-", "equal": "=", "comma": ",", "period": ".", "slash": "/",
    "semicolon": ";", "quote": "'", "bracketleft": "[", "bracketright": "]",
    "backslash": "\\", "grave": "`",
}

CHAR_TO_PUNCT = {v: k for k, v in PUNCT_TO_CHAR.items()}

SPECIAL_NAMES = {
    "esc": "escape",
    "return": "enter",
    "page_up": "pageup",
    "page_down": "pagedown",
    "caps_lock": "capslock",
    "num_lock": "numlock",
    "scroll_lock": "scrolllock",
    "print_screen": "printscreen",
}


def token_from_pynput(key: Any) -> str:
    """Translate a pynput key into the canonical token vocabulary."""
    if key is None:
        return ""
    name = getattr(key, "name", None)
    if name:
        if name in MODIFIER_MAP:
            return MODIFIER_MAP[name]
        if name in SPECIAL_NAMES:
            return SPECIAL_NAMES[name]
        return name
    char = getattr(key, "char", None)
    if char is not None:
        low = str(char).lower()
        if len(low) == 1 and (low.isalpha() or low.isdigit()):
            return low
        if low == " ":
            return "space"
        return CHAR_TO_PUNCT.get(low, low)
    return ""


def serialize(key: Any) -> dict[str, Any]:
    if Key is not None and isinstance(key, Key):
        return {"t": "token", "v": token_from_pynput(key)}
    if KeyCode is not None and isinstance(key, KeyCode):
        if key.char is not None:
            return {"t": "char", "v": key.char}
        return {"t": "vk", "v": key.vk}
    return {"t": "vk", "v": None}


def token_to_key(token: str) -> Any:
    if not AVAILABLE or Key is None or KeyCode is None:
        return None
    token = token or ""
    if token.startswith("f") and token[1:].isdigit():
        return getattr(Key, token, None)
    if token in TOKEN_TO_ATTR:
        return getattr(Key, TOKEN_TO_ATTR[token], None)
    if token in PUNCT_TO_CHAR:
        return KeyCode.from_char(PUNCT_TO_CHAR[token])
    if len(token) == 1:
        return KeyCode.from_char(token)
    return None


def deserialize(raw: dict[str, Any]) -> Any:
    if not AVAILABLE or Key is None or KeyCode is None:
        return None
    kind = raw.get("t")
    value = raw.get("v")
    try:
        if kind == "token":
            return token_to_key(str(value))
        if kind == "char" and value is not None:
            return KeyCode.from_char(str(value))
        if kind == "vk" and value is not None:
            return KeyCode.from_vk(int(value))
    except Exception:
        return None
    return None


def is_supported(raw: dict[str, Any]) -> bool:
    """True when this serialized key can be replayed on this platform."""
    kind = raw.get("t")
    if kind == "vk":
        return False
    if kind == "token":
        return token_to_key(str(raw.get("v"))) is not None
    if kind == "char":
        return raw.get("v") is not None
    return False
