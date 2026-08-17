from __future__ import annotations

import re
from pathlib import Path

from ticketcrew.models import SecurityReport
from ticketcrew.sandbox import list_source_files

SECRET_PATTERNS = [
    (r"AKIA[0-9A-Z]{16}", "possible AWS access key"),
    (r"-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY-----", "private key material"),
    (r"ghp_[A-Za-z0-9]{20,}", "GitHub token"),
    (r"sk-[A-Za-z0-9]{20,}", "possible API secret"),
]


class Security:
    def run(self, workspace: Path) -> SecurityReport:
        findings: list[str] = []
        for rel in list_source_files(workspace, limit=200):
            text = (workspace / rel).read_text(errors="replace")
            for pattern, label in SECRET_PATTERNS:
                if re.search(pattern, text):
                    findings.append(f"{rel}: {label}")
        return SecurityReport(passed=not findings, findings=findings)
