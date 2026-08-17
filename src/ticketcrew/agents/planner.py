from __future__ import annotations

from pathlib import Path

from ticketcrew.llm import LLM, parse_json_object
from ticketcrew.models import ContextMap, Plan, Ticket
from ticketcrew.sandbox import read_files

SYSTEM = """You are the Planner. Write a concrete implementation plan.
Return JSON only:
{
  "summary": "...",
  "files": ["paths to change"],
  "steps": ["step"],
  "test_plan": ["how we know it is fixed"],
  "risks": ["risk"]
}
Do not write code. A human must approve this plan before anyone edits files."""


class Planner:
    def __init__(self, llm: LLM) -> None:
        self.llm = llm

    def run(self, ticket: Ticket, workspace: Path, context: ContextMap) -> Plan:
        preview = read_files(workspace, context.files)
        user = (
            f"TICKET {ticket.id}: {ticket.title}\n{ticket.description}\n"
            f"ACCEPTANCE:\n- " + "\n- ".join(ticket.acceptance or ["(none)"]) + "\n"
            f"EXPLORER NOTES:\n{context.notes}\n\nCODE:\n{preview}"
        )
        data = parse_json_object(self.llm.complete(SYSTEM, user, json_mode=True))
        return Plan(
            summary=str(data.get("summary") or ticket.title),
            files=list(data.get("files") or context.files),
            steps=list(data.get("steps") or []),
            test_plan=list(data.get("test_plan") or [ticket.test_command]),
            risks=list(data.get("risks") or []),
        )
