from __future__ import annotations

from pathlib import Path

import yaml

from ticketcrew.models import Ticket


def load_ticket_file(path: Path) -> Ticket:
    raw = path.read_text()
    if raw.lstrip().startswith("---"):
        _, fm, body = raw.split("---", 2)
        meta = yaml.safe_load(fm) or {}
        description = body.strip()
    else:
        meta = {}
        description = raw.strip()
        if "\n" in description:
            title, rest = description.split("\n", 1)
            meta.setdefault("title", title.lstrip("# ").strip())
            description = rest.strip()
    acceptance = meta.get("acceptance") or []
    if isinstance(acceptance, str):
        acceptance = [acceptance]
    return Ticket(
        id=str(meta.get("id") or path.stem),
        title=str(meta.get("title") or path.stem),
        description=description,
        acceptance=list(acceptance),
        test_command=str(meta.get("test_command") or "pytest -q"),
    )
