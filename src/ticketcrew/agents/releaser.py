from __future__ import annotations

import shutil
from pathlib import Path

from ticketcrew.models import Release, Ticket
from ticketcrew.sandbox import git_checkout_branch, git_commit


class Releaser:
    def run(self, ticket: Ticket, workspace: Path) -> Release:
        branch = f"ticketcrew/{ticket.id.lower().replace(' ', '-')}"
        git_checkout_branch(workspace, branch)
        commit = git_commit(workspace, f"fix({ticket.id}): {ticket.title}")
        diff_path = workspace.parent / "diff.patch"
        diff_path.write_text(_full_diff(workspace))
        _ = shutil.which("gh")
        return Release(branch=branch, commit=commit, pr_url=None)


def _full_diff(workspace: Path) -> str:
    import subprocess

    result = subprocess.run(
        ["git", "diff", "HEAD~1"],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout
