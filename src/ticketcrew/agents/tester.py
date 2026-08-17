from __future__ import annotations

from pathlib import Path

from ticketcrew.models import TestResult, Ticket
from ticketcrew.sandbox import run_command


class Tester:
    def run(self, ticket: Ticket, workspace: Path) -> TestResult:
        proc = run_command(workspace, ticket.test_command, timeout=90)
        output = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        return TestResult(
            passed=proc.returncode == 0,
            command=ticket.test_command,
            output=output[-8000:],
            exit_code=proc.returncode,
        )
