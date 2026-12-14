"""`jht mail approve` on Windows: every recipient and the text, then the question, then the email; an unknown outcome is said.

The functions are read out of the wrapper through the AST and run against a fake `docker` and a fake keyboard.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from windows_native_fakes import ENGINE_CHECK, WINDOWS, assert_engine, powershell_argv, windows_env

ROOT = Path(__file__).resolve().parent.parent
WRAPPER = ROOT / "scripts" / "jht-wrapper.ps1"
pytestmark = pytest.mark.skipif(not WINDOWS and shutil.which("pwsh") is None, reason="needs PowerShell")

HARNESS = r"""
$ErrorActionPreference = 'Stop'
$tokens = $null; $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($env:JHT_UNDER_TEST, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw "parse: $($errors[0])" }
foreach ($name in @('Write-MailNotSent', 'Invoke-MailDraft', 'Invoke-MailApprove')) {
  $fn = $ast.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name }, $true)
  if (-not $fn) { throw "$name missing" }
  Invoke-Expression $fn.Extent.Text.Replace('[Console]::IsInputRedirected -or -not [Environment]::UserInteractive', '$false')
}
$BrokerContainer = 'jht-broker'
function Add-Log { param($Text) [IO.File]::AppendAllText($env:FAKE_LOG, $Text + "`n") }
function Get-RunningComposeServiceId { param($Name) 'abc123' }
function Get-JhtText { param($Key) $Key }
function Format-JhtText { param($Key) (@($Key) + $args) -join ' ' }
function Write-Err { param($Message) Add-Log "ERR $Message" }
function Write-Info { param($Message) Add-Log "INFO $Message" }
function Write-Host { param($Message) Add-Log "SAY $Message" }
function Read-Host { param($Prompt) Add-Log "ASK $Prompt"; $env:FAKE_ANSWER }
function docker {
  Add-Log ('DOCKER ' + ($args -join ' '))
  $global:LASTEXITCODE = 0
  if ($args[4] -ceq 'show') { $env:FAKE_SHOWN -split '~' }
  else { $global:LASTEXITCODE = [int]$env:FAKE_CODE; if ($env:FAKE_SENT) { $env:FAKE_SENT } }
}
Add-Log ('CODE ' + (Invoke-MailApprove '0a1b2c'))
"""
SHOWN = "1\t2\t-~to\tfirst@example.com~to\tsecond@example.com~subject\tHello~body\tLine one"
QUESTION = [
    "DOCKER exec abc123 jht-broker-admin mail show 0a1b2c", "SAY ", "SAY   line.mail.draft_to 2", "SAY     first@example.com",
    "SAY     second@example.com", "SAY ", "SAY   Hello", "SAY ", "SAY   Line one", "SAY ", "SAY   line.mail.draft_note",
    "ASK   line.mail.draft_ask [s/N]",
]
SEND = "DOCKER exec abc123 jht-broker-admin mail approve 0a1b2c"


def run(tmp_path: Path, *, shown: str = SHOWN, answer: str = "s", sent: str = '{"ok": true}', code: int = 0) -> list[str]:
    harness, engine, log = tmp_path / "harness.ps1", tmp_path / "engine.txt", tmp_path / "log.txt"
    harness.write_text(ENGINE_CHECK + HARNESS, encoding="utf-8")
    env = {
        **(windows_env(tmp_path) if WINDOWS else os.environ),
        "JHT_ENGINE_FILE": str(engine), "JHT_UNDER_TEST": str(WRAPPER), "FAKE_LOG": str(log),
        "FAKE_SHOWN": shown, "FAKE_ANSWER": answer, "FAKE_SENT": sent, "FAKE_CODE": str(code),
    }
    done = subprocess.run([*powershell_argv(), "-File", str(harness)], env=env, capture_output=True, text=True, timeout=120)
    assert_engine(engine, done.stderr)
    assert done.returncode == 0, done.stdout + done.stderr
    return log.read_text(encoding="utf-8").splitlines()


def test_every_recipient_is_shown_then_the_question_then_the_email(tmp_path):
    assert run(tmp_path) == [*QUESTION, SEND, 'SAY {"ok": true}', "CODE 0"]


def test_without_a_yes_nothing_is_sent(tmp_path):
    assert run(tmp_path, answer="n") == [*QUESTION, "INFO line.annullato_niente_autorizzato", "CODE 1"]


@pytest.mark.parametrize("sent", ['{"ok": false, "reason": "send_outcome_unknown"}', ""], ids=["said", "no-answer"])
def test_an_unknown_outcome_is_said(tmp_path, sent):
    said = run(tmp_path, sent=sent, code=1)
    assert said[-2].startswith("ERR line.mail.draft_unknown 2") and said[-2].endswith(" 0a1b2c") and said[-1] == "CODE 1"


def test_an_email_that_may_have_left_is_not_asked_about_again(tmp_path):
    assert run(tmp_path, shown="0\tsend_outcome_unknown\t2026-12-14") == [
        QUESTION[0], "ERR line.mail.draft_unknown 2026-12-14 0a1b2c", "CODE 1"]
