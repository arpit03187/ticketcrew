from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

IGNORE = {".git", ".venv", "__pycache__", ".pytest_cache", ".ticketcrew", "node_modules"}


def copy_sandbox(src: Path, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)

    def _ignore(directory: str, names: list[str]) -> set[str]:
        return {n for n in names if n in IGNORE}

    shutil.copytree(src, dest, dirs_exist_ok=True, ignore=_ignore)


def git_init_and_commit(repo: Path, message: str = "sandbox start") -> str:
    _run(repo, ["git", "-c", "init.templateDir=", "init"])
    _run(repo, ["git", "config", "user.email", "ticketcrew@local"])
    _run(repo, ["git", "config", "user.name", "TicketCrew"])
    _run(repo, ["git", "add", "-A"])
    _run(repo, ["git", "commit", "-m", message, "--allow-empty"])
    return _run(repo, ["git", "rev-parse", "HEAD"]).stdout.strip()


def git_commit(repo: Path, message: str) -> str:
    _run(repo, ["git", "add", "-A"])
    status = _run(repo, ["git", "status", "--porcelain"]).stdout.strip()
    if status:
        _run(repo, ["git", "commit", "-m", message])
    return _run(repo, ["git", "rev-parse", "HEAD"]).stdout.strip()


def git_checkout_branch(repo: Path, branch: str) -> None:
    _run(repo, ["git", "checkout", "-B", branch])


def git_diff(repo: Path) -> str:
    return _run(repo, ["git", "diff", "HEAD"]).stdout


def list_source_files(repo: Path, limit: int = 80) -> list[str]:
    files: list[str] = []
    for path in sorted(repo.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo).as_posix()
        if any(part in IGNORE for part in path.parts):
            continue
        if path.suffix in {".py", ".md", ".toml", ".txt", ".json", ".yml", ".yaml"}:
            files.append(rel)
        if len(files) >= limit:
            break
    return files


def read_files(repo: Path, rel_paths: list[str], max_chars: int = 12_000) -> str:
    chunks: list[str] = []
    used = 0
    for rel in rel_paths:
        path = (repo / rel).resolve()
        if not str(path).startswith(str(repo.resolve())):
            continue
        if not path.is_file():
            continue
        text = path.read_text(errors="replace")
        piece = f"--- {rel} ---\n{text}\n"
        if used + len(piece) > max_chars:
            chunks.append(f"--- {rel} ---\n[truncated]\n")
            break
        chunks.append(piece)
        used += len(piece)
    return "\n".join(chunks)


def write_files(repo: Path, files: list[tuple[str, str]]) -> None:
    for rel, content in files:
        path = (repo / rel).resolve()
        if not str(path).startswith(str(repo.resolve())):
            raise ValueError(f"Refusing to write outside sandbox: {rel}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def run_command(repo: Path, command: str, timeout: int = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=repo,
        shell=True,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _run(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, cwd=repo, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(
            f"{' '.join(args)} failed ({result.returncode}): {result.stderr or result.stdout}"
        )
    return result
