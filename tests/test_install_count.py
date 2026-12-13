"""A new installation that succeeds is counted once, by downloading one small file of its own release, and nothing else.

install.sh says so before its first step, in the person's language, with what GitHub sees and how to turn it off. No
request at all leaves when the person turned it off (JHT_NO_INSTALL_COUNT, DO_NOT_TRACK), in CI, in a dry run, after a
failure, from the test channel, a mirror or another branch, in native mode, for an install started by the app, or on a
computer that has or had JHT. A curl that hangs, fails or is missing changes neither the exit code nor the time.

The real `main` is run with its steps replaced by stand-ins and a curl that only records its arguments: no network.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "scripts" / "install.sh"
VERSION = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]
URL = f"https://github.com/leopu00/job-hunter-team/releases/download/v{VERSION}/jht-install-count.txt"
LANGUAGES = ("en", "it", "hu", "es", "de", "fr", "pt")
CHANNEL = ("--source-sha", "a" * 40, "--image", "ghcr.io/leopu00/jht:x", "--expected-image-digest", "sha256:" + "b" * 64)
TOOLS = ("bash", "sh", "uname", "id", "sed", "tr", "head", "tail", "grep", "cut", "dirname", "basename", "cat", "wc", "sleep")

pytestmark = pytest.mark.skipif(os.name == "nt", reason="install.sh runs on POSIX")


def notice(lang: str) -> str:
    catalog = ROOT / "shared" / "locales" / f"{lang}.json"
    return json.loads(catalog.read_text(encoding="utf-8"))["installer.install_count_notice"]


class Computer:
    def __init__(self, tmp_path: Path):
        self.home, self.bin, self.log = tmp_path / "home", tmp_path / "bin", tmp_path / "curl.log"
        self.pid = tmp_path / "curl.pid"
        self.runtime = tmp_path / "data" / "host-runtime"
        self.home.mkdir()
        self.bin.mkdir()
        for name in TOOLS:
            found = shutil.which(name, path="/usr/bin:/bin")
            if found:
                (self.bin / name).symlink_to(found)
        self.curl()

    def curl(self, after: str = "exit 0") -> None:
        script = self.bin / "curl"
        script.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" CALL-END >> '{self.log}'\necho $$ > '{self.pid}'\n{after}\n", encoding="utf-8")
        script.chmod(0o755)

    def install(self, *args: str, os_name: str = "linux", step: str = ":", wait: bool = True, **env: str):
        """The real main(); its steps are stand-ins that say when they run, and with `wait` the request is over at the end."""
        script = (
            f'JHT_INSTALLER_SOURCE_ONLY=1 . "{INSTALL}" "$@"\nOS={os_name}\n'
            f"main_docker() {{ echo FIRST-STEP; {step}; }}\nmain_native() {{ echo FIRST-STEP; }}\n"
            "keep_chosen_runtime() { :; }\nrefuse_foreign_bind_uid() { :; }\nsave_pairing_token() { :; }\n"
            "run_host_setup() { :; }\nfinal_message() { echo INSTALLED; }\npath_box() { :; }\n"
            "maybe_onboard() { echo SETUP; return 7; }\n"
            "main || code=$?\n" + ("wait\n" if wait else "") + "exit ${code:-0}\n"
        )
        environment = {"HOME": str(self.home), "PATH": str(self.bin), "JHT_RUNTIME_DIR": str(self.runtime), "JHT_LANG": "en", **env}
        return subprocess.run(["bash", "-c", script, "install.sh", *args], env=environment, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)

    def requests(self) -> list[list[str]]:
        if not self.log.exists():
            return []
        return [call.split("\n")[:-1] for call in self.log.read_text(encoding="utf-8").split("CALL-END\n") if call]


@pytest.fixture
def computer(tmp_path) -> Computer:
    return Computer(tmp_path)


def test_a_new_installation_makes_one_request_with_exactly_these_arguments(computer):
    done = computer.install()

    assert done.returncode == 7, done.stderr  # the code of the setup, as without the count
    assert computer.requests() == [[
        "-q", "-fsSL", "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "2", "--max-time", "3",
        "-A", "jht-installer", "-o", "/dev/null", URL,
    ]]


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_person_is_told_before_the_first_step_what_github_sees_and_how_to_turn_it_off(computer, lang):
    done = computer.install(JHT_LANG=lang)

    text = notice(lang)
    assert text in done.stdout
    assert done.stdout.index(text) < done.stdout.index("FIRST-STEP")
    assert "IP" in text and "user agent" in text.lower().replace("-", " ") and "GitHub" in text
    assert "JHT_NO_INSTALL_COUNT=1" in text
    assert "anonym" not in text.lower() and "anonim" not in text.lower() and "anónim" not in text.lower()


@pytest.mark.parametrize("args,extra", [
    ((), {"JHT_NO_INSTALL_COUNT": "1"}),
    ((), {"JHT_NO_INSTALL_COUNT": "yes"}),
    ((), {"DO_NOT_TRACK": "1"}),
    ((), {"DO_NOT_TRACK": "true"}),
    ((), {"CI": "true"}),
    ((), {"JHT_RAW_BASE": "https://mirror.example"}),
    ((), {"JHT_BRANCH": "dev-1"}),
    (("--branch", "dev-1"), {}),
    (CHANNEL, {}),
    (("--no-docker",), {}),
    (("--pairing-token", "synthetic"), {}),
    ((), {"os_name": "macos", "JHT_ALLOW_UNSUPPORTED_PLATFORM": "1"}),
    ((), {"os_name": "wsl", "JHT_ALLOW_UNSUPPORTED_PLATFORM": "1"}),
], ids=lambda value: "-".join(value) if isinstance(value, (tuple, dict)) else None)
def test_where_it_does_not_count_there_is_no_request_and_no_notice(computer, args, extra):
    done = computer.install(*args, **extra)

    assert "INSTALLED" in done.stdout, done.stdout + done.stderr
    assert computer.requests() == []
    assert "JHT_NO_INSTALL_COUNT" not in done.stdout + done.stderr


@pytest.mark.parametrize("off", ["", "0"])
def test_a_switch_that_is_empty_or_zero_is_not_set(computer, off):
    computer.install(JHT_NO_INSTALL_COUNT=off, DO_NOT_TRACK=off)

    assert len(computer.requests()) == 1


@pytest.mark.parametrize("trace", ["data", "runtime", "command"])
def test_a_computer_that_has_or_had_jht_is_not_a_new_installation(computer, trace):
    if trace == "data":
        (computer.home / ".jht").mkdir()
    elif trace == "runtime":
        computer.runtime.mkdir(parents=True)
    else:
        (computer.home / ".local" / "bin").mkdir(parents=True)
        (computer.home / ".local" / "bin" / "jht").symlink_to("/nowhere/jht")  # a link left dangling is a trace too
    done = computer.install(JHT_BIN_DIR=str(computer.home / ".local" / "bin"))

    assert "INSTALLED" in done.stdout
    assert computer.requests() == []
    assert "JHT_NO_INSTALL_COUNT" not in done.stdout


def test_a_dry_run_says_what_an_install_would_do_and_asks_for_nothing(computer):
    done = computer.install("--dry-run")

    assert notice("en") in done.stdout
    assert computer.requests() == []


def test_an_installation_that_fails_is_not_counted(computer):
    done = computer.install(step="fail broken")

    assert done.returncode == 1 and "INSTALLED" not in done.stdout
    time.sleep(0.5)  # this run ends inside main: give a request that should not exist the time to be seen
    assert computer.requests() == []


def test_a_curl_that_hangs_holds_neither_the_installer_nor_its_output(computer):
    computer.curl("exec sleep 40")
    started = time.monotonic()
    try:
        done = computer.install(wait=False)
        took = time.monotonic() - started
    finally:
        for _ in range(50):
            if computer.pid.exists() and computer.pid.read_text().strip():
                subprocess.run(["kill", computer.pid.read_text().strip()], check=False, capture_output=True)
                break
            time.sleep(0.1)

    assert done.returncode == 7 and "SETUP" in done.stdout
    assert took < 20, took


@pytest.mark.parametrize("broken", ["fails", "missing"])
def test_a_curl_that_fails_or_is_missing_changes_nothing_the_person_sees(tmp_path, broken):
    (tmp_path / "good").mkdir()
    (tmp_path / "bad").mkdir()
    good, bad = Computer(tmp_path / "good"), Computer(tmp_path / "bad")
    if broken == "fails":
        bad.curl("echo 'curl: (22) 404' >&2; exit 22")
    else:
        (bad.bin / "curl").unlink()
    with_curl, without = good.install(), bad.install()

    assert (without.returncode, without.stderr) == (with_curl.returncode, with_curl.stderr)
    assert without.stdout.replace("/bad/", "/good/") == with_curl.stdout


def test_the_file_it_downloads_is_in_the_repository_and_says_what_it_is_for():
    text = (ROOT / "release" / "jht-install-count.txt").read_text(encoding="utf-8")
    assert "counts the installations" in text and len(text) < 300
