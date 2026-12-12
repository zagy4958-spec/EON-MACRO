"""Macro data model."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class Action:
    """A single recorded event at time offset ``t`` (seconds)."""

    t: float
    kind: str  # move | click | scroll | key | repeat
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"t": round(self.t, 4), "kind": self.kind, "data": self.data}

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Action":
        return cls(float(raw.get("t", 0.0)), str(raw.get("kind", "")), dict(raw.get("data") or {}))


def action_end(action: Action) -> float:
    """Time at which an action finishes (repeat actions span a period)."""
    if action.kind == "repeat":
        return action.t + float(action.data.get("duration") or 0.0)
    return action.t


@dataclass
class Macro:
    id: str
    name: str
    created: str
    duration: float
    actions: list[Action] = field(default_factory=list)
    version: int = 1

    @property
    def action_count(self) -> int:
        return len(self.actions)

    @property
    def created_dt(self) -> datetime | None:
        try:
            return datetime.fromisoformat(self.created)
        except ValueError:
            return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "created": self.created,
            "duration": round(self.duration, 4),
            "version": self.version,
            "actions": [a.to_dict() for a in self.actions],
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Macro":
        return cls(
            id=str(raw.get("id") or uuid.uuid4().hex),
            name=str(raw.get("name") or "Untitled macro"),
            created=str(raw.get("created") or datetime.now().isoformat(timespec="seconds")),
            duration=float(raw.get("duration") or 0.0),
            actions=[Action.from_dict(a) for a in raw.get("actions") or []],
            version=int(raw.get("version") or 1),
        )

    @classmethod
    def create(cls, name: str, duration: float, actions: list[Action]) -> "Macro":
        return cls(
            id=uuid.uuid4().hex,
            name=name,
            created=datetime.now().isoformat(timespec="seconds"),
            duration=duration,
            actions=actions,
        )


def format_duration(seconds: float, decimals: bool = True) -> str:
    """Format seconds as mm:ss.t (or h:mm:ss.t)."""
    seconds = max(0.0, float(seconds or 0.0))
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    if hours:
        return f"{hours}:{minutes:02d}:{secs:04.1f}" if decimals else f"{hours}:{minutes:02d}:{int(secs):02d}"
    if decimals:
        return f"{minutes:02d}:{secs:04.1f}"
    return f"{minutes:02d}:{int(secs):02d}"


def format_relative(created_iso: str) -> str:
    """Human friendly '2 hours ago' style timestamp."""
    try:
        created = datetime.fromisoformat(created_iso)
    except ValueError:
        return "—"
    now = datetime.now(created.tzinfo or timezone.utc).replace(tzinfo=None) if created.tzinfo else datetime.now()
    delta = now - created.replace(tzinfo=None)
    secs = int(delta.total_seconds())
    if secs < 60:
        return "Just now"
    if secs < 3600:
        mins = secs // 60
        return f"{mins} min ago"
    if secs < 86400:
        hours = secs // 3600
        return f"{hours} hour{'s' if hours > 1 else ''} ago"
    if secs < 604800:
        days = secs // 86400
        return f"{days} day{'s' if days > 1 else ''} ago"
    return created.strftime("%b %d, %Y")


def format_key_count(n: int) -> str:
    return f"{n:,} action{'s' if n != 1 else ''}"
