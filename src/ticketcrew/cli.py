from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from ticketcrew.adapters.jira import load_jira_ticket
from ticketcrew.adapters.ticket_md import load_ticket_file
from ticketcrew.coordinator import Coordinator, Crew, start_run
from ticketcrew.llm import OpenAICompatLLM
from ticketcrew.models import Decision, Run, RunStatus
from ticketcrew.settings import Settings

app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()


@app.command()
def run(
    repo: Path = typer.Option(..., exists=True, file_okay=False, help="Target project directory"),
    ticket: Path | None = typer.Option(None, exists=True, dir_okay=False),
    jira: str | None = typer.Option(None, help="Jira issue key, e.g. ENG-123"),
    auto_approve: bool = typer.Option(False, help="Skip the human plan gate"),
) -> None:
    """Run the crew against a ticket and a local repository."""
    settings = Settings()
    if ticket:
        t = load_ticket_file(ticket)
    elif jira:
        t = load_jira_ticket(jira, settings)
    else:
        raise typer.BadParameter("Provide --ticket or --jira")

    run_obj, log = start_run(t, repo, Path(settings.artifacts_root))
    llm = OpenAICompatLLM(settings, run_obj.budget)
    crew = Crew(llm)

    def decide(current: Run) -> Decision:
        if auto_approve:
            console.print("[yellow]auto-approving plan[/yellow]")
            return Decision(action="approve", notes="auto-approve")
        assert current.plan is not None
        console.print(Panel(Markdown(_plan_md(current)), title="Plan — human gate"))
        choice = typer.prompt("approve / reject / edit", default="approve")
        notes = typer.prompt("notes", default="")
        action = choice.strip().lower()
        if action not in {"approve", "reject", "edit"}:
            action = "approve"
        return Decision(action=action, notes=notes)  # type: ignore[arg-type]

    coord = Coordinator(run_obj, crew, log, decide=decide)
    result = coord.pump()
    _print_result(result)


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the web console + API."""
    import uvicorn

    uvicorn.run("ticketcrew.api:app", host=host, port=port, reload=False)


def _plan_md(run: Run) -> str:
    plan = run.plan
    assert plan is not None
    return (
        f"**{plan.summary}**\n\n"
        + "\n".join(f"- {s}" for s in plan.steps)
        + "\n\nFiles: "
        + ", ".join(f"`{f}`" for f in plan.files)
    )


def _print_result(run: Run) -> None:
    color = "green" if run.status == RunStatus.succeeded else "red"
    console.print(f"[{color}]status: {run.status.value}[/{color}]  run: {run.id}")
    if run.error:
        console.print(f"[red]{run.error}[/red]")
    if run.release:
        console.print(f"branch: {run.release.branch}  commit: {run.release.commit[:10]}")
    console.print(f"artifacts: {run.artifacts_dir}")


if __name__ == "__main__":
    app()
