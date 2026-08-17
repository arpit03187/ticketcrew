from pathlib import Path

from ticketcrew.agents.security import Security


def test_security_flags_private_key(tmp_path: Path):
    secret = "-----BEGIN RSA PRIVATE KEY-----\\nabc\\n-----END RSA PRIVATE KEY-----"
    (tmp_path / "leak.py").write_text(f"KEY = '''{secret}'''\n")
    report = Security().run(tmp_path)
    assert report.passed is False
    assert report.findings
