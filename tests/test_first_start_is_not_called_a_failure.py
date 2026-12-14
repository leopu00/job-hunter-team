"""The end of an install on Linux: the wait for the container of the team, and the swap when nobody can type a password.

A round on a clean Debian 13: the container was up and the setup ended with «did not start within 10s»; and the installer, after
saying that it took the default answer, waited in silence for the password of sudo.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

from wrapper_texts import say_functions

ROOT = Path(__file__).resolve().parents[1]


def _ensure_up(answers: str, wait: int) -> subprocess.CompletedProcess[str]:
    """ensure_up with a container that answers ``answers`` (exit codes, the last one for ever)."""
    text = (ROOT / "scripts/jht-wrapper.sh").read_text(encoding="utf-8")
    function = re.search(r"^ensure_up\(\) \{\n.*?^\}\n", text, re.S | re.M).group(0)
    script = f"""set -eu
CONTAINER_SERVICE=jht; JHT_UP_WAIT_S={wait}; answers=({answers}); n=0
container_up() {{ local a="${{answers[$n]}}"; [ $((n + 1)) -ge "${{#answers[@]}}" ] || n=$((n + 1)); return "$a"; }}
wait_for_tools_switch() {{ :; }}; team_stopped_by_person() {{ return 1; }}; ensure_bind_owner() {{ :; }}
telegram_prepare_legacy_inventory() {{ :; }}; telegram_lifecycle_if_available() {{ :; }}; compose_up_team() {{ echo UP; }}
stale_config_hint() {{ :; }}; tools_job_back() {{ :; }}; info() {{ echo "$*"; }}; err() {{ echo "$*" >&2; }}; err_unattestable() {{ echo "UNATTESTABLE $*" >&2; }}
{say_functions("en")}
{function}
ensure_up; echo READY
"""
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60, env={**os.environ, "LC_ALL": "C"})


def test_a_container_that_takes_its_time_is_waited_for():
    done = _ensure_up("3 3 3 3 0", 30)
    assert done.returncode == 0 and "READY" in done.stdout, done.stderr


def test_a_container_that_never_runs_is_said_not_started():
    done = _ensure_up("3", 1)
    assert done.returncode == 1 and "did not start within 60s" in done.stderr and "UNATTESTABLE" not in done.stderr


def test_a_container_that_runs_and_is_not_recognised_is_not_said_not_started():
    done = _ensure_up("3 1", 1)
    assert done.returncode == 1 and "UNATTESTABLE" in done.stderr and "did not start" not in done.stderr


@pytest.mark.skipif(os.uname().sysname != "Linux", reason="the swap is for Linux")
@pytest.mark.parametrize("open_sudo", [False, True], ids=["wants-a-password", "asks-nothing"])
def test_the_swap_never_waits_for_a_password_nobody_is_asked_for(tmp_path, open_sudo):
    fake = tmp_path / "bin"
    fake.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    tools = {
        # `tee` reads what it is given, as the real one: a printf whose reader has already gone ends the script now and then (141)
        "sudo": f'echo "sudo $*" >> "{log}"\n[ "$1" = -n ] || {{ echo WAITS >> "{log}"; exit 1; }}\n'
                f'case " $* " in *" tee "*) cat >/dev/null ;; esac\n{"exit 0" if open_sudo else "exit 1"}',
        # 4 GB of memory and no swap, whatever this computer has
        "awk": 'case "$*" in *MemTotal*) echo 4000000 ;; *SwapTotal*) echo 0 ;; *) exec /usr/bin/awk "$@" ;; esac',
        "id": 'case "$*" in -u) echo 1000 ;; *) exec /usr/bin/id "$@" ;; esac',
    }
    for name, body in tools.items():
        (fake / name).write_text(f"#!/bin/bash\n{body}\n", encoding="utf-8")
        (fake / name).chmod(0o755)
    env = {"HOME": str(tmp_path), "PATH": f"{fake}:/usr/bin:/bin", "LANG": "en_US.UTF-8", "TERM": "dumb"}
    done = subprocess.run(["bash", str(ROOT / "scripts/host-setup.sh"), "--host-type=vps"], env=env, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=60)
    calls = log.read_text()
    assert done.returncode == 0, done.stdout + done.stderr
    assert "WAITS" not in calls and "sudo -n true" in calls, calls
    said = "Swap not configured: sudo wants a password" in done.stdout + done.stderr
    assert said is not open_sudo
    assert ("sudo -n mkswap /swapfile" in calls) is open_sudo
