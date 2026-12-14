"""Host browser allowlist and relay lifecycle in both native PowerShell engines."""
import os
import re
import subprocess
from pathlib import Path

import pytest
from wrapper_ps_texts import say_functions
from windows_native_fakes import ENGINE_CHECK, WINDOWS, assert_engine, install_fake, powershell_argv, windows_env

ROOT = Path(__file__).resolve().parent.parent
FAKE = r'''#!/bin/sh
printf '%s\n' "$*" >> "$FAKE_STATE/calls"
[ -z "${BASH_VERSION:-}" ] || printf '%(%T)T fake %s\n' -1 "$*" >> "$FAKE_STATE/trace-fake"
case "$1" in
 inspect) case "$*" in *State.Running*) case "$FAKE_CLEANUP" in running) printf true ;; unknown|gone|listed) printf '%s\n' "$2" > "$FAKE_STATE/relay-ref"; exit 1 ;; *) printf false ;; esac ;; *) printf 'sha256:synthetic-core-image\n' ;; esac ;;
 ps) [ "$FAKE_CLEANUP" != unknown ] || exit 1; if [ "$FAKE_CLEANUP" = listed ]; then cat "$FAKE_STATE/relay-ref"; fi ;;
 stop) [ "$FAKE_CLEANUP" = stopped ] ;;
 run) [ "$FAKE_BUSY" != 1 ] || exit 125; printf 'synthetic-relay-id\n' ;;
 exec) case "$*" in
  *--request*) [ "$FAKE_PROBE" = 1 ] || exit 1; if [ -f "$FAKE_STATE/mode" ]; then printf '%s' "$AUTH_URL"; else printf probe; fi ;;
  *--health*) [ "$FAKE_DEAD" != 1 ] ;;
  *--mode*) printf '%s' "$*" > "$FAKE_STATE/mode" ;;
  *--arm*|*--cancel*) exit 0 ;;
  *) exit 1 ;;
 esac ;;
esac
'''
HARNESS = r'''
$ErrorActionPreference = 'Stop'
function Trace { param($Step) [IO.File]::AppendAllText((Join-Path $env:FAKE_STATE 'trace-harness'), ([DateTime]::Now.ToString('HH:mm:ss.fff') + ' harness ' + $Step + [Environment]::NewLine)) }
Trace 'begin'
$tokens = $null; $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($env:JHT_UNDER_TEST, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw "parse: $($errors[0])" }
foreach ($name in @('Test-SubscriptionLoginUrl','Start-SubscriptionLoginBridge','Stop-SubscriptionLoginBridge','Stop-SubscriptionRelay')) {
  $fn = $ast.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name }, $true)
  Invoke-Expression $fn.Extent.Text
}
if (-not (Test-SubscriptionLoginUrl $env:AUTH_URL)) { throw 'valid URL refused' }
foreach ($url in @('http://auth.openai.com/','https://auth.openai.com.evil.invalid/','https://auth.openai.com@evil.invalid/','file:///tmp/page','https://auth.openai.com:444/','https://auth.openai.com/codex/device',($env:AUTH_URL + '&extra=other'),($env:AUTH_URL -replace 'S256','plain'),($env:AUTH_URL -replace 'agent_name_hint=Pi','agent_name_hint=other'),($env:AUTH_URL -replace 'client_id=dynamic','client_id=other'),($env:AUTH_URL -replace '127\.0\.0\.1%3A1455','evil.invalid%3A1455'),($env:AUTH_URL + "`n"))) {
  if (Test-SubscriptionLoginUrl $url) { throw 'untrusted URL accepted' }
}
function Get-RunningComposeServiceId { param($Service) 'aaaaaaaaaaaa' }
# The real background job runs, with a browser opener that only records its URL.
function Start-Job {
  param($ArgumentList, $ScriptBlock)
  if ($env:FAKE_OBSERVER_ERROR -eq '1') { throw 'synthetic observer error' }
  Microsoft.PowerShell.Core\Start-Job -ArgumentList $ArgumentList -ScriptBlock $ScriptBlock -InitializationScript {
    function global:Start-Process { param($FilePath) [IO.File]::AppendAllText($env:OPENED, $FilePath + [Environment]::NewLine) }
  }
}
$Container = 'untrusted-name-must-not-be-used'
$ContainerRuntime = if ($env:FAKE_CLEANUP -eq 'unknown') { 'podman' } else { 'docker' }
$env:CONTAINER_CONNECTION = 'test-machine'
# Under Windows PowerShell 5.1 the first program a background job starts in a profile Windows has never used took 19.6 s
# on the hosted runner, and 0.2 s from the second job on (measured with a probe; PowerShell 7 does not show it). Every
# case has a profile of its own, so one job pays that wait here: it is the machine's, not the bridge's, and is not timed.
if ($env:OS -eq 'Windows_NT') {
  $warm = Microsoft.PowerShell.Core\Start-Job -ArgumentList $env:ComSpec -ScriptBlock { param($c) & $c /c exit 0 }
  $null = Wait-Job $warm -Timeout 180
  Remove-Job $warm -Force -ErrorAction SilentlyContinue
  Trace 'first-job-done'
}
try {
  Trace 'bridge-start'
  Start-SubscriptionLoginBridge -Language $env:LOGIN_LANGUAGE
  Trace 'bridge-started'
  if ($env:FAKE_OBSERVER_ERROR -eq '1') {
    if ($script:ChatGptEnv.Count) { throw 'observer failure did not fall back' }
  } elseif ($env:FAKE_PROBE -eq '1') {
    if (($script:ChatGptEnv -contains 'JHT_COMMAND_LANG=hu') -ne ($env:LOGIN_LANGUAGE -eq 'hu')) { throw 'the language of who launches it is not handed over' }
    if (-not $script:ChatGptEnv.Count) { throw ('observer startup: ' + ($Error | Select-Object -First 3 | Out-String)) }
    $deadline = [DateTime]::UtcNow.AddSeconds(15)
    while (-not (Test-Path (Join-Path $env:FAKE_STATE 'mode')) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 100 }
    if (-not (Test-Path (Join-Path $env:FAKE_STATE 'mode'))) {
      $diagnostic = ($script:ChatGptWatcher | Receive-Job -Keep *>&1 | Out-String)
      throw ('no login negotiation: ' + $diagnostic)
    }
    $mode = [IO.File]::ReadAllText((Join-Path $env:FAKE_STATE 'mode'))
    if (($env:FAKE_BUSY -eq '1' -or $env:FAKE_DEAD -eq '1') -and $mode -notmatch ' paste$') { throw 'no pasted address' }
    $expected = if ($env:SSH_CONNECTION) { ' tunnel$' } else { ' browser$' }
    if ($env:FAKE_BUSY -ne '1' -and $env:FAKE_DEAD -ne '1' -and $mode -notmatch $expected) { throw ('not the expected way: ' + $mode) }
    # the observer opens the page on its next round: waited for, not given a fixed time a loaded machine may exceed
    $deadline = [DateTime]::UtcNow.AddSeconds(20)
    while (-not $env:SSH_CONNECTION -and -not (Test-Path $env:OPENED) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 100 }
    Trace 'page-opened'
    Start-Sleep -Milliseconds 300
  } else { Start-Sleep -Milliseconds 1800 }
  throw 'synthetic login error'
} catch {
  if ($_.Exception.Message -ne 'synthetic login error') { throw }
} finally { Trace 'bridge-stop'; Stop-SubscriptionLoginBridge; Trace 'bridge-stopped' }
if ($script:ChatGptWatcher) { throw 'observer retained' }
if ($env:FAKE_CLEANUP -in @('stopped','gone')) { if ($script:ChatGptRelay) { throw 'stopped relay retained' } }
else { if (-not $script:ChatGptRelay) { throw 'running or unknown relay was forgotten' }; [Console]::Out.WriteLine('RELAY_RETAINED=' + $script:ChatGptRelay) }
'''


def read_trace(state):
    """The steps of the harness and of the fake, in two files: on Windows a write to a file the other has open is refused."""
    files = [path for path in (state / "trace-harness", state / "trace-fake") if path.exists()]
    return "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in files) or "no trace"


@pytest.mark.parametrize("shell", ["powershell", "pwsh"] if WINDOWS else ["pwsh"])
@pytest.mark.parametrize("busy,dead,probe,observer_error,cleanup", [(False,False,True,False,"stopped"),(False,False,True,False,"ssh"),(True,False,True,False,"stopped"),(False,True,True,False,"stopped"),(False,False,False,False,"stopped"),(False,False,False,True,"stopped"),(False,False,True,False,"running"),(False,False,True,False,"unknown"),(False,False,True,False,"gone"),(False,False,True,False,"listed")])
def test_chatgpt_host_allowlist_and_core_relay_cleanup(tmp_path, busy, dead, probe, observer_error, cleanup, shell, monkeypatch):
    monkeypatch.setenv("JHT_TEST_SHELL", shell)
    auth_url = ('https://auth.openai.com/api/accounts/authorize?client_id=dynamic_agent_client&agent_name_hint=Pi&ext_agent_host_id=urn%3Auuid%3A00000000-0000-4000-8000-000000000001'
       '&response_type=code&redirect_uri=http%3A%2F%2F127.0.0.1%3A1455%2Fauth%2Fcallback&resource=https%3A%2F%2Fapi.openai.com%2Fv1'
       '&scope=openid+profile+email+offline_access+resource.invoke+chatgpt.tokens.use.direct&state=' + 'b' * 43
       + '&code_challenge=' + 'a' * 43 + '&code_challenge_method=S256&nonce=' + 'n' * 43)
    state = tmp_path / "state"
    state.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    install_fake(bin_dir, "docker.exe" if WINDOWS else "docker", FAKE)
    harness = tmp_path / "harness.ps1"
    harness.write_text(ENGINE_CHECK + say_functions("it") + HARNESS, encoding="utf-8")
    engine = tmp_path / "engine.txt"
    # The machine that runs the tests may itself be reached over ssh: only the «ssh» case says so to the wrapper.
    over_ssh = cleanup == "ssh"
    cleanup = "stopped" if over_ssh else cleanup
    env = {**{key: value for key, value in (windows_env(tmp_path) if WINDOWS else os.environ).items() if key != "SSH_CONNECTION"},
           **({"SSH_CONNECTION": "192.0.2.1 50000 192.0.2.2 22"} if over_ssh else {}), "LOGIN_LANGUAGE": "hu" if over_ssh else "",
           "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"], "FAKE_STATE": str(state),
           "FAKE_BUSY": str(int(busy)), "FAKE_DEAD": str(int(dead)), "FAKE_PROBE": str(int(probe)),
           "FAKE_CLEANUP": cleanup, "FAKE_OBSERVER_ERROR": str(int(observer_error)), "AUTH_URL": auth_url, "OPENED": str(tmp_path / "opened"), "JHT_ENGINE_FILE": str(engine),
           "JHT_UNDER_TEST": str(ROOT / "scripts/jht-wrapper.ps1")}
    # Output goes to files, not pipes: a process the case leaves behind then cannot keep the test waiting on a pipe, and on a
    # timeout the whole tree is ended and the trace of the steps (the harness's and the fake's, with their times) is shown.
    out_path, err_path = tmp_path / "stdout.txt", tmp_path / "stderr.txt"
    with open(out_path, "w", encoding="utf-8") as out, open(err_path, "w", encoding="utf-8") as err:
        process = subprocess.Popen([*powershell_argv(), "-File", str(harness)], env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err)
        try:
            process.wait(timeout=300)
        except subprocess.TimeoutExpired:
            if WINDOWS:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, timeout=30)
            else:
                process.kill()
            process.wait(timeout=30)
            trace = read_trace(state)
            pytest.fail("the case did not end in 300 s. Trace:\n" + trace)
    done = subprocess.CompletedProcess(process.args, process.returncode, out_path.read_text(encoding="utf-8", errors="replace"),
                                       err_path.read_text(encoding="utf-8", errors="replace"))
    trace = read_trace(state)
    assert_engine(engine, done.stderr)
    assert done.returncode == 0, done.stdout + done.stderr + "\nTrace:\n" + trace
    calls = (state / "calls").read_text().splitlines()
    launches = [line for line in calls if line.startswith("run ")]
    if not probe:
        assert launches == [], 'a setup without a login publishes no port'
    else:
        assert len(launches) == 1
        launch = launches[0]
        assert "--pull=never" in launch
        assert "--publish 127.0.0.1:1455:1455" in launch
        assert "--entrypoint node sha256:synthetic-core-image" in launch
        assert "--volume" not in launch and "--mount" not in launch
        assert ("JHT_LANG=hu " in launch) == over_ssh
        if over_ssh:
            assert not (tmp_path / "opened").exists(), "nothing is opened on a computer the person is not at"
        else:
            assert (tmp_path / "opened").read_text().splitlines() == [auth_url]
    assert all('untrusted-name-must-not-be-used' not in line for line in calls)
    assert any(line.startswith("stop --time 10 jht-chatgpt-") for line in calls)
    assert any(" --cancel " in line for line in calls)

    if cleanup not in ['stopped', 'gone']:
        # Windows PowerShell 5.1 wraps a warning at the width of its output when that is not a console: the words are
        # compared with any run of blanks as one space.
        said = re.sub(r"\s+", " ", done.stdout + done.stderr)
        assert 'Il relay del login ChatGPT potrebbe essere ancora acceso.' in said
        retained = next(line.split('=', 1)[1] for line in done.stdout.splitlines() if line.startswith('RELAY_RETAINED='))
        command = 'podman --connection test-machine stop --time 10' if cleanup == 'unknown' else 'docker stop --time 10'
        assert command + ' ' + retained in said
