from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class RunStatus(StrEnum):
    queued = "queued"
    exploring = "exploring"
    planning = "planning"
    waiting_plan = "waiting_plan"
    implementing = "implementing"
    testing = "testing"
    debugging = "debugging"
    reviewing = "reviewing"
    securing = "securing"
    releasing = "releasing"
    succeeded = "succeeded"
    failed = "failed"
    rejected = "rejected"


TERMINAL = {RunStatus.succeeded, RunStatus.failed, RunStatus.rejected}


class Ticket(BaseModel):
    id: str
    title: str
    description: str
    acceptance: list[str] = Field(default_factory=list)
    test_command: str = "pytest -q"


class ContextMap(BaseModel):
    files: list[str] = Field(default_factory=list)
    notes: str = ""


class Plan(BaseModel):
    summary: str
    files: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    test_plan: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)


class FileWrite(BaseModel):
    path: str
    content: str


class Implementation(BaseModel):
    notes: str = ""
    files: list[FileWrite] = Field(default_factory=list)


class TestResult(BaseModel):
    passed: bool
    command: str
    output: str
    exit_code: int


class DebugBrief(BaseModel):
    diagnosis: str
    next_steps: list[str] = Field(default_factory=list)


class Review(BaseModel):
    approved: bool
    comments: list[str] = Field(default_factory=list)


class SecurityReport(BaseModel):
    passed: bool
    findings: list[str] = Field(default_factory=list)


class Release(BaseModel):
    branch: str
    commit: str
    pr_url: str | None = None


class Decision(BaseModel):
    action: Literal["approve", "reject", "edit"]
    notes: str = ""
    edited_plan: Plan | None = None


class Budget(BaseModel):
    max_llm_calls: int = 24
    max_implement_loops: int = 3
    llm_calls: int = 0
    implement_loops: int = 0

    def charge_llm(self) -> None:
        self.llm_calls += 1
        if self.llm_calls > self.max_llm_calls:
            raise BudgetExceeded("LLM call budget exhausted")

    def charge_loop(self) -> None:
        self.implement_loops += 1
        if self.implement_loops > self.max_implement_loops:
            raise BudgetExceeded("Implement/test loop budget exhausted")


class BudgetExceeded(RuntimeError):
    pass


class Run(BaseModel):
    id: str
    status: RunStatus = RunStatus.queued
    ticket: Ticket
    repo_src: str
    workspace: str
    artifacts_dir: str
    budget: Budget = Field(default_factory=Budget)
    context: ContextMap | None = None
    plan: Plan | None = None
    decision: Decision | None = None
    implementation: Implementation | None = None
    test: TestResult | None = None
    debug: DebugBrief | None = None
    review: Review | None = None
    security: SecurityReport | None = None
    release: Release | None = None
    error: str | None = None
