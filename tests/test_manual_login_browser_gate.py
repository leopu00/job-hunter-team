"""The browser of the sign-in by hand: a system Chromium, never Chrome for Testing, with a window manager for its popups."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared" / "skills"))


def executable(path: Path, body: str = "exit 0") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return path


def test_the_tool_health_gate_refuses_chrome_for_testing_and_needs_a_window_manager(tmp_path: Path, monkeypatch):
    import tool_health

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    executable(bin_dir / "openbox")
    testing = executable(tmp_path / "ms-playwright" / "chrome", 'echo "<p>manual-login-ok</p>"')
    (bin_dir / "chromium").symlink_to(testing)
    monkeypatch.setenv("PATH", str(bin_dir))
    status, evidence = tool_health.check_manual_login_browser()
    assert status == "BROKEN" and "Chrome for Testing" in evidence

    (bin_dir / "chromium").unlink()
    executable(bin_dir / "chromium", 'echo "<html><body><p>manual-login-ok</p></body></html>"')
    assert tool_health.check_manual_login_browser()[0] == "OK"

    (bin_dir / "openbox").unlink()
    status, evidence = tool_health.check_manual_login_browser()
    assert status == "BROKEN" and "window manager" in evidence
