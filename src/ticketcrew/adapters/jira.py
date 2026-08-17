from __future__ import annotations

import httpx

from ticketcrew.models import Ticket
from ticketcrew.settings import Settings


def load_jira_ticket(key: str, settings: Settings | None = None) -> Ticket:
    settings = settings or Settings()
    if not (settings.jira_base_url and settings.jira_email and settings.jira_token):
        raise RuntimeError("Jira is not configured. Set TICKETCREW_JIRA_* env vars.")
    url = settings.jira_base_url.rstrip("/") + f"/rest/api/3/issue/{key}"
    with httpx.Client(timeout=30.0) as client:
        resp = client.get(url, auth=(settings.jira_email, settings.jira_token))
        resp.raise_for_status()
        issue = resp.json()
    fields = issue.get("fields") or {}
    description = _adf_to_text(fields.get("description")) or str(fields.get("description") or "")
    return Ticket(
        id=issue.get("key") or key,
        title=fields.get("summary") or key,
        description=description,
        acceptance=[],
        test_command="pytest -q",
    )


def _adf_to_text(node: object) -> str:
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        if node.get("type") == "text":
            return str(node.get("text") or "")
        parts = [_adf_to_text(c) for c in node.get("content") or []]
        return "\n".join(p for p in parts if p)
    if isinstance(node, list):
        return "\n".join(_adf_to_text(c) for c in node)
    return ""
