"""Portable macro import/export with cross-platform key translation."""
from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import Action, Macro, action_end

FORMAT = "eon.macro"
VERSION = 1
IS_MAC = sys.platform == "darwin"
PLATFORM_NAME = {"win32": "Windows", "darwin": "macOS"}.get(sys.platform, "Linux")

# Platform specific keys that have no equivalent elsewhere.
_T = {"t": "token"}


def _swap_modifier(value: str, want_meta: bool) -> str:
    if want_meta and value == "ctrl":
        return "meta"
    if not want_meta and value == "meta":
        return "ctrl"
    return value


def translate_key(raw: dict[str, Any], source_platform: str) -> tuple[dict[str, Any], bool]:
    """Translate Command/Control between macOS and other platforms."""
    if not isinstance(raw, dict) or raw.get("t") != "token":
        return raw, False
    value = str(raw.get("v") or "")
    source_mac = source_platform == "darwin"
    if source_mac == IS_MAC:
        return raw, False
    translated = _swap_modifier(value, want_meta=IS_MAC)
    if translated != value:
        return {"t": "token", "v": translated}, True
    return raw, False


def _summarise(actions: list[Action]) -> dict[str, int]:
    summary = {"move": 0, "click": 0, "scroll": 0, "key": 0, "repeat": 0, "other": 0}
    for action in actions:
        summary[action.kind if action.kind in summary else "other"] += 1
    return summary


def sanitize_repeat(data: dict[str, Any]) -> dict[str, Any] | None:
    try:
        interval = max(0.001, min(3600.0, float(data["interval"])))
        count = max(0, min(10_000_000, int(data["count"])))
        return {
            "button": data.get("button") if data.get("button") in ("left", "right", "middle") else "left",
            "style": "double" if data.get("style") == "double" else "single",
            "x": int(data.get("x", 0)), "y": int(data.get("y", 0)),
            "follow": bool(data.get("follow")),
            "interval": interval, "configured": interval, "count": count,
            "duration": max(0.0, min(86400.0, float(data.get("duration", 0.0)))),
        }
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def build_payload(macro: Macro, playback: dict[str, Any]) -> dict[str, Any]:
    return {
        "format": FORMAT,
        "version": VERSION,
        "app": "EON",
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "platform": sys.platform,
        "playback": playback,
        "macro": macro.to_dict(),
    }


def write_payload(path: str, payload: dict[str, Any]) -> tuple[bool, str]:
    try:
        Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return True, ""
    except OSError as exc:
        return False, str(exc)


def read_payload(path: str) -> tuple[dict[str, Any] | None, str]:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, f"Could not read file: {exc}"
    if not isinstance(raw, dict):
        return None, "That file does not contain an EON macro."
    return raw, ""


def parse_payload(payload: dict[str, Any], rename: str | None = None) -> tuple[Macro | None, list[str], dict[str, Any]]:
    """Validate an exported macro, translating keys for this platform."""
    warnings: list[str] = []
    playback: dict[str, Any] = {}
    if str(payload.get("format", "")) != FORMAT:
        return None, ["This file is not an EON macro export."], playback
    raw_macro = payload.get("macro")
    if not isinstance(raw_macro, dict):
        return None, ["The macro data is missing or damaged."], playback
    try:
        version = int(payload.get("version") or 1)
    except (TypeError, ValueError):
        version = 1
    if version > VERSION:
        warnings.append("This macro was exported by a newer version of EON.")
    try:
        macro = Macro.from_dict(raw_macro)
    except (TypeError, ValueError, KeyError, AttributeError):
        return None, ["The macro data is damaged and cannot be imported."], playback
    macro.id = uuid.uuid4().hex
    macro.created = datetime.now().isoformat(timespec="seconds")
    if rename:
        macro.name = rename
    source = str(payload.get("platform") or "")
    source_name = {"win32": "Windows", "darwin": "macOS"}.get(source, "Linux")
    translated = 0
    unsupported = 0
    unknown = 0
    cleared: list[Action] = []
    for action in macro.actions:
        if action.kind not in ("move", "click", "scroll", "key", "repeat"):
            unknown += 1
        if action.kind == "repeat":
            clean = sanitize_repeat(action.data)
            if clean is None:
                return None, ["The macro data is damaged and cannot be imported."], playback
            action.data = clean
        if action.kind == "key":
            key_data = action.data.get("key")
            if isinstance(key_data, dict):
                action.data["key"], changed = translate_key(key_data, source)
                if changed:
                    translated += 1
                if action.data["key"].get("t") == "vk":
                    unsupported += 1
        cleared.append(action)
    macro.actions = sorted(cleared, key=lambda a: a.t)
    if macro.actions:
        macro.duration = max(macro.duration, max(action_end(a) for a in macro.actions))
    if source and source != sys.platform:
        warnings.append(f"Imported from {source_name} · keyboard shortcuts were translated where possible.")
    if translated:
        warnings.append(f"{translated} modifier keys mapped for this platform.")
    if unsupported:
        warnings.append(f"{unsupported} key events use platform-specific codes and may not replay.")
    if unknown:
        warnings.append(f"{unknown} actions use features this version does not support.")
    pb = payload.get("playback")
    if isinstance(pb, dict):
        for key in ("playback_speed", "loop_count", "loop_infinite", "start_delay"):
            if key in pb and isinstance(pb[key], (int, float, bool)):
                playback[key] = pb[key]
    return macro, warnings, playback


def summary_text(macro: Macro) -> str:
    stats = _summarise(macro.actions)
    parts = [f"{stats['key']} keys", f"{stats['click']} clicks", f"{stats['move']} moves"]
    if stats["scroll"]:
        parts.append(f"{stats['scroll']} scrolls")
    return " · ".join(parts)
