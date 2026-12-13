"""For now JHT installs on Linux only: install.ps1 stops on Windows before anything (see test_installer_linux_only.py).

The script is run whole with -DryRun, under the PowerShell the Windows gate names (or pwsh off Windows).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from windows_native_fakes import WINDOWS, powershell_argv, windows_env

ROOT = Path(__file__).resolve().parent.parent
INSTALL_PS1 = ROOT / "scripts" / "install.ps1"


def sentence(lang: str) -> str:
    locale = ROOT / "shared" / "locales" / f"{lang}.json"
    return json.loads(locale.read_text(encoding="utf-8"))["installer.platform.linux_only"]


def _windows(tmp_path: Path, *args: str, **extra: str) -> tuple[subprocess.CompletedProcess, Path]:
    user = tmp_path / "user"
    user.mkdir(exist_ok=True)
    if WINDOWS:
        env = windows_env(tmp_path)
        env["PATH"] = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32")
    else:
        env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)}
    env.update({"USERPROFILE": str(user), "LOCALAPPDATA": str(user / "AppData" / "Local"),
                "JHT_LANG": "en", "JHT_MACHINE_OUTPUT": "1"})
    env.pop("JHT_ALLOW_UNSUPPORTED_PLATFORM", None)
    env.update(extra)
    argv = [*powershell_argv(), "-File", str(INSTALL_PS1), "-DryRun", *args]
    return subprocess.run(argv, env=env, capture_output=True, text=True, timeout=120), user


def test_windows_is_stopped_before_anything(tmp_path):
    done, user = _windows(tmp_path)

    assert done.returncode == 86, done.stdout + done.stderr
    assert f"platform_not_supported: {sentence('en')}" in done.stderr
    assert "Installer" not in done.stdout  # not even the header
    assert not (user / ".jht").exists() and not (user / ".local").exists()


@pytest.mark.parametrize("args,extra", [(("-AllowUnsupportedPlatform",), {}), ((), {"JHT_ALLOW_UNSUPPORTED_PLATFORM": "1"})])
def test_our_own_windows_tests_get_past_it(tmp_path, args, extra):
    done, _ = _windows(tmp_path, *args, **extra)

    assert done.returncode != 86, done.stdout + done.stderr
    assert "platform_not_supported" not in done.stderr
    assert "Installer (Win)" in done.stdout
