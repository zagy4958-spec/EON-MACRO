"""Local macro persistence."""
from __future__ import annotations

import json
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from .models import Macro


def data_dir() -> Path:
    override = os.environ.get("EON_DATA_DIR")
    if override:
        base = Path(override).expanduser()
    elif os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "EON"
    else:
        base = Path.home() / ".eon"
    base.mkdir(parents=True, exist_ok=True)
    return base


class MacroStore:
    """One JSON file per macro, plus simple CRUD helpers."""

    def __init__(self, base: Path | None = None) -> None:
        self.base = base or data_dir()
        self.macros_dir = self.base / "macros"
        self.macros_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ paths
    def _path(self, macro_id: str) -> Path:
        return self.macros_dir / f"{macro_id}.json"

    # ------------------------------------------------------------------- read
    def load_all(self) -> list[Macro]:
        macros: list[Macro] = []
        for path in self.macros_dir.glob("*.json"):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                macros.append(Macro.from_dict(raw))
            except (OSError, ValueError, TypeError, KeyError):
                continue
        macros.sort(key=lambda m: m.created, reverse=True)
        return macros

    def get(self, macro_id: str) -> Macro | None:
        path = self._path(macro_id)
        if not path.exists():
            return None
        try:
            return Macro.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            return None

    # ------------------------------------------------------------------ write
    def save(self, macro: Macro) -> None:
        payload = json.dumps(macro.to_dict(), indent=None, separators=(",", ":"))
        path = self._path(macro.id)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(payload, encoding="utf-8")
        tmp.replace(path)

    def delete(self, macro_id: str) -> None:
        try:
            self._path(macro_id).unlink()
        except FileNotFoundError:
            pass

    def rename(self, macro_id: str, name: str) -> Macro | None:
        macro = self.get(macro_id)
        if macro is None:
            return None
        macro.name = name.strip() or macro.name
        self.save(macro)
        return macro

    def duplicate(self, macro_id: str) -> Macro | None:
        macro = self.get(macro_id)
        if macro is None:
            return None
        copy = Macro(
            id=uuid.uuid4().hex,
            name=f"{macro.name} copy",
            created=datetime.now().isoformat(timespec="seconds"),
            duration=macro.duration,
            actions=list(macro.actions),
        )
        self.save(copy)
        return copy

    def export(self, macro: Macro, destination: str) -> bool:
        try:
            shutil.copyfile(self._path(macro.id), destination)
            return True
        except OSError:
            return False
