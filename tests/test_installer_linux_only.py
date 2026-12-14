"""For now JHT installs on Linux only: on a Mac, on Windows and inside WSL both installers stop before anything.

The public command is one for every system. A run on a system this release was not tried on leaves with 83
(platform_not_supported), says it in the person's language, and downloads, writes and starts nothing: a team already on
the computer stays as it is. --allow-unsupported-platform / -AllowUnsupportedPlatform and
JHT_ALLOW_UNSUPPORTED_PLATFORM=1 are for our own tests; the sentence does not name them.

The shell installer is run whole, with `uname` saying Darwin and every program that could change something replaced by
one that records the call. install.ps1 is in tests/test_windows_installer_linux_only.py, which the Windows gate runs.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "scripts" / "install.sh"
INSTALL_PS1 = ROOT / "scripts" / "install.ps1"
LANGUAGES = ("en", "it", "hu", "es", "de", "fr", "pt")
KEY = "installer.platform.linux_only"
TOOLS = ("curl", "wget", "podman", "docker", "brew", "colima", "git", "sudo", "apt-get")

posix_only = pytest.mark.skipif(os.name == "nt", reason="install.sh runs on POSIX")


def sentence(lang: str) -> str:
    return json.loads((ROOT / "shared" / "locales" / f"{lang}.json").read_text(encoding="utf-8"))[KEY]


def _tool(path: Path, body: str) -> None:
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(0o755)


def _mac(tmp_path: Path, *args: str, **extra: str) -> tuple[subprocess.CompletedProcess, Path, Path]:
    """The whole install.sh on a computer whose `uname -s` says Darwin."""
    fake, home, calls = tmp_path / "bin", tmp_path / "home", tmp_path / "calls"
    fake.mkdir(exist_ok=True)
    home.mkdir(exist_ok=True)
    _tool(fake / "uname", '[ "$1" = -s ] && { echo Darwin; exit 0; }\nexec /usr/bin/uname "$@"\n')
    for name in TOOLS:
        _tool(fake / name, f"echo '{name}' \"$*\" >> '{calls}'\nexit 1\n")
    env = {"HOME": str(home), "PATH": f"{fake}:/usr/bin:/bin", "JHT_MACHINE_OUTPUT": "0", "JHT_LANG": "en", **extra}
    done = subprocess.run(["bash", str(INSTALL), *args], env=env, capture_output=True, text=True, timeout=60)
    return done, home, calls


def _tree(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() if p.is_file() else b"" for p in sorted(root.rglob("*"))}


@posix_only
@pytest.mark.parametrize("lang", LANGUAGES)
def test_a_mac_is_stopped_in_the_persons_language_and_nothing_happens(tmp_path, lang):
    done, home, calls = _mac(tmp_path, JHT_LANG=lang)

    assert done.returncode == 83, done.stdout + done.stderr
    assert sentence(lang) in done.stderr
    assert "allow" not in (done.stdout + done.stderr).lower()  # the way past it is not advertised
    assert _tree(home) == {}
    assert not calls.exists()


@posix_only
@pytest.mark.parametrize("args", [("--dry-run",), ("--no-docker",), ("--runtime", "podman"), ("--pairing-token", "synthetic")])
def test_every_way_of_installing_stops(tmp_path, args):
    done, home, calls = _mac(tmp_path, *args)

    assert done.returncode == 83, done.stdout + done.stderr
    assert _tree(home) == {}
    assert not calls.exists()


@posix_only
def test_an_earlier_team_on_docker_is_not_told_to_uninstall_itself_and_keeps_its_files(tmp_path):
    runtime = tmp_path / "home" / "Library" / "Application Support" / "Job Hunter Team" / "host-runtime"
    runtime.mkdir(parents=True)
    (runtime / "container-runtime").write_text("docker\n", encoding="utf-8")
    before = _tree(tmp_path / "home")

    done, home, calls = _mac(tmp_path, JHT_MACHINE_OUTPUT="1")

    assert done.returncode == 83, done.stdout + done.stderr
    assert done.stderr.startswith("JHT_ERROR platform_not_supported\n")
    assert "uninstall" not in done.stderr
    assert _tree(home) == before
    assert not calls.exists()


@posix_only
@pytest.mark.parametrize("args,extra", [(("--allow-unsupported-platform",), {}), ((), {"JHT_ALLOW_UNSUPPORTED_PLATFORM": "1"})])
def test_our_own_tests_get_past_it(tmp_path, args, extra):
    done, _, _ = _mac(tmp_path, "--dry-run", *args, **extra)

    assert done.returncode != 83, done.stdout + done.stderr
    assert sentence("en") not in done.stderr
    assert "dry-run: ON" in done.stdout


@posix_only
def test_an_inherited_variable_of_the_scripts_own_name_does_not_get_past_it(tmp_path):
    done, _, _ = _mac(tmp_path, ALLOW_UNSUPPORTED_PLATFORM="1", JHT_ALLOW_UNSUPPORTED_PLATFORM="0")

    assert done.returncode == 83


@posix_only
@pytest.mark.parametrize("inherited", ["linux", "Linux"])
def test_an_os_exported_in_the_environment_does_not_open_a_mac(tmp_path, inherited):
    done, home, calls = _mac(tmp_path, OS=inherited)

    assert done.returncode == 83, done.stdout + done.stderr
    assert _tree(home) == {}
    assert not calls.exists()


@posix_only
@pytest.mark.parametrize("inherited", ["Linux", "macos", "Windows_NT"])
def test_an_os_exported_in_the_environment_does_not_stop_linux(tmp_path, inherited):
    # grep says «no» for the WSL check of /proc/version, so the run is the one of a plain Linux wherever this test runs
    _tool(tmp_path / "uname", "echo Linux\n")
    _tool(tmp_path / "grep", "exit 1\n")
    script = (f'JHT_INSTALLER_SOURCE_ONLY=1 . "{INSTALL}"\nPATH="{tmp_path}:$PATH"\n'
              'refuse_unsupported_platform\necho "goes on as $OS"\n')
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "JHT_LANG": "en", "OS": inherited}
    done = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30)

    assert done.returncode == 0, done.stderr
    assert "goes on as linux" in done.stdout


@posix_only
@pytest.mark.parametrize("os_name,code", [("linux", 0), ("macos", 83), ("wsl", 83)])
def test_linux_goes_on_and_wsl_stops_like_windows(tmp_path, os_name, code):
    script = f'JHT_INSTALLER_SOURCE_ONLY=1 . "{INSTALL}"\nOS={os_name}\nrefuse_unsupported_platform\n'
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "JHT_LANG": "en"}
    done = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30)

    assert done.returncode == code, done.stderr


@posix_only
def test_the_upgrade_step_that_publishes_the_host_files_is_not_stopped(tmp_path):
    script = (f'JHT_INSTALLER_SOURCE_ONLY=1 . "{INSTALL}"\nOS=macos\nPUBLISH_RUNTIME_BUNDLE=1\n'
              "publish_runtime_candidate_bundle() { echo PUBLISHED; }\nmain\n")
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}
    done = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30)

    assert done.returncode == 0, done.stderr
    assert "PUBLISHED" in done.stdout


def test_the_published_copies_are_the_scripts():
    for script in (INSTALL, INSTALL_PS1):
        assert (ROOT / "web" / "public" / script.name).read_bytes() == script.read_bytes()
