from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class Event(BaseModel):
    ts: str
    kind: str
    payload: dict[str, Any] = Field(default_factory=dict)


class EventLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._events: list[Event] = []
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                if line.strip():
                    self._events.append(Event.model_validate_json(line))

    def emit(self, kind: str, **payload: Any) -> Event:
        event = Event(ts=datetime.now(UTC).isoformat(), kind=kind, payload=payload)
        self._events.append(event)
        with self.path.open("a") as fh:
            fh.write(event.model_dump_json() + "\n")
        return event

    def all(self) -> list[Event]:
        return list(self._events)

    def dump_pretty(self) -> str:
        return json.dumps([e.model_dump() for e in self._events], indent=2)
