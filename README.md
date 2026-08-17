# TicketCrew

A **readable** multi-agent coding orchestrator. You give it a ticket (markdown or Jira). A crew explores the repo, writes a plan, **waits for you**, then implements, tests, debugs, reviews, scans for secrets, and cuts a branch.

This is a GitHub/portfolio project, not a Devin or OpenHands replacement. Those already exist. TicketCrew is small enough to read in an hour and strict about artifacts: every role writes a typed object or it does not belong on the team.

## The crew

| Role | LLM? | Artifact |
|---|---|---|
| Coordinator | no | run state machine + budgets |
| Explorer | yes | `context.md` / file list |
| Planner | yes | `plan.md` |
| **You** | — | approve / edit / reject |
| Implementer | yes | file writes in a copied sandbox |
| Tester | no | `test.log` |
| Debugger | yes | `debug.md` (only on failure) |
| Reviewer | yes | `review.md` |
| Security | no | secret scan |
| Releaser | no | git branch + commit |

OpenHands already does Jira → PR. TicketCrew’s point is the **inspectable graph**, the **mandatory plan gate**, and tests that do not need an API key.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# kernel tests (no LLM)
pytest -q

# live run (needs TICKETCREW_LLM_API_KEY or a local OpenAI-compatible server)
cp .env.example .env
ticketcrew run \
  --ticket examples/tickets/discount.md \
  --repo examples/buggy-api
```

`--auto-approve` skips the human gate (useful after you trust the planner).

```bash
ticketcrew serve   # http://127.0.0.1:8000
```

Jira (optional): set `TICKETCREW_JIRA_*` and pass `--jira ENG-123`.

## Architecture

```
ticket → Coordinator
  → Explorer → Planner → [human] → Implementer → Tester
       ↑                              |
       +------ Debugger <-------------+ (fail, bounded)
  → Reviewer → Security → Releaser → branch
```

The target repo is **copied** into `.ticketcrew/<run>/workspace` and given its own git history. Agents cannot write your original tree.

## API

- `POST /runs` `{ "repo": "...", "ticket_path": "..." }`
- `GET /runs/{id}`
- `POST /runs/{id}/plan/decide` `{ "action": "approve|reject|edit", "notes": "" }`

## What this is not

A hosted SaaS, a HumanLayer clone, or a 12-role “AI company” demo. No designer/CEO agents.

## License

MIT
