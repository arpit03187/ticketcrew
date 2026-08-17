from __future__ import annotations

from pathlib import Path

from ticketcrew.llm import LLM, parse_json_object
from ticketcrew.models import Plan, Review, TestResult, Ticket
from ticketcrew.sandbox import git_diff

SYSTEM = """You are the Reviewer. Check the diff against the ticket and plan.
Return JSON only: {"approved": true, "comments": ["..."]}.
Approve only if tests passed and acceptance looks covered. Reject drive-by refactors."""


class Reviewer:
    def __init__(self, llm: LLM) -> None:
        self.llm = llm

    def run(
        self, ticket: Ticket, workspace: Path, plan: Plan, test: TestResult
    ) -> Review:
        diff = git_diff(workspace)
        user = (
            f"TICKET {ticket.id}: {ticket.title}\n{ticket.description}\n"
            f"ACCEPTANCE: {ticket.acceptance}\nPLAN: {plan.model_dump_json()}\n"
            f"TESTS PASSED: {test.passed}\nDIFF:\n{diff[:6000]}"
        )
        data = parse_json_object(self.llm.complete(SYSTEM, user, json_mode=True))
        approved = bool(data.get("approved")) and test.passed
        return Review(approved=approved, comments=list(data.get("comments") or []))
