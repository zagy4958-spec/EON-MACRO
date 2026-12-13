"""Persistent application settings."""
from __future__ import annotations

import json
from pathlib import Path

from .storage import data_dir

DEFAULT_HOTKEYS: dict[str, str] = {
    "record_start": "f9",
    "record_pause": "ctrl+f9",
    "record_resume": "ctrl+f10",
    "record_stop": "f10",
    "play_selected": "f11",
    "playback_pause": "ctrl+f11",
    "playback_stop": "f12",
    "next_macro": "ctrl+right",
    "prev_macro": "ctrl+left",
    "loop_infinite": "ctrl+f12",
    "stop_all": "ctrl+alt+s",
}

DEFAULTS: dict[str, object] = {
    "playback_speed": 1.0,
    "loop_count": 1,
    "loop_infinite": False,
    "start_delay": 0.0,
    "record_mouse_move": True,
    "record_keyboard": True,
    "ignore_own_window": True,
    "minimize_on_record": False,
    "minimize_to_tray": False,
    "move_throttle_ms": 12,
    "hotkeys": dict(DEFAULT_HOTKEYS),
    "default_speed": 1.0,
    "confirm_delete": True,
}


class Settings:
    """Attribute based settings store backed by settings.json."""

    def __init__(self, base: Path | None = None) -> None:
        self._path = (base or data_dir()) / "settings.json"
        for key, value in DEFAULTS.items():
            setattr(self, key, value)
        self.load()

    def load(self) -> None:
        if not self._path.exists():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        for key, default in DEFAULTS.items():
            if key not in raw:
                continue
            value = raw[key]
            if isinstance(default, dict) and isinstance(value, dict):
                merged = dict(default)
                merged.update({k: v for k, v in value.items() if isinstance(v, str)})
                setattr(self, key, merged)
            elif isinstance(default, float) and isinstance(value, int):
                setattr(self, key, float(value))
            elif isinstance(value, type(default)):
                setattr(self, key, value)

    def save(self) -> None:
        payload = {key: getattr(self, key) for key in DEFAULTS}
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            tmp.replace(self._path)
        except OSError:
            pass

    def set(self, key: str, value: object) -> None:
        if key in DEFAULTS:
            setattr(self, key, value)
            self.save()
