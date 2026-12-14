"""Host-side reset of the broker's persistent Compose volumes.

The CLI owns the existing reset preview and confirmation.  It returns the
private exit code 20 only after a confirmed reset; the wrappers then stop the
Compose project and remove by their Compose labels the volumes of the mail, the
portals and Telegram, and those with the files in transit.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from wrapper_texts import say_functions


ROOT = Path(__file__).resolve().parents[1]
SHELL_WRAPPER = ROOT / "scripts" / "jht-wrapper.sh"
from wrapper_ps_texts import say_functions as ps_say_functions  # noqa: E402

POWERSHELL_WRAPPER = ROOT / "scripts" / "jht-wrapper.ps1"
RESET_COMMAND = ROOT / "cli" / "src" / "commands" / "reset.js"
BROKER = ("jht-secrets", "jht-broker-state", "jht-broker-sock")
VOLUMES = (*BROKER, "jht-telegram-secrets", "jht-telegram-state", "jht-telegram-inbox", "jht-media-in", "jht-media-out")
SCOPES = ("config", "creds", "full")
OTHER = "other_jht-telegram-secrets"
SHELL_LIST = re.search(r"^BROKER_VOLUME_NAMES=.*$", SHELL_WRAPPER.read_text(encoding="utf-8"), re.M).group(0)
POWERSHELL_LIST = re.search(r"^\$BrokerVolumeNames = .*$", POWERSHELL_WRAPPER.read_text(encoding="utf-8"), re.M).group(0)


def make_volumes(tmp_path: Path, runtime: str, present: tuple[str, ...]) -> Path:
    """The volumes the engine has, one name per line: those of this project, and one of another project."""
    project = "jht" if runtime == "podman" else "host-runtime"
    listed = tmp_path / "volumes.txt"
    listed.write_text("".join(f"{project}_{logical}\n" for logical in present) + OTHER + "\n", encoding="utf-8")
    return listed


def left(tmp_path: Path) -> list[str]:
    return (tmp_path / "volumes.txt").read_text(encoding="utf-8-sig").split()


def shell_functions(*names: str) -> str:
    source = SHELL_WRAPPER.read_text(encoding="utf-8")
    functions = []
    for name in names:
        match = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", source, re.S | re.M)
        assert match, name
        functions.append(match.group(0))
    return "\n".join(functions)


def run_shell_reset(
    tmp_path: Path,
    *,
    runtime: str,
    broker_running: bool,
    reset_code: int = 20,
    volume_rm_code: int = 0,
    scope: str = "creds",
    present: tuple[str, ...] = VOLUMES,
    stays: str = "",
) -> tuple[subprocess.CompletedProcess[str], Path, Path]:
    runtime_dir = tmp_path / "runtime"
    runtime_dir.mkdir()
    compose_file = runtime_dir / "docker-compose.yml"
    compose_file.write_text("services:\n  jht:\n  jht-broker:\n", encoding="utf-8")
    marker = runtime_dir / ".broker-legacy-migrated"
    marker.write_text("done\n", encoding="utf-8")
    log = tmp_path / "calls.log"
    listed = make_volumes(tmp_path, runtime, present)
    # The wrapper's own shell options, and the call written as the wrapper writes it: a bare `reset_command`. Without them
    # the test cannot see what `set -e` does to an exit 20 (the wrapper ended there, the mail password still in its volume).
    options = re.search(r"^set -\w+(?: pipefail)?$", SHELL_WRAPPER.read_text(encoding="utf-8"), re.M)
    assert options and "e" in options.group(0).split()[1], "the wrapper no longer sets its shell options at the top"
    body = rf'''
{options.group(0)}
CONTAINER_RUNTIME={runtime!r}
RUNTIME_DIR={str(runtime_dir)!r}
COMPOSE_FILE={str(compose_file)!r}
BROKER_LEGACY_MARKER={str(marker)!r}
{SHELL_LIST}
VOLUMES_FILE={str(listed)!r}
FAKE_STAYS={stays!r}
COMPOSE_ALL_PROFILES="telegram,broker"
BROKER_WANTED_MARKER={str(runtime_dir / ".broker-wanted")!r}
HOST_RESET_CONFIRMED_EXIT=20
ATTESTED_CONTAINER_ID=agent-id
EXEC_FLAGS=
JHT_HOST_TYPE=test
NODE_ENTRY=/app/cli/bin/jht.js
FAKE_RESET_CODE={reset_code}
FAKE_BROKER_RUNNING={1 if broker_running else 0}
FAKE_VOLUME_RM_CODE={volume_rm_code}
LOG={str(log)!r}

info() {{ printf 'INFO %s\n' "$*" >> "$LOG"; }}
warn() {{ printf 'WARN %s\n' "$*" >> "$LOG"; }}
err() {{ printf 'ERR %s\n' "$*" >> "$LOG"; }}
ensure_up() {{ printf 'ensure_up broker=%s\n' "$FAKE_BROKER_RUNNING" >> "$LOG"; }}
compose_project_name() {{ printf '%s\n' jht; }}
compose() {{
  printf 'compose %s broker=%s\n' "$*" "$FAKE_BROKER_RUNNING" >> "$LOG"
  if [ "$*" = "config --format json" ]; then
    printf '%s\n' '{{' '  "name": "host-runtime",' '  "services": {{}}' '}}'
  fi
  return 0
}}
docker() {{
  printf 'docker %s\n' "$*" >> "$LOG"
  if [ "$1" = exec ]; then return "$FAKE_RESET_CODE"; fi
  if [ "$1 ${{2:-}} ${{3:-}}" = "volume ls -q" ]; then
    project= logical=
    for arg in "$@"; do
      case "$arg" in
        label=com.docker.compose.project=*) project="${{arg##*=}}" ;;
        label=com.docker.compose.volume=*) logical="${{arg##*=}}" ;;
      esac
    done
    if [ "$CONTAINER_RUNTIME" = podman ]; then
      grep "^${{project}}_" "$VOLUMES_FILE" || true
    else
      grep -x "${{project}}_$logical" "$VOLUMES_FILE" || true
    fi
    return 0
  fi
  if [ "$1 ${{2:-}}" = "volume rm" ]; then
    [ "$FAKE_VOLUME_RM_CODE" -eq 0 ] || return "$FAKE_VOLUME_RM_CODE"
    [ -z "$FAKE_STAYS" ] || [ "${{3%_"$FAKE_STAYS"}}" = "$3" ] || return 1
    kept="$(grep -vx "$3" "$VOLUMES_FILE")"
    printf '%s\n' "$kept" > "$VOLUMES_FILE"
    return 0
  fi
  return 97
}}

{shell_functions('reset_compose_project_name', 'remove_broker_reset_data', 'reset_command')}
{say_functions("it")}
trap 'printf "rc=%s\n" "$?"' EXIT
reset_command --scope {scope} --non-interactive --confirm-reset
exit $?
'''
    result = subprocess.run(
        ["bash", "-c", body],
        text=True,
        capture_output=True,
        timeout=20,
        check=False,
    )
    return result, log, marker


@pytest.mark.parametrize("runtime,project", [("docker", "host-runtime"), ("podman", "jht")])
@pytest.mark.parametrize("broker_running", [False, True], ids=["broker-down", "broker-up"])
@pytest.mark.parametrize("scope", SCOPES)
def test_shell_reset_removes_all_broker_volumes_by_compose_labels(
    tmp_path: Path, runtime: str, project: str, broker_running: bool, scope: str
):
    result, log, marker = run_shell_reset(
        tmp_path, runtime=runtime, broker_running=broker_running, scope=scope
    )

    assert result.returncode == 0, result.stderr
    assert left(tmp_path) == [OTHER], "the Telegram tokens are gone, another project is not touched"
    calls = log.read_text(encoding="utf-8")
    assert "docker exec -e JHT_HOST_TYPE=test -e JHT_HOST_RESET_PROTOCOL=1 agent-id " in calls
    assert f"compose down broker={int(broker_running)}" in calls
    for logical in VOLUMES:
        assert f"label=com.docker.compose.project={project}" in calls
        if runtime == "docker":
            assert f"label=com.docker.compose.volume={logical}" in calls
        assert f"docker volume rm {project}_{logical}" in calls
        assert f"Cancellato: volume broker {logical}" in calls
    assert not marker.exists()
    assert "rifai i login dei portali" in calls


def test_shell_reset_cancellation_never_stops_compose_or_removes_volumes(tmp_path: Path):
    result, log, marker = run_shell_reset(
        tmp_path, runtime="docker", broker_running=True, reset_code=0
    )

    assert result.returncode == 0
    calls = log.read_text(encoding="utf-8")
    assert "JHT_HOST_RESET_PROTOCOL=1" in calls
    assert "compose down" not in calls
    assert "volume rm" not in calls
    assert marker.exists()
    assert len(left(tmp_path)) == len(VOLUMES) + 1


@pytest.mark.parametrize("runtime", ["docker", "podman"])
def test_shell_reset_without_telegram_nor_media_succeeds(tmp_path: Path, runtime: str):
    result, log, _ = run_shell_reset(tmp_path, runtime=runtime, broker_running=True, present=BROKER)

    assert result.returncode == 0, result.stderr
    assert left(tmp_path) == [OTHER]
    assert "rifai i login dei portali" in log.read_text(encoding="utf-8")


@pytest.mark.parametrize("runtime,project", [("docker", "host-runtime"), ("podman", "jht")])
def test_shell_reset_with_the_telegram_tokens_that_stay_is_an_error(tmp_path: Path, runtime: str, project: str):
    result, log, _ = run_shell_reset(tmp_path, runtime=runtime, broker_running=True, stays="jht-telegram-secrets")

    assert result.returncode == 1
    assert left(tmp_path) == [f"{project}_jht-telegram-secrets", OTHER]
    calls = log.read_text(encoding="utf-8")
    assert "ERR reset:" in calls and "rifai i login dei portali" not in calls


def test_shell_reset_that_could_not_delete_the_files_leaves_the_volumes_and_is_an_error(tmp_path: Path):
    """The CLI says it in words (NOT deleted, the mail password included): the wrapper must not delete them behind its back."""
    result, log, marker = run_shell_reset(tmp_path, runtime="podman", broker_running=True, reset_code=1)

    assert result.returncode == 1
    assert "volume rm" not in log.read_text(encoding="utf-8")
    assert marker.exists()


def test_shell_reset_with_a_volume_that_stays_is_an_error_and_never_says_they_are_gone(tmp_path: Path):
    result, log, _ = run_shell_reset(tmp_path, runtime="podman", broker_running=True, volume_rm_code=1)

    assert result.returncode == 1
    calls = log.read_text(encoding="utf-8")
    for logical in VOLUMES:
        assert f"docker volume rm jht_{logical}" in calls, "one volume that stays does not stop the others"
        assert f"Cancellato: volume broker {logical}" not in calls
    assert "ERR reset:" in calls
    assert "rifai i login dei portali" not in calls


def powershell_reset_functions() -> str:
    source = POWERSHELL_WRAPPER.read_text(encoding="utf-8")
    start = source.index("function Get-ComposeProjectName {")
    end = source.index("function Invoke-MailSetup {", start)
    return source[start:end]


POWERSHELL = shutil.which("pwsh") or shutil.which("powershell")


def run_powershell_reset(
    tmp_path: Path,
    *,
    runtime: str,
    broker_running: bool,
    reset_code: int = 20,
    scope: str = "creds",
    present: tuple[str, ...] = VOLUMES,
    stays: str = "",
) -> tuple[subprocess.CompletedProcess[str], Path, Path]:
    runtime_dir = tmp_path / "runtime"
    runtime_dir.mkdir()
    listed = make_volumes(tmp_path, runtime, present)
    marker = runtime_dir / ".broker-legacy-migrated"
    marker.write_text("done\n", encoding="utf-8")
    log = tmp_path / "calls.log"
    script = tmp_path / "reset-harness.ps1"
    functions = powershell_reset_functions()
    texts = ps_say_functions("it")
    script.write_text(
        rf'''
{texts}
$ContainerRuntime = {runtime!r}
$RuntimeDir = {str(runtime_dir)!r}
$ComposeFile = Join-Path $RuntimeDir 'docker-compose.yml'
$BrokerLegacyMarker = {str(marker)!r}
{POWERSHELL_LIST}
$VolumesFile = {str(listed)!r}
$Stays = {stays!r}
$HostResetConfirmedExit = 20
$ExecFlags = @()
$Container = 'agent-id'
$NodeEntry = '/app/cli/bin/jht.js'
$env:JHT_HOST_TYPE = 'test'
$env:FAKE_RESET_CODE = {str(reset_code)!r}
$env:FAKE_BROKER_RUNNING = {str(int(broker_running))!r}
$Log = {str(log)!r}

function Add-Call([string]$Text) {{ Add-Content -LiteralPath $Log -Value $Text }}
function Write-Info([string]$Text) {{ Add-Call "INFO $Text" }}
function Write-Warn([string]$Text) {{ Add-Call "WARN $Text" }}
function Write-Err([string]$Text) {{ Add-Call "ERR $Text" }}
function Ensure-Up {{ Add-Call "ensure_up broker=$env:FAKE_BROKER_RUNNING" }}
function Invoke-Compose {{
  Add-Call "compose $($args -join ' ') broker=$env:FAKE_BROKER_RUNNING"
  $global:LASTEXITCODE = 0
}}
function docker {{
  $argv = @($args)
  Add-Call "docker $($argv -join ' ')"
  if ($argv[0] -eq 'exec') {{
    $global:LASTEXITCODE = [int]$env:FAKE_RESET_CODE
    return
  }}
  if ($argv[0] -eq 'compose') {{
    Write-Output '{{"name":"host-runtime"}}'
    $global:LASTEXITCODE = 0
    return
  }}
  if ($argv[0] -eq 'volume' -and $argv[1] -eq 'ls') {{
    $projectArg = @($argv | Where-Object {{ "$_" -like 'label=com.docker.compose.project=*' }})[0]
    $project = $projectArg.Substring($projectArg.LastIndexOf('=') + 1)
    if ($ContainerRuntime -eq 'podman') {{
      Get-Content -LiteralPath $VolumesFile | Where-Object {{ $_.StartsWith("${{project}}_") }}
    }} else {{
      $logicalArg = @($argv | Where-Object {{ "$_" -like 'label=com.docker.compose.volume=*' }})[0]
      $logical = $logicalArg.Substring($logicalArg.LastIndexOf('=') + 1)
      Get-Content -LiteralPath $VolumesFile | Where-Object {{ $_ -eq "${{project}}_${{logical}}" }}
    }}
    $global:LASTEXITCODE = 0
    return
  }}
  if ($argv[0] -eq 'volume' -and $argv[1] -eq 'rm') {{
    if ($Stays -and "$($argv[2])".EndsWith("_$Stays")) {{ $global:LASTEXITCODE = 1; return }}
    $kept = @(Get-Content -LiteralPath $VolumesFile | Where-Object {{ $_ -ne "$($argv[2])" }})
    Set-Content -LiteralPath $VolumesFile -Value $kept -Encoding utf8
    $global:LASTEXITCODE = 0
    return
  }}
  $global:LASTEXITCODE = 97
}}

{functions}
$code = Invoke-ResetCommand @('--scope', '{scope}', '--non-interactive', '--confirm-reset')
Write-Output "rc=$code"
exit [int]$code
''',
        encoding="utf-8",
    )
    result = subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-File", str(script)],
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    return result, log, marker


@pytest.mark.skipif(POWERSHELL is None, reason="PowerShell is not installed")
@pytest.mark.parametrize("runtime,project", [("docker", "host-runtime"), ("podman", "jht")])
@pytest.mark.parametrize("broker_running", [False, True], ids=["broker-down", "broker-up"])
@pytest.mark.parametrize("scope", SCOPES)
def test_powershell_reset_removes_all_broker_volumes_by_compose_labels(
    tmp_path: Path, runtime: str, project: str, broker_running: bool, scope: str
):
    result, log, marker = run_powershell_reset(
        tmp_path, runtime=runtime, broker_running=broker_running, scope=scope
    )

    assert result.returncode == 0, result.stderr
    assert left(tmp_path) == [OTHER], "the Telegram tokens are gone, another project is not touched"
    calls = log.read_text(encoding="utf-8")
    assert "-e JHT_HOST_TYPE=test -e JHT_HOST_RESET_PROTOCOL=1 agent-id" in calls
    # The runtime goes down WITH the telegram profile: the Telegram service mounts the broker volumes too, and a volume
    # that a container still uses cannot be removed (the shell wrapper does the same with COMPOSE_PROFILES=telegram).
    down = f"compose --profile telegram --profile broker --profile media --profile playwright --profile screen --profile login down broker={int(broker_running)}"
    assert down in calls
    for logical in VOLUMES:
        assert f"label=com.docker.compose.project={project}" in calls
        if runtime == "docker":
            assert f"label=com.docker.compose.volume={logical}" in calls
        assert f"docker volume rm {project}_{logical}" in calls
        assert calls.index(down) < calls.index(f"docker volume rm {project}_{logical}"), "down BEFORE the first volume is removed"
        assert f"Cancellato: volume broker {logical}" in calls
    assert not marker.exists()
    assert "rifai i login dei portali" in calls


@pytest.mark.skipif(POWERSHELL is None, reason="PowerShell is not installed")
def test_powershell_reset_cancellation_never_stops_compose_or_removes_volumes(tmp_path: Path):
    result, log, marker = run_powershell_reset(
        tmp_path, runtime="docker", broker_running=True, reset_code=0
    )

    assert result.returncode == 0, result.stderr
    calls = log.read_text(encoding="utf-8")
    assert "JHT_HOST_RESET_PROTOCOL=1" in calls
    assert "compose" not in calls
    assert "volume rm" not in calls
    assert marker.exists()
    assert len(left(tmp_path)) == len(VOLUMES) + 1


@pytest.mark.skipif(POWERSHELL is None, reason="PowerShell is not installed")
@pytest.mark.parametrize("runtime", ["docker", "podman"])
def test_powershell_reset_without_telegram_nor_media_succeeds(tmp_path: Path, runtime: str):
    result, log, _ = run_powershell_reset(tmp_path, runtime=runtime, broker_running=True, present=BROKER)

    assert result.returncode == 0, result.stderr
    assert left(tmp_path) == [OTHER]
    assert "rifai i login dei portali" in log.read_text(encoding="utf-8")


@pytest.mark.skipif(POWERSHELL is None, reason="PowerShell is not installed")
@pytest.mark.parametrize("runtime,project", [("docker", "host-runtime"), ("podman", "jht")])
def test_powershell_reset_with_the_telegram_tokens_that_stay_is_an_error(tmp_path: Path, runtime: str, project: str):
    result, log, _ = run_powershell_reset(tmp_path, runtime=runtime, broker_running=True, stays="jht-telegram-secrets")

    assert result.returncode == 1
    assert left(tmp_path) == [f"{project}_jht-telegram-secrets", OTHER]
    calls = log.read_text(encoding="utf-8")
    assert "ERR reset:" in calls and "rifai i login dei portali" not in calls


def test_the_list_shown_and_the_two_lists_removed_are_the_same():
    shown = re.search(r"^const BROKER_VOLUMES = \[(.*?)\]", RESET_COMMAND.read_text(encoding="utf-8"), re.S | re.M)
    assert shown and tuple(re.findall(r"'([^']+)'", shown.group(1))) == VOLUMES
    assert tuple(SHELL_LIST.split('"')[1].split()) == VOLUMES
    assert tuple(re.findall(r"'([^']+)'", POWERSHELL_LIST)) == VOLUMES


def test_cli_and_both_wrappers_share_the_confirmed_reset_contract():
    cli = RESET_COMMAND.read_text(encoding="utf-8")
    shell = SHELL_WRAPPER.read_text(encoding="utf-8")
    powershell = POWERSHELL_WRAPPER.read_text(encoding="utf-8")

    for logical in VOLUMES:
        assert logical in cli
        assert logical in shell
        assert logical in powershell
    assert "JHT_HOST_RESET_PROTOCOL" in cli
    assert "HOST_RESET_CONFIRMED_EXIT = 20" in cli
    assert "JHT_HOST_RESET_PROTOCOL=1" in shell
    assert "JHT_HOST_RESET_PROTOCOL=1" in powershell
    assert "say('reset.warn.broker'" in cli


def test_powershell_reset_contract_targets_only_attested_broker_volumes():
    source = POWERSHELL_WRAPPER.read_text(encoding="utf-8")
    start = source.index("function Get-ComposeProjectName {")
    end = source.index("function Invoke-MailSetup {", start)
    reset = source[start:end]

    assert "if ($ContainerRuntime -eq 'podman') { return 'jht' }" in reset
    assert "ConvertFrom-Json -ErrorAction Stop" in reset
    assert "Invoke-Compose '--profile' 'telegram' '--profile' 'broker' '--profile' 'media' '--profile' 'playwright' '--profile' 'screen' '--profile' 'login' down" in reset
    assert 'label=com.docker.compose.project=$project' in reset
    assert 'label=com.docker.compose.volume=$logical' in reset
    assert 'Where-Object { $_ -eq "${project}_${logical}" }' in reset
    assert "& docker volume rm $id" in reset
    assert "Remove-Item -LiteralPath $BrokerLegacyMarker" in reset
    assert "if ($code -ne $HostResetConfirmedExit) { return $code }" in reset
