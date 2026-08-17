from __future__ import annotations

from pathlib import Path

from ticketcrew.llm import LLM, coerce_file_writes, parse_json_object
from ticketcrew.models import ContextMap, DebugBrief, FileWrite, Implementation, Plan, Ticket
from ticketcrew.sandbox import read_files, write_files

SYSTEM = """You are the Implementer. Apply the approved plan by rewriting whole files.
Return JSON only:
{"notes": "...", "files": [{"path": "rel/path.py", "content": "full file"}]}.
Only change files listed in the plan unless a tiny extra test file is required.
Never write secrets. Never use absolute paths."""


class Implementer:
    def __init__(self, llm: LLM) -> None:
        self.llm = llm

    def run(
        self,
        ticket: Ticket,
        workspace: Path,
        plan: Plan,
        context: ContextMap,
        debug: DebugBrief | None = None,
    ) -> Implementation:
        paths = list(dict.fromkeys([*plan.files, *context.files]))
        preview = read_files(workspace, paths)
        debug_block = ""
        if debug:
            debug_block = f"\nDEBUGGER:\n{debug.diagnosis}\n" + "\n".join(debug.next_steps)
        user = (
            f"TICKET {ticket.id}: {ticket.title}\n{ticket.description}\n"
            f"PLAN:\n{plan.model_dump_json(indent=2)}\n"
            f"{debug_block}\n\nCURRENT FILES:\n{preview}"
        )
        raw = self.llm.complete(SYSTEM, user, json_mode=True)
        writes = _writes_from_llm(raw, plan.files)
        if not writes:
            raw = self.llm.complete(
                SYSTEM + "\nReply with a single JSON object. No markdown.",
                user,
                json_mode=True,
            )
            writes = _writes_from_llm(raw, plan.files)
        if not writes:
            raise RuntimeError("Implementer returned no files")
        write_files(workspace, writes)
        return Implementation(
            notes="applied file writes",
            files=[FileWrite(path=p, content=c) for p, c in writes],
        )


def _writes_from_llm(raw: str, fallback_paths: list[str]) -> list[tuple[str, str]]:
    try:
        data = parse_json_object(raw)
    except ValueError:
        return coerce_file_writes(raw, fallback_paths)
    writes: list[tuple[str, str]] = []
    for item in data.get("files") or []:
        if not isinstance(item, dict):
            continue
        path = str(item.get("path") or "").lstrip("/")
        content = item.get("content")
        if path and isinstance(content, str):
            writes.append((path, content))
    return writes or coerce_file_writes(raw, fallback_paths)
