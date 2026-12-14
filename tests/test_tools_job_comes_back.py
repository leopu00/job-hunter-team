"""The job that brings the full image is put back when it is gone (JHT-T383, the POSIX wrapper).

That job (scripts/jht-tools.sh) pulls the full image, waits for the profile and makes the switch. It lives on the host and dies with
it: a server that restarts, or a day gone by before the profile was ready, left the team on the core image with no Scout, and only
another `jht up` put the job back. `jht tools pull`, the command the product tells the person to run, pulled and never switched.
The production code runs in bash with the fake engine of test_wrapper_tools_tier.py; nothing real is touched.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_wrapper_tools_tier import FULL, KICK_ENV, WRAPPER, _calls, _wait_until, box  # noqa: E402,F401  (box is the fixture)


def _ready(box):
    (box.home / "profile" / "ready.flag").write_text("2026-12-13T21:00:00Z\n", encoding="utf-8")


def _pulls(box):
    path = box.fake / "pulls"
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def _lock_of(box, pid: int, boot: str):
    lock = box.runtime / ".tools-pull.lock"
    lock.mkdir()
    (lock / "boot").write_text(f"{boot}\n", encoding="utf-8")
    (lock / "pid").write_text(f"{pid}\n", encoding="utf-8")


def test_the_pull_the_person_starts_ends_with_the_switch(box):
    tier = box.tier()
    assert box.run("tools_main pull", **KICK_ENV).stdout == "JHT_PHASE tools_pull\n"
    box.wait_for("ready")
    assert tier.exists() and _calls(box) == []          # the profile is not ready yet
    _ready(box)
    _wait_until(lambda: not tier.exists() and _calls(box) == ["down", "up"], f"pulled, and never switched: {_calls(box)}")
    box.wait_for_pull_end()
    assert _pulls(box) == [f"pull {FULL}"]


def test_a_pull_with_the_image_already_here_still_switches(box, tmp_path):
    """As the wrapper runs it: `set -euo pipefail`, and no boot to read (macOS). Nothing of that ends the job halfway."""
    tier = box.tier()
    (box.fake / "full-present").write_text("", encoding="utf-8")
    _ready(box)
    done = box.run("set -euo pipefail\ntools_main pull\necho end", **KICK_ENV, JHT_TOOLS_BOOT_ID_FILE=str(tmp_path / "none"))
    assert done.stdout == "end\n", done.stderr
    _wait_until(lambda: not tier.exists() and _calls(box) == ["down", "up"], f"the image is here, and no switch: {_calls(box)}")
    box.wait_for_pull_end()
    assert _pulls(box) == []


def test_after_a_restart_of_the_computer_the_job_is_put_back(box, tmp_path):
    """The lock of the job that died stays on disk, and its pid may be another process by now: here one that lives."""
    box.tier()
    boot = tmp_path / "boot_id"
    boot.write_text("after-the-restart\n", encoding="utf-8")
    _lock_of(box, os.getpid(), "before-the-restart")
    done = box.run("tools_resume", **{**KICK_ENV, "JHT_TOOLS_WAIT_MAX": "0"}, JHT_TOOLS_BOOT_ID_FILE=str(boot))
    assert done.returncode == 0 and done.stdout == "", done.stderr
    box.wait_for("ready")
    assert _pulls(box) == [f"pull {FULL}"]


@pytest.mark.parametrize("boot_in_lock", ["this-boot", ""])
def test_a_job_that_lives_is_never_doubled(box, tmp_path, boot_in_lock):
    """Empty: the lock of a job started by the wrapper of before, which wrote no boot."""
    box.tier()
    boot = tmp_path / "boot_id"
    boot.write_text("this-boot\n", encoding="utf-8")
    _lock_of(box, os.getpid(), boot_in_lock)
    assert box.run("tools_resume", **KICK_ENV, JHT_TOOLS_BOOT_ID_FILE=str(boot)).returncode == 0
    assert _pulls(box) == [] and (box.runtime / ".tools-pull.lock" / "pid").read_text(encoding="utf-8") == f"{os.getpid()}\n"


def test_the_job_writes_the_boot_it_belongs_to(box, tmp_path):
    box.tier()
    boot = tmp_path / "boot_id"
    boot.write_text("this-boot\n", encoding="utf-8")
    (box.fake / "pull-hold").write_text("", encoding="utf-8")
    box.run("tools_kick", **{**KICK_ENV, "JHT_TOOLS_WAIT_MAX": "0"}, JHT_TOOLS_BOOT_ID_FILE=str(boot))
    assert (box.runtime / ".tools-pull.lock" / "boot").read_text(encoding="utf-8") == "this-boot\n"
    (box.fake / "pull-hold").unlink()
    box.wait_for_pull_end()


def test_a_pull_refused_for_lack_of_room_is_not_tried_at_every_command(box):
    """`jht up` tries it again: the look at the disk removes the old images, too much for a command that only reads or talks."""
    box.tier()
    (box.runtime / ".tools-pull-failed").write_text("disk_low\n", encoding="utf-8")
    assert box.run("tools_resume", **KICK_ENV).returncode == 0
    assert _pulls(box) == [] and not (box.runtime / ".tools-pull.lock").exists()


# ── the wrapper: any command that needs the team puts the job back ───────────────────────────────────────────────────────────

def _function(name: str) -> str:
    return re.search(rf"(?ms)^{name}\(\) \{{\n.*?^\}}\n", WRAPPER.read_text(encoding="utf-8")).group(0)


def _ensure_up(tmp_path, *, running: bool, stopped: bool = False) -> subprocess.CompletedProcess:
    up = tmp_path / "up"
    if running:
        up.write_text("", encoding="utf-8")
    body = (
        'set -euo pipefail\nCONTAINER_SERVICE=jht\nerr() { :; }\ninfo() { :; }\njht_say() { :; }\nwait_for_tools_switch() { :; }\n'
        f'container_up() {{ [ -e "{up}" ] || return 3; }}\nteam_stopped_by_person() {{ return {0 if stopped else 1}; }}\n'
        'ensure_bind_owner() { :; }\ntelegram_prepare_legacy_inventory() { :; }\ntelegram_lifecycle_if_available() { echo telegram; }\n'
        f'compose_up_team() {{ echo compose; touch "{up}"; }}\ntools_job_back() {{ echo tools; }}\n'
        + _function("ensure_up") + "ensure_up\n")
    return subprocess.run(["bash", "-c", body], capture_output=True, text=True, timeout=30)


def test_a_command_puts_the_job_back_with_the_team_already_up(tmp_path):
    done = _ensure_up(tmp_path, running=True)
    assert done.returncode == 0 and done.stdout.split() == ["tools"], done.stdout + done.stderr


def test_a_command_puts_the_job_back_after_starting_the_team(tmp_path):
    done = _ensure_up(tmp_path, running=False)
    assert done.returncode == 0 and done.stdout.split() == ["compose", "telegram", "tools"], done.stdout + done.stderr


def test_a_team_the_person_stopped_gets_no_job(tmp_path):
    done = _ensure_up(tmp_path, running=False, stopped=True)
    assert done.returncode == 1 and done.stdout == ""


@pytest.mark.parametrize("tier,digest,load,expected", [
    (True, "abc", "return 0", "resumed"), (False, "abc", "return 0", ""), (True, "", "return 0", ""), (True, "abc", "return 1", ""),
])
def test_putting_the_job_back_says_nothing_and_never_fails_the_command(tmp_path, tier, digest, load, expected):
    if tier:
        (tmp_path / "runtime-tier").write_text("core\n", encoding="utf-8")
    trace = tmp_path / "trace"
    body = (f'set -euo pipefail\nRUNTIME_TIER_FILE="{tmp_path}/runtime-tier"\nruntime_helper_digest() {{ printf "%s" "{digest}"; }}\n'
            f'runtime_helper_load() {{ echo noise; echo noise >&2; {load}; }}\n'
            f'tools_resume() {{ echo noise; printf resumed > "{trace}"; return 1; }}\n'
            + _function("tools_job_back") + "tools_job_back\necho next\n")
    done = subprocess.run(["bash", "-c", body], capture_output=True, text=True, timeout=30)
    assert (done.returncode, done.stdout, done.stderr) == (0, "next\n", ""), done.stdout + done.stderr
    assert (trace.read_text(encoding="utf-8") if trace.exists() else "") == expected
