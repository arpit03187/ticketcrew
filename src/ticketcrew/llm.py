from __future__ import annotations

import json
import re
from typing import Any, Protocol

import httpx

from ticketcrew.models import Budget
from ticketcrew.settings import Settings


class LLM(Protocol):
    def complete(self, system: str, user: str, json_mode: bool = False) -> str: ...


class OpenAICompatLLM:
    def __init__(self, settings: Settings, budget: Budget) -> None:
        self.settings = settings
        self.budget = budget

    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        if not self.settings.llm_api_key and "localhost" not in self.settings.llm_base_url:
            raise RuntimeError(
                "No TICKETCREW_LLM_API_KEY set. Use --auto-approve with stub agents in tests, "
                "or point TICKETCREW_LLM_BASE_URL at a local OpenAI-compatible server."
            )
        self.budget.charge_llm()
        url = self.settings.llm_base_url.rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.settings.llm_api_key:
            headers["Authorization"] = f"Bearer {self.settings.llm_api_key}"
        body: dict[str, Any] = {
            "model": self.settings.llm_model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(url, headers=headers, json=body)
            if json_mode and resp.status_code >= 400:
                body.pop("response_format", None)
                resp = client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
        return data["choices"][0]["message"]["content"]


class ScriptedLLM:
    """Deterministic stand-in for tests — no network."""

    def __init__(self, replies: list[str] | None = None) -> None:
        self.replies = list(replies or [])

    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        if self.replies:
            return self.replies.pop(0)
        return json.dumps({"ok": True, "echo": user[:200]})


def parse_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    try:
        value = json.loads(text)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        try:
            value = json.loads(text[start : end + 1])
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            pass
    raise ValueError(f"LLM did not return a JSON object: {text[:400]}")


def coerce_file_writes(text: str, fallback_paths: list[str]) -> list[tuple[str, str]]:
    """Recover file writes when a small model dumps code instead of JSON."""
    writes: list[tuple[str, str]] = []
    header_blocks = re.split(r"^---\s+(.+?)\s+---\s*$", text, flags=re.MULTILINE)
    if len(header_blocks) >= 3:
        for i in range(1, len(header_blocks), 2):
            path = header_blocks[i].strip()
            body = header_blocks[i + 1].strip()
            body = re.sub(r"^```(?:python)?\n", "", body)
            body = re.sub(r"\n```$", "", body)
            if path and body:
                writes.append((path, body + "\n"))
        if writes:
            return writes
    fence = re.search(r"```(?:python)?\n(.*?)```", text, re.DOTALL)
    if fence and fallback_paths:
        return [(fallback_paths[0], fence.group(1).strip() + "\n")]
    return []
