from __future__ import annotations

from pathlib import Path

from ticketcrew.llm import LLM, parse_json_object
from ticketcrew.models import DebugBrief, Plan, TestResult, Ticket
from ticketcrew.sandbox import git_diff

SYSTEM = """You are the Debugger. Tests failed. Diagnose and tell the Implementer what to change.
Return JSON only: {"diagnosis": "...", "next_steps": ["..."]}."""


class Debugger:
    def __init__(self, llm: LLM) -> None:
        self.llm = llm

    def run(
        self, ticket: Ticket, workspace: Path, plan: Plan, test: TestResult
    ) -> DebugBrief:
        diff = git_diff(workspace)
        user = (
            f"TICKET {ticket.id}: {ticket.title}\nPLAN:\n{plan.model_dump_json()}\n"
            f"TEST EXIT {test.exit_code}\n{test.output[-4000:]}\nDIFF:\n{diff[:4000]}"
        )
        data = parse_json_object(self.llm.complete(SYSTEM, user, json_mode=True))
        return DebugBrief(
            diagnosis=str(data.get("diagnosis") or "Tests failed"),
            next_steps=list(data.get("next_steps") or []),
        )
