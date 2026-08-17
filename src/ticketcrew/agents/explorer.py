from __future__ import annotations

from pathlib import Path

from ticketcrew.llm import LLM, parse_json_object
from ticketcrew.models import ContextMap, Ticket
from ticketcrew.sandbox import list_source_files, read_files

SYSTEM = """You are the Explorer on a software team.
Return JSON only: {"files": ["relative/paths"], "notes": "why these files matter"}.
Pick the smallest set of files needed to fix the ticket. Do not invent paths."""


class Explorer:
    def __init__(self, llm: LLM) -> None:
        self.llm = llm

    def run(self, ticket: Ticket, workspace: Path) -> ContextMap:
        listing = list_source_files(workspace)
        preview = read_files(workspace, listing[:20], max_chars=6000)
        user = (
            f"TICKET {ticket.id}: {ticket.title}\n{ticket.description}\n\n"
            f"FILES:\n" + "\n".join(listing) + f"\n\nPREVIEW:\n{preview}"
        )
        data = parse_json_object(self.llm.complete(SYSTEM, user, json_mode=True))
        files = [f for f in data.get("files") or listing[:8] if isinstance(f, str)]
        if not files:
            files = listing[:8]
        return ContextMap(files=files, notes=str(data.get("notes") or ""))
