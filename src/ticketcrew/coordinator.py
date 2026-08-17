from __future__ import annotations

import uuid
from collections.abc import Callable
from pathlib import Path

from ticketcrew.agents.debugger import Debugger
from ticketcrew.agents.explorer import Explorer
from ticketcrew.agents.implementer import Implementer
from ticketcrew.agents.planner import Planner
from ticketcrew.agents.releaser import Releaser
from ticketcrew.agents.reviewer import Reviewer
from ticketcrew.agents.security import Security
from ticketcrew.agents.tester import Tester
from ticketcrew.events import EventLog
from ticketcrew.llm import LLM
from ticketcrew.models import (
    TERMINAL,
    BudgetExceeded,
    Decision,
    Run,
    RunStatus,
    Ticket,
)
from ticketcrew.sandbox import copy_sandbox, git_commit, git_init_and_commit

DecisionFn = Callable[[Run], Decision]


class Crew:
    def __init__(
        self,
        llm: LLM,
        *,
        explorer: Explorer | None = None,
        planner: Planner | None = None,
        implementer: Implementer | None = None,
        tester: Tester | None = None,
        debugger: Debugger | None = None,
        reviewer: Reviewer | None = None,
        security: Security | None = None,
        releaser: Releaser | None = None,
    ) -> None:
        self.explorer = explorer or Explorer(llm)
        self.planner = planner or Planner(llm)
        self.implementer = implementer or Implementer(llm)
        self.tester = tester or Tester()
        self.debugger = debugger or Debugger(llm)
        self.reviewer = reviewer or Reviewer(llm)
        self.security = security or Security()
        self.releaser = releaser or Releaser()


class Coordinator:
    def __init__(
        self,
        run: Run,
        crew: Crew,
        log: EventLog,
        decide: DecisionFn | None = None,
    ) -> None:
        self.run = run
        self.crew = crew
        self.log = log
        self.decide = decide

    def persist(self) -> None:
        path = Path(self.run.artifacts_dir) / "run.json"
        path.write_text(self.run.model_dump_json(indent=2))

    def pump(self) -> Run:
        """Advance until HITL, terminal, or one waiting_plan park."""
        while self.run.status not in TERMINAL:
            if self.run.status == RunStatus.waiting_plan and self.decide is None:
                break
            self.step()
        self.persist()
        return self.run

    def apply_decision(self, decision: Decision) -> Run:
        if self.run.status != RunStatus.waiting_plan:
            raise RuntimeError(f"No plan is waiting (status={self.run.status})")
        self._record_decision(decision)
        return self.pump()

    def _record_decision(self, decision: Decision) -> None:
        self.run.decision = decision
        self.log.emit("plan.decision", action=decision.action, notes=decision.notes)
        if decision.action == "reject":
            self.run.status = RunStatus.rejected
            self.run.error = decision.notes or "Plan rejected"
        elif decision.action == "edit" and decision.edited_plan:
            self.run.plan = decision.edited_plan
            self.run.status = RunStatus.implementing
        elif decision.action == "edit":
            self.run.status = RunStatus.planning
        else:
            self.run.status = RunStatus.implementing
        self.persist()

    def _hitl(self) -> None:
        if self.decide is None:
            return
        self._record_decision(self.decide(self.run))

    def step(self) -> Run:
        status = self.run.status
        try:
            if status == RunStatus.queued:
                self._enter(RunStatus.exploring)
            elif status == RunStatus.exploring:
                self._explore()
            elif status == RunStatus.planning:
                self._plan()
            elif status == RunStatus.waiting_plan:
                self._hitl()
            elif status == RunStatus.implementing:
                self._implement()
            elif status == RunStatus.testing:
                self._test()
            elif status == RunStatus.debugging:
                self._debug()
            elif status == RunStatus.reviewing:
                self._review()
            elif status == RunStatus.securing:
                self._secure()
            elif status == RunStatus.releasing:
                self._release()
            else:
                raise RuntimeError(f"Cannot step status {status}")
        except BudgetExceeded as exc:
            self.run.status = RunStatus.failed
            self.run.error = str(exc)
            self.log.emit("budget.exceeded", error=str(exc))
        except Exception as exc:  # noqa: BLE001 — coordinator must always persist
            self.run.status = RunStatus.failed
            self.run.error = str(exc)
            self.log.emit("run.failed", error=str(exc), stage=status.value)
        self.persist()
        return self.run

    def _enter(self, status: RunStatus) -> None:
        self.run.status = status
        self.log.emit("status", status=status.value)

    def _explore(self) -> None:
        workspace = Path(self.run.workspace)
        self.run.context = self.crew.explorer.run(self.run.ticket, workspace)
        self.log.emit("explorer.done", files=self.run.context.files)
        self._enter(RunStatus.planning)

    def _plan(self) -> None:
        assert self.run.context is not None
        self.run.plan = self.crew.planner.run(
            self.run.ticket, Path(self.run.workspace), self.run.context
        )
        (Path(self.run.artifacts_dir) / "plan.md").write_text(_plan_markdown(self.run.plan))
        self.log.emit("planner.done", summary=self.run.plan.summary)
        self._enter(RunStatus.waiting_plan)

    def _implement(self) -> None:
        assert self.run.plan is not None
        assert self.run.context is not None
        self.run.budget.charge_loop()
        self.run.implementation = self.crew.implementer.run(
            self.run.ticket,
            Path(self.run.workspace),
            self.run.plan,
            self.run.context,
            self.run.debug,
        )
        git_commit(Path(self.run.workspace), "ticketcrew: implement")
        self.log.emit(
            "implementer.done",
            files=[f.path for f in self.run.implementation.files],
            loop=self.run.budget.implement_loops,
        )
        self._enter(RunStatus.testing)

    def _test(self) -> None:
        self.run.test = self.crew.tester.run(self.run.ticket, Path(self.run.workspace))
        (Path(self.run.artifacts_dir) / "test.log").write_text(self.run.test.output)
        self.log.emit("tester.done", passed=self.run.test.passed, exit=self.run.test.exit_code)
        if self.run.test.passed:
            self._enter(RunStatus.reviewing)
        else:
            self._enter(RunStatus.debugging)

    def _debug(self) -> None:
        assert self.run.plan is not None
        assert self.run.test is not None
        if self.run.budget.implement_loops >= self.run.budget.max_implement_loops:
            self.run.status = RunStatus.failed
            self.run.error = "Tests still failing after max implement loops"
            return
        self.run.debug = self.crew.debugger.run(
            self.run.ticket, Path(self.run.workspace), self.run.plan, self.run.test
        )
        self.log.emit("debugger.done", diagnosis=self.run.debug.diagnosis)
        self._enter(RunStatus.implementing)

    def _review(self) -> None:
        assert self.run.plan is not None
        assert self.run.test is not None
        self.run.review = self.crew.reviewer.run(
            self.run.ticket, Path(self.run.workspace), self.run.plan, self.run.test
        )
        self.log.emit("reviewer.done", approved=self.run.review.approved)
        if self.run.review.approved:
            self._enter(RunStatus.securing)
        elif self.run.budget.implement_loops >= self.run.budget.max_implement_loops:
            self.run.status = RunStatus.failed
            self.run.error = "Review rejected and loop budget exhausted"
        else:
            self._enter(RunStatus.implementing)

    def _secure(self) -> None:
        self.run.security = self.crew.security.run(Path(self.run.workspace))
        self.log.emit(
            "security.done",
            passed=self.run.security.passed,
            findings=self.run.security.findings,
        )
        if not self.run.security.passed:
            self.run.status = RunStatus.failed
            self.run.error = "Security findings: " + "; ".join(self.run.security.findings)
            return
        self._enter(RunStatus.releasing)

    def _release(self) -> None:
        self.run.release = self.crew.releaser.run(self.run.ticket, Path(self.run.workspace))
        self.log.emit(
            "releaser.done",
            branch=self.run.release.branch,
            commit=self.run.release.commit,
        )
        self._enter(RunStatus.succeeded)


def start_run(ticket: Ticket, repo: Path, artifacts_root: Path) -> tuple[Run, EventLog]:
    run_id = uuid.uuid4().hex[:10]
    artifacts = artifacts_root / run_id
    workspace = artifacts / "workspace"
    artifacts.mkdir(parents=True, exist_ok=True)
    copy_sandbox(repo, workspace)
    git_init_and_commit(workspace)
    run = Run(
        id=run_id,
        ticket=ticket,
        repo_src=str(repo.resolve()),
        workspace=str(workspace),
        artifacts_dir=str(artifacts),
    )
    log = EventLog(artifacts / "events.jsonl")
    log.emit("run.created", ticket=ticket.id, repo=str(repo))
    (artifacts / "ticket.json").write_text(ticket.model_dump_json(indent=2))
    Coordinator(run, Crew(_unused_llm()), log).persist()
    return run, log


def _unused_llm() -> LLM:
    from ticketcrew.llm import ScriptedLLM

    return ScriptedLLM()


def load_run(artifacts_dir: Path) -> tuple[Run, EventLog]:
    run = Run.model_validate_json((artifacts_dir / "run.json").read_text())
    log = EventLog(artifacts_dir / "events.jsonl")
    return run, log


def _plan_markdown(plan) -> str:
    lines = [f"# {plan.summary}", "", "## Files"]
    lines += [f"- `{f}`" for f in plan.files]
    lines += ["", "## Steps"]
    lines += [f"- {s}" for s in plan.steps]
    lines += ["", "## Tests"]
    lines += [f"- {s}" for s in plan.test_plan]
    if plan.risks:
        lines += ["", "## Risks"]
        lines += [f"- {r}" for r in plan.risks]
    return "\n".join(lines) + "\n"
