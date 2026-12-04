"""Diagnostic only, never merged: what a background job and a runspace do with a faked engine under each shell."""
import os
import subprocess
from pathlib import Path

import pytest
from windows_native_fakes import ENGINE_CHECK, WINDOWS, install_fake, powershell_argv, windows_env

FAKE = "#!/bin/sh\nprintf 'fake-ok %s\\n' \"$*\"\n"
PROBE = r'''
$ErrorActionPreference = 'Continue'
$sw = [Diagnostics.Stopwatch]::StartNew()
function Say($m) { [Console]::Out.WriteLine(('{0,7} {1}' -f $sw.ElapsedMilliseconds, $m)); [Console]::Out.Flush() }
$docker = (Get-Command docker -CommandType Application | Select-Object -First 1).Source
Say "engine=$($PSVersionTable.PSVersion) docker=$docker bash=$env:JHT_FAKE_BASH stdinRedirected=$([Console]::IsInputRedirected)"
$o = (& $docker inspect direct) -join ''; Say "D1 direct fake: [$o] rc=$LASTEXITCODE"
function Probe($name, $sb, $list, $wait) {
  $t0 = $sw.ElapsedMilliseconds
  $j = Start-Job -ArgumentList $list -ScriptBlock $sb
  Say "$name started ms=$($sw.ElapsedMilliseconds - $t0)"
  $null = Wait-Job $j -Timeout $wait
  $out = (Receive-Job $j -Keep *>&1 | Out-String).Trim()
  Say "$name state=$($j.State) child=$($j.ChildJobs[0].JobStateInfo.State) reason=[$($j.ChildJobs[0].JobStateInfo.Reason)] ms=$($sw.ElapsedMilliseconds - $t0) out=[$out]"
  $t1 = $sw.ElapsedMilliseconds
  Stop-Job $j -ErrorAction SilentlyContinue; Remove-Job $j -Force -ErrorAction SilentlyContinue
  Say "$name stop+remove ms=$($sw.ElapsedMilliseconds - $t1)"
}
Probe 'J1 plain' { 'hello' } @('x') 25
Probe 'J2 cmd' { param($c) (& $c /c echo hi) -join '' } @($env:ComSpec) 25
Probe 'J2b cmd-stdin' { param($c) (@() | & $c /c echo hi) -join '' } @($env:ComSpec) 25
Probe 'J3 fake' { param($d) ((& $d inspect job 2>$null) -join '') + " rc=$LASTEXITCODE" } @($docker) 25
Probe 'J4 fake-stdin' { param($d) ((@() | & $d inspect job 2>$null) -join '') + " rc=$LASTEXITCODE" } @($docker) 25
Probe 'J5 bash' { param($b) ((@() | & $b -c 'echo bash-ok' 2>&1) -join '') + " rc=$LASTEXITCODE" } @($env:JHT_FAKE_BASH) 25
Probe 'J6 ticks' { foreach ($i in 1..3) { Start-Sleep -Milliseconds 300; "tick$i" } } @('x') 25
Probe 'J7 forever' { while ($true) { Start-Sleep -Milliseconds 300 } } @('x') 3
Probe 'J8 forever-fake' { param($d) while ($true) { @() | & $d inspect loop 2>$null | Out-Null; Start-Sleep -Milliseconds 300 } } @($docker) 5
# the same work in a runspace of this process
$ps = [PowerShell]::Create()
[void]$ps.AddScript({ param($d) ((& $d inspect runspace 2>$null) -join '') + " rc=$LASTEXITCODE" }).AddArgument($docker)
$t0 = $sw.ElapsedMilliseconds; $h = $ps.BeginInvoke(); $ok = $h.AsyncWaitHandle.WaitOne(25000)
$r = if ($ok) { ($ps.EndInvoke($h) | Out-String).Trim() } else { 'TIMEOUT' }
Say "R1 runspace fake ok=$ok ms=$($sw.ElapsedMilliseconds - $t0) out=[$r] err=[$(($ps.Streams.Error | Out-String).Trim())]"
$ps.Dispose()
$ps = [PowerShell]::Create()
$mark = Join-Path $env:TEMP 'runspace-loop.txt'
[void]$ps.AddScript({ param($d, $m) $n = 0; while ($true) { $o = (& $d inspect loop 2>$null) -join ''; $n++; [IO.File]::WriteAllText($m, "$n $o"); Start-Sleep -Milliseconds 300 } }).AddArgument($docker).AddArgument($mark)
$h = $ps.BeginInvoke(); Start-Sleep -Seconds 4
Say "R2 runspace loop after 4 s: [$(if (Test-Path $mark) { [IO.File]::ReadAllText($mark) } else { 'no file' })] state=$($ps.InvocationStateInfo.State)"
$t1 = $sw.ElapsedMilliseconds; $s = $ps.BeginStop($null, $null); $stopped = $s.AsyncWaitHandle.WaitOne(15000)
Say "R2 stop ok=$stopped ms=$($sw.ElapsedMilliseconds - $t1) state=$($ps.InvocationStateInfo.State)"
$ps.Dispose()
Say 'END'
'''


@pytest.mark.parametrize("shell", ["powershell", "pwsh"] if WINDOWS else ["pwsh"])
def test_job_probe(tmp_path, shell, monkeypatch):
    monkeypatch.setenv("JHT_TEST_SHELL", shell)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    install_fake(bin_dir, "docker.exe" if WINDOWS else "docker", FAKE)
    script = tmp_path / "probe.ps1"
    script.write_text(ENGINE_CHECK + PROBE, encoding="utf-8")
    env = {**(windows_env(tmp_path) if WINDOWS else os.environ), "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
           "JHT_ENGINE_FILE": str(tmp_path / "engine.txt")}
    out_path = tmp_path / "out.txt"
    with open(out_path, "w", encoding="utf-8") as out:
        process = subprocess.Popen([*powershell_argv(), "-File", str(script)], env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
        try:
            process.wait(timeout=400)
        except subprocess.TimeoutExpired:
            if WINDOWS:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, timeout=30)
            else:
                process.kill()
    pytest.fail("PROBE " + shell + "\n" + out_path.read_text(encoding="utf-8", errors="replace"))
