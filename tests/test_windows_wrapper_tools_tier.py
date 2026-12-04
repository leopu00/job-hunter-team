"""The tier of the host runtime in the Windows wrapper and in scripts/jht-tools.ps1 (the PowerShell port of the POSIX cases in
test_wrapper_tools_tier.py).

The wrapper's own functions are read through the AST; docker is a native fake (on Windows, the shell JHT_TEST_SHELL names: Windows
PowerShell 5.1 by default). The detached pull and the `up` of the switch run a stub that stands for the wrapper.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
from windows_native_fakes import ENGINE_CHECK, WINDOWS, assert_engine, install_fake, powershell_argv, windows_env

ROOT = Path(__file__).resolve().parent.parent
WRAPPER = ROOT / "scripts" / "jht-wrapper.ps1"
TOOLS = ROOT / "scripts" / "jht-tools.ps1"

FULL = "ghcr.io/leopu00/jht@sha256:" + "a" * 64
CORE_DIGEST = "sha256:" + "b" * 64

FAKE_DOCKER = r"""#!/bin/sh
case "$1" in
  info) [ -e "$FAKE/engine-down" ] && exit 1; exit 0 ;;
  image)
    # `image inspect --format '{{.Id}}' REF`: the core image is always here, the full one only once pulled
    if [ "$2" = inspect ] && [ "$3" = --format ]; then
      case "$5" in *@sha256:bbbb*) echo sha256:coreid; exit 0 ;; esac
      [ -e "$FAKE/full-present" ] && { echo sha256:fullid; exit 0; }; exit 1
    fi
    [ -e "$FAKE/full-present" ] && exit 0; exit 1 ;;
  exec) echo "$*" >> "$FAKE/exec-args"
    [ -e "$FAKE/exec-gone" ] && { echo REPL-LINE; echo 'Error: no container with name or ID "jht" found: no such container' >&2; exit 125; }
    [ -e "$FAKE/exec-engine-gone" ] && { echo REPL-LINE; echo 'Error: Get "http://d/v6.0.2/libpod/exec/0123abcd/json": EOF' >&2; exit 125; }
    [ -e "$FAKE/exec-session-gone" ] && { echo REPL-LINE; echo 'Error: retrieving exec session 0123abcd from container 99ff00: no container with ID 99ff00 found in database: no such container' >&2; exit 125; }
    exit 0 ;;
  pull) echo "$*" >> "$FAKE/pulls"; n=0; while [ -e "$FAKE/pull-hold" ] && [ "$n" -lt 300 ]; do sleep 0.1; n=$((n+1)); done; [ -e "$FAKE/pull-fails" ] && exit 1; if [ -s "$FAKE/pull-fails-left" ]; then left=$(cat "$FAKE/pull-fails-left"); if [ "$left" -gt 0 ]; then echo $((left-1)) > "$FAKE/pull-fails-left"; exit 1; fi; fi; : > "$FAKE/full-present"; exit 0 ;;
esac
exit 0
"""

# The part of the harness every case shares: the variables the wrapper has, the library, then the case.
PRELUDE = r"""
$ErrorActionPreference = 'Stop'
$RuntimeDir = $env:T_RUNTIME; $JhtHome = $env:T_HOME; $DefaultRuntimeImage = $env:T_FULL; $CoreImageDigest = $env:T_CORE
$RuntimeTierFile = Join-Path $RuntimeDir 'runtime-tier'; $RuntimeImageFile = Join-Path $RuntimeDir 'runtime-image'
$RuntimeTierIntegrity = Join-Path $RuntimeDir '.runtime-tier-integrity'
$RuntimeManifest = Join-Path $RuntimeDir '.runtime-integrity'; $RuntimeTierIntegrity = Join-Path $RuntimeDir '.runtime-tier-integrity'; $ComposeFile = Join-Path $RuntimeDir 'docker-compose.yml'
$WrapperPath = $env:T_STUB; $ContainerRuntime = 'docker'
function Write-Err { param([string]$Msg) [Console]::Error.WriteLine("error: $Msg") }
. $env:T_TOOLS
"""

# Stands for the wrapper: `tools ...` runs the library, `up` leaves a trace.
STUB = r"""
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)
$RuntimeDir = $env:T_RUNTIME; $JhtHome = $env:T_HOME; $DefaultRuntimeImage = $env:T_FULL
$RuntimeTierFile = Join-Path $RuntimeDir 'runtime-tier'
$RuntimeTierIntegrity = Join-Path $RuntimeDir '.runtime-tier-integrity'
# the wrapper has it: the detached job of `tools_kick` runs `up` and `down` through it
$WrapperPath = $env:T_STUB
# the wrapper's own: a `jht down` of the person
function Test-JhtTeamStoppedByPerson { return (Test-Path -LiteralPath (Join-Path $env:FAKE 'team-stopped')) }
function Write-Err { param([string]$Msg) [Console]::Error.WriteLine("error: $Msg") }
$CoreImageDigest = $env:T_CORE
if (Test-Path -LiteralPath (Join-Path $env:FAKE 'running')) { . $env:T_CLEAN_FAKES }
# the switch under way while it stops and starts the team: .tools-switching holds the pid of a living job
$switching = Join-Path $RuntimeDir '.tools-switching'
if ($Rest[0] -in @('down', 'up')) {
  $said = 'quiet'
  if (Test-Path -LiteralPath $switching) { $pidText = ([IO.File]::ReadAllText($switching)).Trim(); if ($pidText -match '^[0-9]+$' -and (Get-Process -Id ([int]$pidText) -ErrorAction SilentlyContinue)) { $said = 'switching' } }
  Add-Content -LiteralPath (Join-Path $env:FAKE 'switching-calls') -Value ($Rest[0] + ' ' + $said)
}
if ($Rest[0] -eq 'down') { Add-Content -LiteralPath (Join-Path $env:FAKE 'tier-calls') -Value ("down " + $(if (Test-Path -LiteralPath $RuntimeTierFile) { 'core' } else { 'full' })); Add-Content -LiteralPath (Join-Path $env:FAKE 'wrapper-calls') -Value 'down'; New-Item -ItemType File -Force -Path (Join-Path $env:FAKE 'downed') | Out-Null; exit 0 }
if ($Rest[0] -eq 'up') {
  $tier = if (Test-Path -LiteralPath $RuntimeTierFile) { 'core' } else { 'full' }
  Add-Content -LiteralPath (Join-Path $env:FAKE 'wrapper-calls') -Value ("up image=" + $env:JHT_IMAGE)
  Add-Content -LiteralPath (Join-Path $env:FAKE 'tier-calls') -Value ("up " + $tier)
  # up-refused: the engine refuses the up until a down (a team started with another configuration); up-fails: always
  if (Test-Path -LiteralPath (Join-Path $env:FAKE 'up-fails')) { exit 1 }
  if ((Test-Path -LiteralPath (Join-Path $env:FAKE 'up-refused')) -and -not (Test-Path -LiteralPath (Join-Path $env:FAKE 'downed'))) { exit 1 }
  exit 0
}
. $env:T_TOOLS
exit (Invoke-ToolsCommand @($Rest | Select-Object -Skip 1))
"""


# The wrapper's functions the helper uses for the disk and the old images, faked: the free bytes in $FAKE/free (none = cannot be
# measured), the image the container runs in $FAKE/running, the cleaning writes its arguments in $FAKE/prune and frees $FAKE/freed.
CLEAN_FAKES = r"""
function Get-DiskFreeMeasure { param([string]$Path) $f = Join-Path $env:FAKE 'free'; if (-not (Test-Path -LiteralPath $f)) { return $null }; return @{ Free = [long]([IO.File]::ReadAllText($f).Trim()); Total = [long]1000000000000 } }
function Get-DiskGibText { param([long]$Kib) return [string][long][Math]::Floor($Kib / 1048576) }
function Get-PlainImageId { param([string]$Id) return (([string]$Id).Trim() -replace '^sha256:', '') }
function Get-UpgradeImage { $f = Join-Path $env:FAKE 'running'; if (Test-Path -LiteralPath $f) { return ([IO.File]::ReadAllText($f)).Trim() }; return '' }
function Remove-OldJhtImages {
  param([string]$Current, [string]$Previous)
  Add-Content -LiteralPath (Join-Path $env:FAKE 'prune') -Value ("$Current $Previous json=" + $script:UpgradeJson)
  $script:MachineSpaceNote = $null; $n = Join-Path $env:FAKE 'note'; if (Test-Path -LiteralPath $n) { $script:MachineSpaceNote = ([IO.File]::ReadAllText($n)).Trim() }
  $freed = [long]0; $f = Join-Path $env:FAKE 'freed'; if (Test-Path -LiteralPath $f) { $freed = [long]([IO.File]::ReadAllText($f).Trim()) }
  $script:UpgradePrune = [ordered]@{ removed = 2; freedBytes = $freed }
}
"""


@pytest.fixture()
def box(tmp_path):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    home = tmp_path / "jht"
    (home / "profile").mkdir(parents=True)
    fake = tmp_path / "fake"
    bin_dir = tmp_path / "bin"
    fake.mkdir()
    bin_dir.mkdir()
    install_fake(bin_dir, "docker.exe" if WINDOWS else "docker", FAKE_DOCKER)
    stub = tmp_path / "stub.ps1"
    stub.write_text(STUB, encoding="utf-8")
    clean_fakes = tmp_path / "clean-fakes.ps1"
    clean_fakes.write_text(CLEAN_FAKES, encoding="utf-8")

    def run(body: str, **extra):
        harness = tmp_path / "harness.ps1"
        harness.write_text(ENGINE_CHECK + PRELUDE + body, encoding="utf-8")
        engine = tmp_path / "engine.txt"
        env = {
            **(windows_env(tmp_path) if WINDOWS else os.environ),
            "PATH": str(bin_dir) if WINDOWS else f"{bin_dir}{os.pathsep}/usr/bin{os.pathsep}/bin",
            "JHT_ENGINE_FILE": str(engine), "FAKE": str(fake), "T_RUNTIME": str(runtime), "T_HOME": str(home),
            "T_FULL": FULL, "T_CORE": CORE_DIGEST, "T_STUB": str(stub), "T_TOOLS": str(TOOLS), "T_CLEAN_FAKES": str(clean_fakes),
            "JHT_TOOLS_RETRY_FOR": "0", **extra,   # one try, unless a test asks more
        }
        # Output goes to files, not pipes: on Linux the detached pull inherits the pipes of the harness and `capture_output` would wait
        # for it to close them, that is for the whole pull (Windows starts it with a window of its own and holds nothing).
        out, err = tmp_path / "harness.out", tmp_path / "harness.err"
        with open(out, "wb") as stdout, open(err, "wb") as stderr:
            ran = subprocess.run([*powershell_argv(), "-File", str(harness)], env=env, stdout=stdout, stderr=stderr, timeout=180)
        done = subprocess.CompletedProcess(ran.args, ran.returncode, out.read_text(encoding="utf-8", errors="replace"),
                                           err.read_text(encoding="utf-8", errors="replace"))
        assert_engine(engine, done.stderr)
        return done

    def tier():
        path = runtime / "runtime-tier"
        path.write_text("core\n", encoding="utf-8", newline="\n")
        return path

    def notice():
        # The detached job writes the notice beside it and renames it over it: on Windows a read that meets the rename is
        # refused (PermissionError), and an instant later the whole new file is there. The test reads again, as the Capitano does.
        path = home / "state" / "tools.json"
        for _ in range(50):
            try:
                return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
            except PermissionError:
                time.sleep(0.1)
        return json.loads(path.read_text(encoding="utf-8"))

    def wait_for(state: str):
        # The pull runs in a process of its own: on the gate's Windows runner, with Windows PowerShell 5.1 and the other tests of the
        # slice starting shells of their own, it took more than 30 seconds to write its end. What this waits for is the state.
        for _ in range(600):
            data = notice()
            if data and data["state"] == state:
                return data
            time.sleep(0.2)
        raise AssertionError(f"the notice never reached {state}: {notice()}")

    return type("Box", (), {"run": run, "tier": tier, "runtime": runtime, "home": home, "fake": fake, "notice": notice,
                            "wait_for": wait_for})


def _lines(done) -> list[str]:
    return [line.strip() for line in done.stdout.splitlines() if line.strip()]


def status(box):
    done = box.run("exit (Invoke-ToolsCommand @('status', '--json'))")
    assert done.returncode == 0, done.stdout + done.stderr
    assert len(_lines(done)) == 1
    return json.loads(_lines(done)[0])


def test_status_without_a_tier_is_none_and_full(box):
    assert status(box) == {"ok": True, "state": "none", "tier": "full", "reason": ""}


def test_status_is_pending_then_ready_from_the_engine(box):
    box.tier()
    assert status(box) == {"ok": True, "state": "pending", "tier": "core", "reason": ""}
    (box.fake / "full-present").write_text("", encoding="utf-8")
    assert status(box)["state"] == "ready"


def test_status_is_an_error_when_the_engine_does_not_answer(box):
    box.tier()
    (box.fake / "engine-down").write_text("", encoding="utf-8")
    assert status(box) == {"ok": False, "error": "engine_unreachable"}


def test_pull_prints_the_phase_once_and_ends_ready_with_the_notice(box):
    box.tier()
    # the fake pull waits for the test to let it go: "pulling" is there to be seen by construction, not because a child is slower
    (box.fake / "pull-hold").write_text("", encoding="utf-8")
    done = box.run("exit (Invoke-ToolsCommand @('pull'))")
    assert done.returncode == 0 and _lines(done) == ["JHT_PHASE tools_pull"], done.stdout + done.stderr
    assert box.notice()["state"] == "pulling" and box.notice()["tier"] == "core"
    again = box.run("exit (Invoke-ToolsCommand @('pull'))")
    assert again.returncode == 0 and _lines(again) == [], again.stdout + again.stderr
    assert status(box)["state"] == "pulling"
    (box.fake / "pull-hold").unlink()
    ready = box.wait_for("ready")
    assert ready["schema"] == 1 and ready["reason"] == ""
    assert len((box.fake / "pulls").read_text(encoding="utf-8").splitlines()) == 1
    third = box.run("exit (Invoke-ToolsCommand @('pull'))")
    assert _lines(third) == []


def test_a_failed_pull_is_failed_with_its_code(box):
    box.tier()
    (box.fake / "pull-fails").write_text("", encoding="utf-8")
    assert _lines(box.run("exit (Invoke-ToolsCommand @('pull'))")) == ["JHT_PHASE tools_pull"]
    assert box.wait_for("failed")["reason"] == "pull_failed"
    assert status(box) == {"ok": True, "state": "failed", "tier": "core", "reason": "pull_failed"}


def test_a_pull_the_network_broke_is_tried_again_by_itself(box):
    """JHT-T367: two failed pulls, then the third goes; meanwhile the notice says `pulling` with `retrying`."""
    box.tier()
    (box.fake / "pull-fails-left").write_text("2\n", encoding="utf-8")
    assert _lines(box.run("exit (Invoke-ToolsCommand @('pull'))", JHT_TOOLS_RETRY_WAITS="1 2", JHT_TOOLS_RETRY_FOR="60", JHT_TOOLS_RETRY_MIN="1")) == ["JHT_PHASE tools_pull"]
    box.wait_for("ready")
    assert len((box.fake / "pulls").read_text(encoding="utf-8").splitlines()) == 3


def test_the_windows_tries_end_with_failed_when_their_time_is_over(box):
    box.tier()
    (box.fake / "pull-fails").write_text("", encoding="utf-8")
    box.run("exit (Invoke-ToolsCommand @('pull'))", JHT_TOOLS_RETRY_WAITS="1", JHT_TOOLS_RETRY_FOR="2", JHT_TOOLS_RETRY_MIN="1")
    assert box.wait_for("failed")["reason"] == "pull_failed"


def test_switch_is_silent_until_the_profile_is_ready_and_the_full_image_is_here(box):
    tier = box.tier()
    (box.fake / "full-present").write_text("", encoding="utf-8")
    assert _lines(box.run("exit (Invoke-ToolsCommand @('switch'))")) == []
    assert tier.exists() and not (box.fake / "wrapper-calls").exists()
    (box.home / "profile" / "ready.flag").write_text("2026-11-10T09:00:00Z\n", encoding="utf-8")
    (box.fake / "full-present").unlink()
    assert _lines(box.run("exit (Invoke-ToolsCommand @('switch'))")) == [] and tier.exists()


def test_switch_drops_the_tier_and_its_integrity_and_ups_the_full_image(box):
    tier = box.tier()
    integrity = box.runtime / ".runtime-tier-integrity"
    integrity.write_text("runtime-tier=x\n", encoding="utf-8")
    (box.fake / "full-present").write_text("", encoding="utf-8")
    (box.home / "profile" / "ready.flag").write_text("2026-11-10T09:00:00Z\n", encoding="utf-8")
    done = box.run("$env:JHT_IMAGE = 'stale'\nexit (Invoke-ToolsCommand @('switch'))")
    assert done.returncode == 0 and _lines(done) == ["JHT_PHASE tools_ready"], done.stdout + done.stderr
    assert not tier.exists() and not integrity.exists()
    assert (box.fake / "wrapper-calls").read_text(encoding="utf-8").split() == ["up", "image="]
    assert box.notice()["tier"] == "full" and box.notice()["state"] == "ready"


def test_an_unknown_subcommand_is_a_usage_error(box):
    done = box.run("exit (Invoke-ToolsCommand @('unknown'))")
    # said in the language the wrapper decided (integration.tools.usage, 7 languages): the command is the same in every one
    assert done.returncode == 2 and "jht tools status --json | pull | switch" in done.stderr


# ── the wrapper: which image, and whether the tier file can be believed ──────────────────────────────────────────────────────

TRUST = r"""
$tokens = $null; $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($env:T_WRAPPER_SRC, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw "parse: $($errors[0])" }
foreach ($name in @('Write-RuntimeManifest', 'Test-RuntimeExtrasPin', 'Test-RuntimeBundleTrusted')) {
  $fn = $ast.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name }, $true)
  Invoke-Expression $fn.Extent.Text
}
$RuntimeExtrasFile = Join-Path $RuntimeDir 'runtime-extras-image'; $RuntimeExtrasIntegrity = Join-Path $RuntimeDir '.runtime-extras-integrity'
function Test-RuntimePathAuthority { $true }
function Test-RuntimeAncestorsWithoutReparsePoint { param($p) $true }
function Test-ProtectedRuntimeNode { param($p, [switch]$Directory) $true }
function Set-ProtectedRuntimeNodeOwner { param($p) $true }
function Test-RuntimeDirectoryAcl { $true }
function Test-RuntimeHelpersTrusted { $true }
$AclHelperPath = Join-Path $RuntimeDir 'windows-private-acl.ps1'
$WrapperPath = $env:T_WRAPPER_SRC
"""


def _trust(box, case: str, *, tier_text: str | None = None, core: str = CORE_DIGEST, pin: bool = False):
    (box.runtime / "docker-compose.yml").write_text("services:\n  jht:\n    volumes:\n      - jht-runtime-mask:/jht_home/runtime\n", encoding="utf-8")
    (box.runtime / "windows-private-acl.ps1").write_text("helper\n", encoding="utf-8")
    if pin:
        (box.runtime / "runtime-image").write_text(FULL + "\n", encoding="utf-8", newline="\n")
    if tier_text is not None:
        (box.runtime / "runtime-tier").write_text(tier_text, encoding="utf-8", newline="\n")
        # what the installer writes beside it: the hash of the file as it was written
        import hashlib
        digest = hashlib.sha256((box.runtime / "runtime-tier").read_bytes()).hexdigest()
        (box.runtime / ".runtime-tier-integrity").write_text(f"runtime-tier={digest}\n", encoding="utf-8", newline="\n")
    body = (TRUST + f"$CoreImageDigest = '{core}'\nWrite-RuntimeManifest\n"
            + case)
    return box.run(body, T_WRAPPER_SRC=str(WRAPPER))


def test_an_attested_core_tier_selects_the_core_image_by_digest(box):
    done = _trust(box, "if (Test-RuntimeBundleTrusted) { 'trusted ' + $env:JHT_IMAGE } else { 'untrusted' }", tier_text="core\n")
    assert _lines(done) == [f"trusted ghcr.io/leopu00/jht@{CORE_DIGEST}"], done.stdout + done.stderr
    assert "runtime-tier" not in (box.runtime / ".runtime-integrity").read_text(encoding="utf-8"), "the app compares the exact keys of the main manifest"


def test_no_tier_file_is_the_whole_image_of_before(box):
    done = _trust(box, "if (Test-RuntimeBundleTrusted) { 'trusted [' + $env:JHT_IMAGE + ']' } else { 'untrusted' }")
    assert _lines(done) == ["trusted []"], done.stdout + done.stderr


@pytest.mark.parametrize("what", ["other content", "wrapper without a core digest", "next to a test pin", "changed after the manifest"])
def test_a_tier_file_that_cannot_be_believed_is_untrusted(box, what):
    kwargs = {"tier_text": "core\n"}
    case = "if (Test-RuntimeBundleTrusted) { 'trusted' } else { 'untrusted' }"
    if what == "other content":
        kwargs["tier_text"] = "full\n"
    elif what == "wrapper without a core digest":
        kwargs["core"] = ""
    elif what == "next to a test pin":
        kwargs["pin"] = True
    else:
        # same word, other bytes: only the hash in the manifest can tell
        case = "[IO.File]::WriteAllText($RuntimeTierFile, \"core`r`n\")\n" + case
    done = _trust(box, case, **kwargs)
    assert _lines(done) == ["untrusted"], done.stdout + done.stderr


def test_a_manifest_that_attests_a_removed_tier_file_is_an_interrupted_switch(box):
    case = "Remove-Item -LiteralPath $RuntimeTierFile -Force\nif (Test-RuntimeBundleTrusted) { 'trusted [' + $env:JHT_IMAGE + ']' } else { 'untrusted' }"
    done = _trust(box, case, tier_text="core\n")
    assert _lines(done) == ["trusted []"], done.stdout + done.stderr


# ── the wiring: `jht tools` is a host helper like `jht integration` (static: the same files the integration test reads) ─────

def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def test_jht_tools_is_a_host_helper_the_installer_ships_the_enabler_attests_and_the_wrapper_loads_after_its_digest():
    wrapper = _text(WRAPPER)
    installer = _text(ROOT / "scripts" / "install.ps1")
    enabler = _text(ROOT / "scripts" / "enable-podman-windows-runtime.ps1")
    assert "$RuntimeHelpers = @('jht-integration.ps1', 'jht-tools.ps1', 'configure-podman-windows-network.ps1', 'wsl-interop-connect-proxy.py')" in wrapper
    assert re.search(r"'tools' \{\n    Require-ComposeFile\n", wrapper)
    tools_branch = wrapper.split("  'tools' {")[1].split("\n  'telegram' {")[0]
    assert "Install-RuntimeHelpers" not in tools_branch, "no command of jht tools downloads a missing helper (A3)"
    assert ". (Join-Path $RuntimeDir 'jht-tools.ps1')\n    exit (Invoke-ToolsCommand $Rest)" in wrapper
    assert "'integration', 'screen', 'linkedin', 'tools'," in wrapper, "its --help is the local one"
    assert "'scripts/jht-tools.ps1'" in installer and "(Join-Path $RuntimeDir 'jht-tools.ps1')" in installer
    assert "jht-tools.ps1=$toolsHash" in enabler and "(Join-Path $RuntimeDir 'jht-tools.ps1')" in enabler
    assert "$toolsHash" not in next(line for line in enabler.splitlines() if line.startswith('$manifest = "version=1'))
    assert _text(TOOLS).count("\n# JHT_RUNTIME_HELPER=1\n") == 1
    assert (ROOT / "web" / "public" / "install.ps1").read_bytes() == (ROOT / "scripts" / "install.ps1").read_bytes()


# ── the notice for the container is written only into a real folder and over a plain file ────────────────────────────────────

def test_a_junction_in_place_of_the_state_folder_sends_the_notice_nowhere(box, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    body = ("New-Item -ItemType Junction -Path (Join-Path $JhtHome 'state') -Target $env:T_ELSEWHERE | Out-Null\n"
            "Write-ToolsNotice 'ready' 'core' '' ''\n[Console]::Out.WriteLine('done')\n")
    done = box.run(body, T_ELSEWHERE=str(elsewhere))
    assert _lines(done) == ["done"], done.stdout + done.stderr
    assert list(elsewhere.iterdir()) == [], "nothing written through the junction"


def test_a_link_in_place_of_tools_json_is_not_written_through(box, tmp_path):
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me\n", encoding="utf-8")
    body = ("New-Item -ItemType Directory -Path (Join-Path $JhtHome 'state') -Force | Out-Null\n"
            "try { New-Item -ItemType SymbolicLink -Path (Join-Path $JhtHome 'state\\tools.json') -Target $env:T_VICTIM -ErrorAction Stop | Out-Null }\n"
            "catch { [Console]::Out.WriteLine('NO_SYMLINK'); exit 0 }\n"
            "Write-ToolsNotice 'ready' 'core' '' ''\n[Console]::Out.WriteLine('done')\n")
    done = box.run(body, T_VICTIM=str(victim))
    if _lines(done) == ["NO_SYMLINK"]:
        pytest.skip("this account may not create symbolic links")
    assert _lines(done) == ["done"], done.stdout + done.stderr
    assert victim.read_text(encoding="utf-8") == "keep me\n"


def test_a_real_state_folder_is_written_as_before(box):
    done = box.run("Write-ToolsNotice 'ready' 'core' '' '2026-11-10T00:00:00Z'\n[Console]::Out.WriteLine('done')")
    assert _lines(done) == ["done"] and box.notice()["state"] == "ready"


def test_the_detached_pull_asks_for_a_hidden_window_only_where_the_parameter_exists():
    """PowerShell 7 on Linux (the runner of the gate, the machine of the big suite) refuses `Start-Process -WindowStyle`."""
    text = _text(TOOLS)
    start = text.split("function Start-ToolsJob")[1].split("function ")[0]   # the one that starts the detached job
    assert "Start-Process -FilePath $shell -WindowStyle" not in start, "the parameter must not be on the command line itself"
    assert "if ($PSVersionTable.PSEdition -eq 'Desktop' -or $IsWindows) { $start.WindowStyle = 'Hidden' }" in start
    assert start.index("$start.WindowStyle") < start.index("Start-Process @start")


# ── before the helpers are there: the read-only commands the app reads answer «not installed yet» ──────────────────────────

ABSENT = r"""
$tokens = $null; $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($env:T_WRAPPER_SRC, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw "parse: $($errors[0])" }
$null = Invoke-Expression ($ast.Extent.Text.Substring($ast.Extent.Text.IndexOf('$IntegrationIdsAbsent = ')).Split("`n")[0])
foreach ($name in 'Get-JhtTextTable', 'Get-JhtText', 'Format-JhtText', 'Write-RuntimeHelperAbsentAnswer') {
  $fn = $ast.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name }, $true)
  Invoke-Expression $fn.Extent.Text
}
function Get-JhtTextLanguage { return 'it' }
$argv = @(ConvertFrom-Json -InputObject $env:T_ARGS | ForEach-Object { $_ })
$answered = Write-RuntimeHelperAbsentAnswer $argv[0] ([string[]]@($argv | Select-Object -Skip 1))
[Console]::Out.WriteLine("answered=$answered")
"""


def _absent(box, *args: str):
    import json as _json
    done = box.run(ABSENT, T_WRAPPER_SRC=str(WRAPPER), T_ARGS=_json.dumps(list(args)))
    assert done.returncode == 0, done.stdout + done.stderr
    lines = _lines(done)
    return lines[:-1], lines[-1]


IDS = ["google", "telegram", "mail", "linkedin-login", "screen", "media"]


def test_tools_status_json_answers_a_valid_state(box):
    out, answered = _absent(box, "tools", "status", "--json")
    assert answered == "answered=True"
    assert json.loads(out[0]) == {"ok": True, "state": "none", "tier": "full", "reason": "not_installed"} and len(out) == 1


def test_integration_list_and_status_answer_for_every_id_in_json_and_in_words(box):
    out, answered = _absent(box, "integration", "list", "--json")
    rows = json.loads(out[0])["integrations"]
    assert answered == "answered=True" and [r["id"] for r in rows] == IDS and {r["state"] for r in rows} == {"not_installed"}
    one, _ = _absent(box, "integration", "status", "mail", "--json")
    assert json.loads(one[0]) == {"id": "mail", "state": "not_installed", "reason": "non ancora installato"}
    words, _ = _absent(box, "integration", "list")
    assert [line.split()[0] for line in words] == IDS and all("non installato" in line for line in words)


@pytest.mark.parametrize("args", [("integration", "status", "bogus", "--json"), ("integration", "list", "--bogus"), ("integration", "list", "mail"),
                                  ("integration", "add", "media"), ("tools", "status"), ("tools", "pull"), ("tools", "switch")])
def test_anything_else_is_left_to_the_helper_and_its_error(box, args):
    out, answered = _absent(box, *args)
    assert answered == "answered=False" and out == []


def test_the_two_branches_ask_for_the_answer_only_while_the_helper_is_not_declared():
    wrapper = _text(WRAPPER)
    assert "if (-not (Test-RuntimeHelperDeclared 'jht-integration.ps1') -and (Write-RuntimeHelperAbsentAnswer 'integration' $Rest)) { exit 0 }" in wrapper
    assert "if (-not (Test-RuntimeHelperDeclared 'jht-tools.ps1') -and (Write-RuntimeHelperAbsentAnswer 'tools' $Rest)) { exit 0 }" in wrapper
    assert re.search(r"^\$IntegrationIdsAbsent = @\('google', 'telegram', 'mail', 'linkedin-login', 'screen', 'media'\)$", wrapper, re.M)


def test_the_ids_of_the_answer_are_the_ones_of_the_helper():
    theirs = re.search(r"^\$IntegrationIds = @\((.*)\)$", _text(ROOT / "scripts" / "jht-integration.ps1"), re.M).group(1)
    ours = re.search(r"^\$IntegrationIdsAbsent = @\((.*)\)$", _text(WRAPPER), re.M).group(1)
    assert ours == theirs, "two lists, one meaning: the wrapper answers for the ids the helper knows"


# ── Invoke-ToolsKick: the CLI keeps the tools moving, as the desktop app's round did ──────────────────────────────────────────

KICK_ENV = {"JHT_TOOLS_WAIT_STEP": "1", "JHT_TOOLS_SWITCH_GRACE": "0", "JHT_TOOLS_WAIT_MAX": "120", "JHT_TOOLS_QUIET_MAX": "20"}


def _until(check, what, rounds=600):
    for _ in range(rounds):
        if check():
            return
        time.sleep(0.2)
    raise AssertionError(what)


def _calls(box):
    path = box.fake / "wrapper-calls"
    return [line.split(" ")[0] for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []


def person(box):
    return box.run("[Console]::Out.WriteLine((Get-ToolsPersonState))", **KICK_ENV).stdout.strip()


def test_kick_pulls_once_then_switches_when_the_profile_is_ready(box):
    tier = box.tier()
    (box.fake / "pull-hold").write_text("", encoding="utf-8")
    done = box.run("exit (Invoke-ToolsKick)", **KICK_ENV)
    assert done.returncode == 0 and _lines(done) == [], done.stdout + done.stderr
    assert person(box) == "arriving"
    assert box.run("exit (Invoke-ToolsKick)", **KICK_ENV).returncode == 0          # a second `jht up`: no second job
    (box.fake / "pull-hold").unlink()
    box.wait_for("ready")
    assert person(box) == "waiting" and tier.exists() and _calls(box) == []
    (box.home / "profile" / "ready.flag").write_text("2026-11-14T21:00:00Z\n", encoding="utf-8")
    _until(lambda: not tier.exists() and _calls(box) == ["down", "up"], f"the job never made the switch: {_calls(box)}")
    _until(lambda: (box.notice() or {}).get("tier") == "full", f"no notice of the full image: {box.notice()}")
    assert (box.fake / "pulls").read_text(encoding="utf-8").splitlines() == [f"pull {FULL}"]


def test_the_switch_stops_the_core_team_before_the_tier_goes_and_starts_it_on_the_full_image(box):
    tier = box.tier()
    (box.fake / "full-present").write_text("", encoding="utf-8")
    (box.home / "profile" / "ready.flag").write_text("2026-11-14T21:00:00Z\n", encoding="utf-8")
    assert box.run("exit (Invoke-ToolsKick)", **KICK_ENV).returncode == 0
    path = box.fake / "tier-calls"
    _until(lambda: path.exists() and path.read_text(encoding="utf-8").split() == ["down", "core", "up", "full"],
           f"not down on core, then up on full: {path.read_text(encoding='utf-8') if path.exists() else ''}")
    _until(lambda: (box.notice() or {}).get("tier") == "full", f"no notice of the full image: {box.notice()}")
    assert not tier.exists() and box.notice()["state"] == "ready"


def test_the_switch_says_it_is_under_way_while_it_stops_and_starts_the_team(box):
    """The REPL of `jht team chat` runs in the container: the down of the switch ends it. While the job stops the core team and
    starts the full one, .tools-switching holds its pid, for the wrapper to say why the chat ended; after, it is gone."""
    tier = box.tier()
    (box.fake / "full-present").write_text("", encoding="utf-8")
    (box.home / "profile" / "ready.flag").write_text("2026-11-14T21:00:00Z\n", encoding="utf-8")
    assert box.run("exit (Invoke-ToolsKick)", **KICK_ENV).returncode == 0
    path = box.fake / "switching-calls"
    _until(lambda: path.exists() and path.read_text(encoding="utf-8").splitlines() == ["down switching", "up switching"],
           f"the switch did not say it was under way: {path.read_text(encoding='utf-8') if path.exists() else ''}")
    _until(lambda: (box.notice() or {}).get("tier") == "full", f"no notice of the full image: {box.notice()}")
    # the notice is written before the finally of the switch takes .tools-switching away: wait for the end, do not read it once
    switching = box.runtime / ".tools-switching"
    _until(lambda: not tier.exists() and not switching.exists(),
           f"the switch is over and still says it is under way: tier={tier.exists()} switching={switching.exists()}")


def _register_function() -> str:
    text = WRAPPER.read_text(encoding="utf-8")
    return re.search(r"^function Register-JhtRunningCommand \{\n.*?^\}\n", text, re.S | re.M).group(0)


def _running_command(box, tmp_path, command, *arguments):
    """A process that says it runs `jht <command> <arguments>` the way the wrapper does (its own Register-JhtRunningCommand)."""
    script = tmp_path / f"running-{command}.ps1"
    words = ", ".join("'" + word + "'" for word in arguments)
    script.write_text(_register_function() + f"\n$RuntimeDir = '{box.runtime}'\nRegister-JhtRunningCommand '{command}' @({words})\n"
                      # long enough for the checks after it: on a loaded runner a Windows PowerShell 5.1 harness takes tens of
                      # seconds to start, and a command that ended before the check is rightly not seen (the test kills it)
                      "Start-Sleep -Seconds 300\n", encoding="utf-8")
    process = subprocess.Popen([*powershell_argv(), "-File", str(script)])
    marker = box.runtime / ".commands" / str(process.pid)
    _until(lambda: marker.exists(), f"`jht {command}` never said it was running", rounds=150)
    return process


def test_the_chat_of_the_onboarding_does_not_hold_the_switch_and_an_up_does(box, tmp_path):
    """Giro Linux: `jht team chat assistente`, the REPL of the onboarding the person keeps open, held the switch for its whole half
    hour. It reads and talks: the switch does not wait for it. A command that changes the runtime still holds it, on Windows
    PowerShell 5.1 too, where the command line of another process cannot be read (no Get-Process .CommandLine, Win32_Process
    refused to a standard user over ssh): every jht command says it is running in a file of the runtime folder."""
    words = ("if (Test-ToolsOtherWrapperRunning) { [Console]::Out.WriteLine('OTHER') } "
             "else { [Console]::Out.WriteLine('NONE') }")
    chat = _running_command(box, tmp_path, "team", "chat", "assistente")
    try:
        assert box.run(words).stdout.strip() == "NONE"
        up = _running_command(box, tmp_path, "up")
        try:
            assert box.run(words).stdout.strip() == "OTHER"
        finally:
            up.kill()
            up.wait(timeout=20)
        assert box.run(words).stdout.strip() == "NONE"                      # the up is over
        assert not (box.runtime / ".commands" / str(up.pid)).exists()       # and its file is taken away
    finally:
        chat.kill()
        chat.wait(timeout=20)


def test_a_file_of_another_process_with_the_same_pid_says_nothing(box, tmp_path):
    """A PID can come back for another process: the file says the start of the one that wrote it."""
    folder = box.runtime / ".commands"
    folder.mkdir()
    other = subprocess.Popen([*powershell_argv(), "-Command", "Start-Sleep -Seconds 30"])
    try:
        (folder / str(other.pid)).write_text(f"{other.pid} 1 up \n", encoding="utf-8")   # a start that is not this process's
        (folder / "notapid").write_text("1 1 up\n", encoding="utf-8")
        (folder / "2147483648").write_text("2147483648 1 up\n", encoding="utf-8")   # past [int] (sorts before most PIDs): one file, not the folder
        done = box.run("if (Test-ToolsRegisteredCommandRunning) { [Console]::Out.WriteLine('OTHER') } "
                       "else { [Console]::Out.WriteLine('NONE') }")
        assert done.stdout.strip() == "NONE", done.stdout + done.stderr
        up = _running_command(box, tmp_path, "up")              # files that cannot be believed do not hide a real `up`
        try:
            seen = box.run("if (Test-ToolsRegisteredCommandRunning) { [Console]::Out.WriteLine('OTHER') } "
                           "else { [Console]::Out.WriteLine('NONE') }")
            assert seen.stdout.strip() == "OTHER", seen.stdout + seen.stderr
        finally:
            up.kill()
            up.wait(timeout=20)
    finally:
        other.kill()
        other.wait(timeout=20)


def test_every_jht_command_says_it_is_running_before_it_does_anything(box):
    text = WRAPPER.read_text(encoding="utf-8")
    dispatch = text[text.index("[string[]]$Rest = "):text.index("\nswitch ($Sub) {")]
    assert "Register-JhtRunningCommand $Sub $Rest" in dispatch
    secret = box.run(_register_function() + "\nRegister-JhtRunningCommand 'setup' @('--api-key=sk-fake-123')\n"
                     "[Console]::Out.WriteLine([IO.File]::ReadAllText((Join-Path (Join-Path $RuntimeDir '.commands') ([string]$PID))))")
    assert "sk-fake" not in secret.stdout and secret.stdout.split()[2:] == ["setup", "-"], secret.stdout + secret.stderr
    done = box.run(_register_function() + "\nRegister-JhtRunningCommand 'config' @('set', 'a b')\n"
                   "[Console]::Out.WriteLine([IO.File]::ReadAllText((Join-Path (Join-Path $RuntimeDir '.commands') ([string]$PID))))")
    fields = done.stdout.strip().split(" ")
    assert len(fields) == 4 and fields[2:] == ["config", "set"], done.stdout + done.stderr


@pytest.mark.parametrize("line,holds", [
    ('"C:\\x\\pwsh.exe" -NoProfile -File "{w}" setup', True),
    ("pwsh -File {w} up", True), ("pwsh -File {w} down", True), ("pwsh -File {w} upgrade --json", True),
    ("pwsh -File {w} uninstall", True), ("pwsh -File {w} reset", True), ("pwsh -File {w} restart", True),
    ("pwsh -File {w} config set x", True), ("pwsh -File {w} providers use glm", True), ("pwsh -File {w} providers harness pi", True),
    ("pwsh -File {w} integration add telegram", True), ("pwsh -File {w} integration remove telegram", True),
    ("pwsh -File {w} tools pull", True), ("pwsh -File {w} tools switch", True),
    ('pwsh -File "{w}" team chat assistente', False), ("pwsh -File {w} logs", False), ("pwsh -File {w} status", False),
    ("pwsh -File {w} doctor", False), ("pwsh -File {w} help", False), ("pwsh -File {w}", False),
    ("pwsh -File {w} config get x", False), ("pwsh -File {w} providers list", False), ("pwsh -File {w} integration status", False),
    ("pwsh -File {w} tools pull-job 2026 auto", False), ("pwsh -File {w} tools status --json", False), ("pwsh -File {w} SETUP", False),
    ("pwsh -File C:\\other\\script.ps1 up", False),
])
def test_only_a_command_that_changes_the_runtime_holds_the_switch(box, line, holds):
    wrapper = "C:\\Users\\a b\\jht\\jht-wrapper.ps1"
    case = line.replace("{w}", wrapper).replace("'", "''")
    body = (f"$w = @(Get-ToolsWrapperWords '{case}' '{wrapper}'); $sub = ''; if ($w.Count -gt 1) {{ $sub = $w[1] }}\n"
            "if ($w.Count -gt 0 -and (Test-ToolsCommandChangesRuntime $w[0] $sub)) { [Console]::Out.WriteLine('HOLDS') } "
            "else { [Console]::Out.WriteLine('FREE') }")
    done = box.run(body)
    assert done.stdout.strip() == ("HOLDS" if holds else "FREE"), (line, done.stdout + done.stderr)


def _chat_end_function() -> str:
    text = WRAPPER.read_text(encoding="utf-8")
    match = re.search(r"^function Test-JhtTeamChatEndedBySwitch \{\n.*?^\}\n", text, re.S | re.M)
    assert match, "Test-JhtTeamChatEndedBySwitch"
    return match.group(0)


def test_the_chat_says_why_it_ended_only_while_a_switch_runs(box, tmp_path):
    marker = box.runtime / ".tools-switching"
    body = (_chat_end_function() + "\nif (Test-JhtTeamChatEndedBySwitch) { [Console]::Out.WriteLine('SWITCH') } "
            "else { [Console]::Out.WriteLine('NO') }")

    def said():
        return box.run(body).stdout.strip()

    assert said() == "NO"
    job = subprocess.Popen([*powershell_argv(), "-Command", "Start-Sleep -Seconds 60"])
    try:
        marker.write_text(f"{job.pid}\n", encoding="utf-8")
        assert said() == "SWITCH"
        marker.write_text("not a pid\n", encoding="utf-8")
        assert said() == "NO"
    finally:
        job.kill()
        job.wait(timeout=20)
    marker.write_text(f"{job.pid}\n", encoding="utf-8")
    assert said() == "NO"                                                   # an old file of a job that is gone


def test_a_command_that_starts_the_team_waits_for_the_switch_to_end(box):
    text = WRAPPER.read_text(encoding="utf-8")
    ensure = text[text.index("function Ensure-Up {\n"):]
    assert ensure.split("\n")[1].strip() == "Wait-JhtToolsSwitch", "first, before Test-ContainerUp and compose up"
    wait = re.search(r"^function Wait-JhtToolsSwitch \{\n.*?^\}\n", text, re.S | re.M).group(0)
    marker = box.runtime / ".tools-switching"
    body = ("function Write-Info { param([string]$Msg) [Console]::Error.WriteLine($Msg) }\n"
            "function Get-JhtText { param([string]$Key) return $Key }\n"
            + _chat_end_function() + wait + "\n$t = [Diagnostics.Stopwatch]::StartNew(); Wait-JhtToolsSwitch\n"
            "[Console]::Out.WriteLine('STARTS-NOW ' + [int]$t.Elapsed.TotalSeconds)")
    done = box.run(body)
    assert done.stdout.split()[0] == "STARTS-NOW" and "tools.switch_wait" not in done.stderr
    job = subprocess.Popen([*powershell_argv(), "-Command", "Start-Sleep -Seconds 60"])
    try:
        marker.write_text(f"{job.pid}\n", encoding="utf-8")
        capped = box.run(body, JHT_TOOLS_SWITCH_WAIT_MAX="4")
        assert capped.stdout.split()[0] == "STARTS-NOW" and int(capped.stdout.split()[1]) >= 3, capped.stdout
        assert "tools.switch_wait" in capped.stderr
    finally:
        job.kill()
        job.wait(timeout=20)


def test_jht_team_chat_comes_back_by_itself_when_the_switch_ended_it():
    text = WRAPPER.read_text(encoding="utf-8")
    arm = text[text.index("\n  default {\n    Require-ComposeFile"):]
    arm = arm[:arm.index("\n    break\n")]
    assert re.search(r"\$code = \$LASTEXITCODE\n\s+\}\n(?:\s*#.*\n)?\s+if \(\$Sub -ceq 'team' -and \$Rest\.Count -gt 0 -and \$Rest\[0\] -ceq 'chat' "
                     r"-and \(Test-JhtTeamChatEndedBySwitch\)\) \{\n\s+Complete-JhtTeamChatErrors -Drop\n\s+Invoke-JhtTeamChatThroughSwitch \$Rest\n"
                     r"\s+exit \$script:JhtTeamChatCode\n\s+\}\n(?:\s*#.*\n)?(?:\s+if \(\$Sub -ceq 'team' .*Test-JhtTeamChatEngineGone \$code\)\) \{\n"
                     r"\s+Complete-JhtTeamChatErrors -Drop\n\s+Invoke-JhtTeamChatThroughUpdate \$Rest\n\s+exit \$script:JhtTeamChatCode\n\s+\}\n)?"
                     r"\s+Complete-JhtTeamChatErrors\n", arm)
    assert "Invoke-JhtTeamChatThroughUpdate $Rest" in arm and "Test-JhtTeamChatEngineGone $code" in arm
    assert "$code = Invoke-JhtTeamChatOnConsole $hostFlags" in arm
    # a chat that comes back after an update or a switch tells the container side, which asks again the question left unanswered
    assert "$hostFlags += @('-e', 'JHT_TEAM_CHAT_RESUMED=1')" in arm
    assert arm.index("JHT_TEAM_CHAT_RESUMED=1") < arm.index("Invoke-JhtTeamChatOnConsole $hostFlags")
    assert "exit $code" in arm
    body = text[text.index("function Invoke-JhtTeamChatThroughSwitch {"):]
    body = body[:body.index("\n}\n")]
    # it waits for the switch and starts a fresh wrapper, told it resumes: it never starts the container itself
    for needed in ("Wait-JhtToolsSwitch -Quiet", "'tools.chat_reconnecting'", "'tools.chat_switched'",
                   "$env:JHT_TEAM_CHAT_RESUME = [string]($round + 1)", "-File $WrapperPath 'team' @ChatArgs"):
        assert needed in body, needed
    assert "Ensure-Up" not in body and "docker" not in body
    resume = text[text.index("function Invoke-JhtTeamChatResume {"):]
    resume = resume[:resume.index("\n}\n")]
    for needed in ("Test-JhtTeamChatContainerBack", "Test-JhtTeamChatAgentBack $Agent", "'tools.chat_resumed'", "'tools.chat_switched'"):
        assert needed in resume, needed
    assert "Ensure-Up" not in resume
    assert ("if ($Sub -ceq 'team' -and $Rest.Count -gt 1 -and $Rest[0] -ceq 'chat' -and $env:JHT_TEAM_CHAT_RESUME) "
            "{ Invoke-JhtTeamChatResume $Rest[1] }\n    else { Ensure-Up }") in arm.replace("\r\n", "\n") or \
           ("{ Invoke-JhtTeamChatResume $Rest[1] }" in text and "    else { Ensure-Up }" in text)


def _console_chat_functions() -> str:
    text = WRAPPER.read_text(encoding="utf-8").replace("\r\n", "\n")
    return "".join(re.search(rf"^function {name} \{{\n.*?^\}}\n", text, re.S | re.M).group(0)
                   for name in ("Get-JhtTerminalEnv", "Invoke-JhtTeamChatOnConsole", "Complete-JhtTeamChatErrors")) + "\n$env:JHT_UNICODE = '0'; $JhtTerminalEnv = @(Get-JhtTerminalEnv)\n"


def _console_chat(box, flags: str = "'-it'", rest: str = "'chat', 'assistente'", drop: bool = False):
    body = (_console_chat_functions()
            + f"\n$ExecFlags = @({flags}); $Container = 'jht'; $NodeEntry = '/app/cli/bin/jht.js'; $Sub = 'team'; $Rest = @({rest})\n"
            "$code = Invoke-JhtTeamChatOnConsole @('-e', 'JHT_HOST_TYPE=windows')\n"
            "[Console]::Out.WriteLine('CODE ' + $(if ($null -eq $code) { 'none' } else { [string]$code }))\n"
            "$file = $script:JhtTeamChatErrFile\n"
            + ("Complete-JhtTeamChatErrors -Drop\n" if drop else "Complete-JhtTeamChatErrors\n")
            + "[Console]::Out.WriteLine('LEFT ' + [string]($file -and (Test-Path -LiteralPath $file)))\n")
    return box.run(body)


def test_a_chat_the_switch_ended_does_not_show_the_engine_line_and_any_other_end_does(box):
    """Giro Windows of the build6: the switch removed the container under `jht team chat`, and Podman's own line
    «Error: no container with name or ID "jht" found» reached the person's chat next to the line that says why it stops."""
    (box.fake / "exec-gone").touch()
    dropped = _console_chat(box, drop=True)
    assert "REPL-LINE" in dropped.stdout and "CODE 125" in dropped.stdout, dropped.stdout + dropped.stderr
    assert "no container" not in dropped.stderr and "no container" not in dropped.stdout
    assert "LEFT False" in dropped.stdout                                   # the file is taken away
    assert (box.fake / "exec-args").read_text(encoding="utf-8").split() == [
        "exec", "-it", "-e", "JHT_TERMINAL_PLATFORM=win32", "-e", "JHT_UNICODE=0", "-e", "JHT_HOST_TYPE=windows", "jht", "node", "/app/cli/bin/jht.js", "team", "chat", "assistente"]
    shown = _console_chat(box)
    assert 'Error: no container with name or ID "jht" found' in shown.stderr, shown.stdout + shown.stderr
    assert "CODE 125" in shown.stdout and "LEFT False" in shown.stdout


@pytest.mark.parametrize("flags,rest", [("'-i'", "'chat', 'assistente'"), ("'-it'", "'chat', 'a b'")])
def test_a_chat_not_on_a_console_or_with_a_word_a_command_line_cannot_carry_runs_as_before(box, flags, rest):
    done = _console_chat(box, flags, rest)
    assert "CODE none" in done.stdout and not (box.fake / "exec-args").exists(), done.stdout + done.stderr


def test_the_chat_waits_for_the_agent_of_its_own_name(box):
    text = WRAPPER.read_text(encoding="utf-8")
    fn = re.search(r"^function Test-JhtTeamChatAgentBack \{\n.*?^\}\n", text, re.S | re.M).group(0)
    body = (fn + "\n$Container = 'jht'\n$r = Test-JhtTeamChatAgentBack 'scout:2'\n[Console]::Out.WriteLine([string]$r)\n")
    done = box.run(body, JHT_TOOLS_CHAT_RECONNECT_MAX="0")
    assert done.stdout.strip() == "True", done.stdout + done.stderr   # the fake docker says yes to everything


@pytest.mark.parametrize("ours_after,expected", [(3, "True"), (99, "False")])
def test_the_chat_waits_for_the_container_the_switch_has_just_started(box, ours_after, expected):
    """Giro Linux build11, the same in this wrapper: the full container was not ours yet for a second, and the chat said «it
    comes back by itself» and at once «this chat has closed». The container is waited for, within the same tetto as the agent."""
    text = WRAPPER.read_text(encoding="utf-8").replace("\r\n", "\n")
    fn = re.search(r"^function Test-JhtTeamChatContainerBack \{\n.*?^\}\n", text, re.S | re.M).group(0)
    body = (f"$script:tries = 0\nfunction Test-ContainerUp {{ $script:tries++; return ($script:tries -ge {ours_after}) }}\n"
            + fn + "\n$r = Test-JhtTeamChatContainerBack\n[Console]::Out.WriteLine([string]$r + ' ' + [string]$script:tries)\n")
    done = box.run(body, JHT_TOOLS_CHAT_RECONNECT_MAX="4")
    word, tries = done.stdout.split()
    assert word == expected, done.stdout + done.stderr
    assert int(tries) == 3                                                  # 4 s of tetto: three looks, two seconds apart


@pytest.mark.parametrize("after,back,said", [("update", "$true", "tools.chat_update_resumed"), ("update", "$false", "tools.chat_update_closed"),
                                              ("switch", "$true", "tools.chat_resumed"), ("switch", "$false", "tools.chat_switched")])
def test_the_chat_back_after_an_update_says_the_update_not_the_full_tools(box, after, back, said):
    """Retest Windows build13: after the restart of the machine the chat came back with «the team has moved onto the full tools»,
    the sentence of the switch. The fresh wrapper is told why it resumes (JHT_TEAM_CHAT_RESUME_AFTER) and says that."""
    text = WRAPPER.read_text(encoding="utf-8").replace("\r\n", "\n")
    fn = re.search(r"^function Invoke-JhtTeamChatResume \{\n.*?^\}\n", text, re.S | re.M).group(0)
    body = ("function Get-JhtText { param($Key) return $Key }\nfunction Write-Info { param($T) [Console]::Out.WriteLine('SAID ' + $T) }\n"
            f"function Test-JhtTeamChatContainerBack {{ return {back} }}\nfunction Test-JhtTeamChatAgentBack {{ param($A) return $true }}\n"
            + fn + "\nInvoke-JhtTeamChatResume assistente\n")
    done = box.run(body, JHT_TEAM_CHAT_RESUME_AFTER=after)
    assert [line for line in done.stdout.splitlines() if line.startswith("SAID ")] == [f"SAID {said}"], done.stdout + done.stderr


def test_the_wrapper_tells_the_fresh_one_why_the_chat_resumes():
    text = WRAPPER.read_text(encoding="utf-8").replace("\r\n", "\n")
    for name, why in (("Invoke-JhtTeamChatThroughUpdate", "update"), ("Invoke-JhtTeamChatThroughSwitch", "switch")):
        body = text[text.index(f"function {name} {{"):]
        body = body[:body.index("\n}\n")]
        assert body.index(f"$env:JHT_TEAM_CHAT_RESUME_AFTER = '{why}'") < body.index("-File $WrapperPath 'team' @ChatArgs"), name


def test_the_switch_goes_at_ready_flag_without_waiting_for_the_end_of_the_onboarding(box):
    """JHT-T362: the switch goes at ready.flag, without onboarding-done.flag; the Capitano waits for it on the core image."""
    tier = box.tier()
    (box.fake / "full-present").write_text("", encoding="utf-8")
    (box.home / "profile" / "ready.flag").write_text("2026-11-15T21:10:19Z\n", encoding="utf-8")
    assert box.run("exit (Invoke-ToolsKick)", **{**KICK_ENV, "JHT_TOOLS_ONBOARDING_MAX": "1800"}).returncode == 0
    _until(lambda: not tier.exists() and _calls(box) == ["down", "up"], f"no switch at ready.flag: {_calls(box)}")


def test_the_windows_host_no_longer_waits_for_the_end_of_the_onboarding():
    text = (ROOT / "scripts" / "jht-tools.ps1").read_text(encoding="utf-8")
    assert "onboarding-done.flag" not in text and "JHT_TOOLS_ONBOARDING_MAX" not in text


def test_a_team_the_person_stopped_stays_stopped_only_the_tier_goes(box):
    tier = box.tier()
    (box.fake / "full-present").write_text("", encoding="utf-8")
    (box.fake / "team-stopped").write_text("", encoding="utf-8")
    (box.home / "profile" / "ready.flag").write_text("2026-11-14T21:00:00Z\n", encoding="utf-8")
    assert box.run("exit (Invoke-ToolsKick)", **KICK_ENV).returncode == 0
    _until(lambda: (box.notice() or {}).get("tier") == "full", f"no notice of the full image: {box.notice()}")
    assert not tier.exists() and _calls(box) == []


def test_a_switch_that_still_fails_is_said_until_an_up_goes_well(box):
    box.tier()
    (box.fake / "full-present").write_text("", encoding="utf-8")
    (box.fake / "up-fails").write_text("", encoding="utf-8")
    (box.home / "profile" / "ready.flag").write_text("2026-11-14T21:00:00Z\n", encoding="utf-8")
    assert box.run("exit (Invoke-ToolsKick)", **KICK_ENV).returncode == 0
    box.wait_for("failed")
    assert box.notice()["reason"] == "switch_failed"
    _until(lambda: person(box) == "switch_failed", "the failed switch is not said")
    assert box.run("exit (Invoke-ToolsKick)", **KICK_ENV).returncode == 0          # the up of the person went well
    assert person(box) == ""


def test_a_failed_pull_is_said_and_the_next_kick_tries_again(box):
    box.tier()
    (box.fake / "pull-fails").write_text("", encoding="utf-8")
    assert box.run("exit (Invoke-ToolsKick)", **KICK_ENV).returncode == 0
    box.wait_for("failed")
    _until(lambda: person(box) == "failed", "the failed pull is not said")
    (box.fake / "pull-fails").unlink()
    assert box.run("exit (Invoke-ToolsKick)", **KICK_ENV).returncode == 0
    box.wait_for("ready")


def test_jht_up_setup_and_status_keep_the_tools_moving_and_say_where_they_stand():
    text = WRAPPER.read_text(encoding="utf-8")
    up = text[text.index("{ $_ -in @('up', 'start-container') } {"):text.index("{ $_ -in @('down', 'stop-container') } {")]
    setup = text[text.index("\n  'setup' {"):text.index("\n  'download' {")]
    status = text[text.index("\n  'status' {"):text.index("\n  'shell' {")]
    assert "Write-JhtToolsNotice -Kick" in up and "Write-JhtToolsNotice -Kick" in setup
    assert "Write-JhtToolsNotice" in status and "-Kick" not in status
    body = text[text.index("function Write-JhtToolsNotice {"):]
    body = body[:body.index("\n}\n")]
    assert "catch { }" in body and "Invoke-ToolsKick" in body and "Get-ToolsPersonState" in body


# --- the setup holds the switch as long as it runs (a Mac round, a VPS round: the wizard of an update died with 137) -----------------

def test_a_setup_holds_the_switch_past_the_cap_of_the_other_commands(box, tmp_path):
    tier = box.tier()
    (box.fake / "full-present").write_text("", encoding="utf-8")
    (box.home / "profile" / "ready.flag").write_text("2026-11-14T21:00:00Z\n", encoding="utf-8")
    setup = _running_command(box, tmp_path, "setup")
    try:
        assert box.run("exit (Invoke-ToolsKick)", **{**KICK_ENV, "JHT_TOOLS_QUIET_MAX": "2"}).returncode == 0
        time.sleep(8)
        assert tier.exists() and _calls(box) == [], "the setup was cut at the cap of the other commands"
    finally:
        setup.kill()
        setup.wait(timeout=20)
    _until(lambda: not tier.exists() and _calls(box) == ["down", "up"], f"no switch after the setup: {_calls(box)}")


# --- room on the disk before the pull, and the old images of JHT (giro Mac m21: from 10 to 2 GiB free) ---------------------

GIB = 1024 ** 3


def _disk(box, free_gib=None, running="sha256:coreid", freed_gib=0):
    if free_gib is not None:
        (box.fake / "free").write_text(str(int(free_gib * GIB)), encoding="utf-8")
    (box.fake / "running").write_text(running, encoding="utf-8")
    (box.fake / "freed").write_text(str(int(freed_gib * GIB)), encoding="utf-8")


def _prunes(box):
    path = box.fake / "prune"
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def _with_fakes(body: str) -> str:
    return ". $env:T_CLEAN_FAKES\n" + body


PULL_ONLY_ENV = {**KICK_ENV, "JHT_TOOLS_WAIT_MAX": "2"}


def test_with_no_room_nothing_is_pulled_and_the_person_is_told(box):
    box.tier()
    _disk(box, free_gib=3, freed_gib=1)
    done = box.run(_with_fakes("exit (Invoke-ToolsKick)"), **PULL_ONLY_ENV)
    assert done.returncode == 0 and _lines(done) == [], done.stdout + done.stderr
    assert not (box.fake / "pulls").exists(), "pulled on a full disk"
    assert not (box.runtime / ".tools-pull.lock").exists()
    assert box.notice()["state"] == "failed" and box.notice()["reason"] == "disk_low"
    assert _prunes(box) == ["coreid coreid json=True"]
    assert box.run(_with_fakes("[Console]::Out.WriteLine((Get-ToolsPersonState))")).stdout.strip() == "disk_low"
    _disk(box, free_gib=30)
    assert box.run(_with_fakes("exit (Invoke-ToolsKick)"), **PULL_ONLY_ENV).returncode == 0
    box.wait_for("ready")


def test_short_of_room_the_old_images_go_first_and_what_they_free_counts(box):
    box.tier()
    _disk(box, free_gib=8, freed_gib=4)
    assert box.run(_with_fakes("exit (Invoke-ToolsKick)"), **PULL_ONLY_ENV).returncode == 0
    box.wait_for("ready")
    assert (box.fake / "pulls").exists() and _prunes(box) == ["coreid coreid json=True"]


def test_the_room_asked_for_can_be_changed_and_space_that_cannot_be_measured_refuses_nothing(box):
    box.tier()
    _disk(box, free_gib=3)
    say = "if (Test-ToolsDiskRoom) { [Console]::Out.WriteLine('room') } else { [Console]::Out.WriteLine('short') }"
    assert box.run(_with_fakes(say), JHT_TOOLS_PULL_MIN_FREE_GIB="2").stdout.strip() == "room"
    assert box.run(_with_fakes(say)).stdout.strip() == "short"
    (box.fake / "free").unlink()
    assert box.run(_with_fakes(say)).stdout.strip() == "room"


@pytest.mark.parametrize("case", ["other-image", "upgrade-lock", "upgrade-journal", "no-container"])
def test_the_old_images_are_left_alone_when_the_container_is_not_on_this_version_or_an_upgrade_runs(box, case):
    _disk(box, free_gib=3, running="sha256:someoldid" if case == "other-image" else "sha256:coreid")
    if case == "upgrade-lock":
        (box.runtime / ".upgrade.lock").mkdir()
    if case == "upgrade-journal":
        (box.runtime / ".upgrade-journal").write_text("x\n", encoding="utf-8")
    if case == "no-container":
        (box.fake / "running").write_text("", encoding="utf-8")
    assert box.run(_with_fakes("$null = Remove-ToolsOldImages")).returncode == 0
    assert _prunes(box) == []


def test_after_a_switch_that_went_well_the_old_images_go_keeping_this_versions_core(box):
    tier = box.tier()
    (box.fake / "full-present").write_text("", encoding="utf-8")
    (box.home / "profile" / "ready.flag").write_text("2026-11-14T21:00:00Z\n", encoding="utf-8")
    _disk(box, free_gib=30, running="sha256:fullid")
    assert box.run("exit (Invoke-ToolsKick)", **KICK_ENV).returncode == 0
    _until(lambda: not tier.exists() and _prunes(box) == ["fullid coreid json=True"], f"no cleaning after the switch: {_prunes(box)}")


def test_the_quiet_cleaning_keeps_the_line_of_the_space_for_the_person(box):
    (box.fake / "full-present").write_text("", encoding="utf-8")
    _disk(box, free_gib=30, running="sha256:fullid")
    (box.fake / "note").write_text("not_returned 16", encoding="utf-8")
    assert box.run(_with_fakes("$null = Remove-ToolsOldImages")).returncode == 0
    assert _prunes(box) == ["fullid coreid json=True"]
    assert (box.runtime / ".machine-space-note").read_text(encoding="utf-8") == "not_returned 16\n"


def test_a_cleaning_with_no_line_or_with_a_strange_one_keeps_nothing(box):
    (box.fake / "full-present").write_text("", encoding="utf-8")
    _disk(box, free_gib=30, running="sha256:fullid")
    assert box.run(_with_fakes("$null = Remove-ToolsOldImages")).returncode == 0
    (box.fake / "note").write_text("not_returned 16; x", encoding="utf-8")
    assert box.run(_with_fakes("$null = Remove-ToolsOldImages")).returncode == 0
    assert _prunes(box) == ["fullid coreid json=True"] * 2
    assert not (box.runtime / ".machine-space-note").exists()


def test_after_the_switch_of_the_job_the_line_of_the_space_waits_for_the_person(box):
    tier = box.tier()
    (box.fake / "full-present").write_text("", encoding="utf-8")
    (box.home / "profile" / "ready.flag").write_text("2026-11-14T21:00:00Z\n", encoding="utf-8")
    _disk(box, free_gib=30, running="sha256:fullid")
    (box.fake / "note").write_text("back_on_stop 4", encoding="utf-8")
    assert box.run("exit (Invoke-ToolsKick)", **KICK_ENV).returncode == 0
    note = box.runtime / ".machine-space-note"
    _until(lambda: not tier.exists() and note.exists(), f"no note after the switch: {_prunes(box)}")
    assert note.read_text(encoding="utf-8") == "back_on_stop 4\n"


def test_tools_tidy_with_the_full_image_in_place_cleans_aloud_and_drops_an_old_note(box):
    (box.fake / "full-present").write_text("", encoding="utf-8")
    _disk(box, free_gib=30, running="sha256:fullid")
    (box.fake / "note").write_text("not_returned 16", encoding="utf-8")
    (box.runtime / ".machine-space-note").write_text("not_returned 12\n", encoding="utf-8")
    # the wrapper starts with $script:UpgradeJson = $false (a person reads the notes): the cleaning must leave it so
    done = box.run(_with_fakes("$script:UpgradeJson = $false\nexit (Invoke-ToolsCommand @('tidy'))"))
    assert done.returncode == 0, done.stdout + done.stderr
    assert _prunes(box) == ["fullid coreid json=False"], "the installer's cleaning is said to the person"
    assert not (box.runtime / ".machine-space-note").exists(), "the line said now is not said again later"


def test_tools_tidy_waits_for_the_switch_while_the_core_tier_is_there(box):
    box.tier()
    _disk(box, free_gib=30, running="sha256:coreid")
    done = box.run(_with_fakes("exit (Invoke-ToolsCommand @('tidy'))"))
    assert done.returncode == 0 and _prunes(box) == []


def test_tools_tidy_never_fails_even_when_the_container_is_not_on_this_version(box):
    _disk(box, free_gib=30, running="sha256:someoldid")
    assert box.run(_with_fakes("exit (Invoke-ToolsCommand @('tidy'))")).returncode == 0
    assert _prunes(box) == []


def test_jht_up_setup_and_status_say_the_disk_is_short():
    text = WRAPPER.read_text(encoding="utf-8")
    body = text[text.index("function Write-JhtToolsNotice {"):]
    body = body[:body.index("\n}\n")]
    assert "'disk_low'      { Write-Warn (Get-JhtToolsDiskLowText) }" in body
    status = text[text.index("function Write-JhtToolsStatus {"):]
    status = status[:status.index("\n}\n")]
    assert "if ($state -ceq 'disk_low') { [Console]::Out.WriteLine((Get-JhtToolsDiskLowText)); return }" in status
    assert "(Format-JhtText 'tools.disk_low' (Get-DiskGibText (Get-ToolsPullNeedKib)) (Get-DiskGibText $free))" in text


# ── the engine goes away under the chat (an update restarts the Podman machine) ──────────────────────────────

def _engine_gone_check(box, marker: str | None):
    text = WRAPPER.read_text(encoding="utf-8").replace("\r\n", "\n")
    gone = re.search(r"^function Test-JhtTeamChatEngineGone \{\n.*?^\}\n", text, re.S | re.M).group(0)
    if marker:
        (box.fake / marker).touch()
    body = (_console_chat_functions() + gone
            + "\n$ExecFlags = @('-it'); $Container = 'jht'; $NodeEntry = '/app/cli/bin/jht.js'; $Sub = 'team'; $Rest = @('chat', 'assistente')\n"
            "$code = Invoke-JhtTeamChatOnConsole @('-e', 'JHT_HOST_TYPE=windows')\n"
            "[Console]::Out.WriteLine('GONE ' + [string](Test-JhtTeamChatEngineGone $code))\n"
            "Complete-JhtTeamChatErrors -Drop\n")
    return box.run(body)


def test_the_raw_line_of_an_engine_that_went_away_is_told_apart_from_any_other_end(box):
    """Windows, build 9 to 10: the installer restarts the Podman machine and the chat died with
    «Error: Get "http://d/v6.0.2/libpod/exec/…/json": EOF»; the chat now says it is updating and comes back."""
    assert "GONE True" in _engine_gone_check(box, "exec-engine-gone").stdout
    (box.fake / "exec-engine-gone").unlink()
    # build 13: the container created again under the chat, «Error: retrieving exec session … no such container»
    assert "GONE True" in _engine_gone_check(box, "exec-session-gone").stdout
    (box.fake / "exec-session-gone").unlink()
    assert "GONE False" in _engine_gone_check(box, "exec-gone").stdout          # the switch's line has its own path
    (box.fake / "exec-gone").unlink()
    assert "GONE False" in _engine_gone_check(box, None).stdout                 # a chat that ended well


def test_the_chat_the_engine_ended_waits_for_the_engine_and_starts_a_fresh_wrapper_never_a_container():
    text = WRAPPER.read_text(encoding="utf-8")
    body = text[text.index("function Invoke-JhtTeamChatThroughUpdate {"):]
    body = body[:body.index("\n}\n")]
    for needed in ("(Test-DockerReachable) -and (Test-ContainerUp)", "'tools.chat_updating'", "'tools.chat_update_closed'",
                   "JHT_CHAT_UPDATE_WAIT_MAX", "$env:JHT_TEAM_CHAT_RESUME = [string]($round + 1)", "-File $WrapperPath 'team' @ChatArgs"):
        assert needed in body, needed
    assert "Ensure-Up" not in body
    assert "$round -ge 3" in body
