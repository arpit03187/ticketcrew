from pathlib import Path

from ticketcrew.coordinator import Coordinator, Crew, start_run
from ticketcrew.llm import ScriptedLLM
from ticketcrew.models import ContextMap, Decision, Implementation, Plan, RunStatus, Ticket
from ticketcrew.sandbox import write_files

ROOT = Path(__file__).resolve().parents[1]
TOY = ROOT / "examples" / "buggy-api"
TICKET = Ticket(
    id="BUG-1",
    title="fix apply_discount",
    description="Return final price after percent discount.",
    acceptance=["apply_discount(100, 20) == 80"],
    test_command="python -m pytest -q",
)

FIXED = '''"""Pricing helpers."""


def apply_discount(price: float, percent: int) -> float:
    if percent < 0 or percent > 100:
        raise ValueError("percent must be between 0 and 100")
    return price * (1 - percent / 100.0)
'''


class StubExplorer:
    def run(self, ticket, workspace):
        return ContextMap(files=["pricing.py", "test_pricing.py"], notes="discount helper")


class StubPlanner:
    def run(self, ticket, workspace, context):
        return Plan(
            summary="Fix apply_discount to subtract the percent from 1.",
            files=["pricing.py"],
            steps=["Change the formula to price * (1 - percent/100)"],
            test_plan=["python -m pytest -q"],
        )


class StubImplementer:
    def run(self, ticket, workspace, plan, context, debug=None):
        write_files(workspace, [("pricing.py", FIXED)])
        return Implementation(notes="fixed formula", files=[])


class StubReviewer:
    def run(self, ticket, workspace, plan, test):
        from ticketcrew.models import Review

        return Review(approved=True, comments=["looks good"])


def _crew() -> Crew:
    return Crew(
        ScriptedLLM(),
        explorer=StubExplorer(),
        planner=StubPlanner(),
        implementer=StubImplementer(),
        reviewer=StubReviewer(),
    )


def test_parks_for_human_plan_gate(tmp_path):
    run, log = start_run(TICKET, TOY, tmp_path)
    coord = Coordinator(run, _crew(), log, decide=None)
    result = coord.pump()
    assert result.status == RunStatus.waiting_plan
    assert result.plan is not None
    kinds = [e.kind for e in log.all()]
    assert "explorer.done" in kinds
    assert "planner.done" in kinds


def test_reject_plan(tmp_path):
    run, log = start_run(TICKET, TOY, tmp_path)
    coord = Coordinator(run, _crew(), log, decide=None)
    coord.pump()
    result = coord.apply_decision(Decision(action="reject", notes="nope"))
    assert result.status == RunStatus.rejected


def test_approve_plan_fixes_toy_repo(tmp_path):
    run, log = start_run(TICKET, TOY, tmp_path)
    coord = Coordinator(run, _crew(), log, decide=None)
    coord.pump()
    result = coord.apply_decision(Decision(action="approve", notes="ship it"))
    assert result.status == RunStatus.succeeded
    assert result.test and result.test.passed
    assert result.security and result.security.passed
    assert result.release and result.release.branch.startswith("ticketcrew/")
    written = (Path(result.workspace) / "pricing.py").read_text()
    assert "1 - percent" in written


def test_tester_fails_on_unfixed_toy(tmp_path):
    from ticketcrew.agents.tester import Tester

    run, _log = start_run(TICKET, TOY, tmp_path)
    result = Tester().run(TICKET, Path(run.workspace))
    assert result.passed is False
