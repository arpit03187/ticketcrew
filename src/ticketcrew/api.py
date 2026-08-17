from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from ticketcrew.adapters.ticket_md import load_ticket_file
from ticketcrew.coordinator import Coordinator, Crew, load_run, start_run
from ticketcrew.llm import OpenAICompatLLM
from ticketcrew.models import Decision, Plan, Run, Ticket
from ticketcrew.settings import Settings

ROOT = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(ROOT / "templates"))
app = FastAPI(title="TicketCrew", version="0.1.0")
settings = Settings()


class CreateRunBody(BaseModel):
    repo: str
    ticket_path: str | None = None
    ticket: Ticket | None = None


class DecideBody(BaseModel):
    action: str
    notes: str = ""
    edited_plan: Plan | None = None


def _coord(run: Run) -> Coordinator:
    from ticketcrew.events import EventLog

    log = EventLog(Path(run.artifacts_dir) / "events.jsonl")
    llm = OpenAICompatLLM(settings, run.budget)
    return Coordinator(run, Crew(llm), log)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/runs", response_model=Run)
def create_run(body: CreateRunBody) -> Run:
    if body.ticket is not None:
        ticket = body.ticket
    elif body.ticket_path:
        ticket = load_ticket_file(Path(body.ticket_path))
    else:
        raise HTTPException(400, "ticket or ticket_path required")
    repo = Path(body.repo)
    if not repo.exists():
        raise HTTPException(400, f"repo not found: {repo}")
    run, log = start_run(ticket, repo, Path(settings.artifacts_root))
    coord = Coordinator(run, Crew(OpenAICompatLLM(settings, run.budget)), log)
    return coord.pump()


@app.get("/runs/{run_id}", response_model=Run)
def get_run(run_id: str) -> Run:
    return _load(run_id)[0]


@app.post("/runs/{run_id}/plan/decide", response_model=Run)
def decide_plan(run_id: str, body: DecideBody) -> Run:
    run, log = _load(run_id)
    if body.action not in {"approve", "reject", "edit"}:
        raise HTTPException(400, "action must be approve|reject|edit")
    coord = Coordinator(run, Crew(OpenAICompatLLM(settings, run.budget)), log)
    return coord.apply_decision(
        Decision(action=body.action, notes=body.notes, edited_plan=body.edited_plan)  # type: ignore[arg-type]
    )


@app.get("/", response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    root = Path(settings.artifacts_root)
    runs: list[Run] = []
    if root.exists():
        for path in sorted(root.glob("*/run.json"), reverse=True)[:30]:
            runs.append(Run.model_validate_json(path.read_text()))
    return templates.TemplateResponse(request, "index.html", {"runs": runs})


@app.post("/ui/runs/start")
def ui_start(
    ticket_path: str = Form(...),
    repo: str = Form(...),
) -> RedirectResponse:
    ticket_file = Path(ticket_path)
    repo_path = Path(repo)
    if not ticket_file.exists():
        raise HTTPException(400, f"ticket not found: {ticket_file}")
    if not repo_path.exists():
        raise HTTPException(400, f"repo not found: {repo_path}")
    ticket = load_ticket_file(ticket_file)
    run, log = start_run(ticket, repo_path, Path(settings.artifacts_root))
    coord = Coordinator(run, Crew(OpenAICompatLLM(settings, run.budget)), log)
    result = coord.pump()
    return RedirectResponse(f"/ui/runs/{result.id}", status_code=303)


@app.get("/ui/runs/{run_id}", response_class=HTMLResponse)
def ui_run(request: Request, run_id: str) -> HTMLResponse:
    run, log = _load(run_id)
    return templates.TemplateResponse(
        request,
        "run.html",
        {"run": run, "events": list(reversed(log.all()))[:80], "plan_md": _read_plan(run)},
    )


@app.post("/ui/runs/{run_id}/decide")
def ui_decide(
    run_id: str,
    action: str = Form(...),
    notes: str = Form(""),
) -> RedirectResponse:
    run, log = _load(run_id)
    coord = Coordinator(run, Crew(OpenAICompatLLM(settings, run.budget)), log)
    coord.apply_decision(Decision(action=action, notes=notes))  # type: ignore[arg-type]
    return RedirectResponse(f"/ui/runs/{run_id}", status_code=303)


def _load(run_id: str) -> tuple[Run, object]:
    path = Path(settings.artifacts_root) / run_id
    if not (path / "run.json").exists():
        raise HTTPException(404, "run not found")
    return load_run(path)


def _read_plan(run: Run) -> str:
    path = Path(run.artifacts_dir) / "plan.md"
    if path.exists():
        return path.read_text()
    return run.plan.model_dump_json(indent=2) if run.plan else ""
