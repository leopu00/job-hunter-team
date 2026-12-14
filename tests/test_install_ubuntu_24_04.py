"""install.sh on Ubuntu 24.04 LTS, and sudo that asks its password.

24.04 stops at Podman 4.9.3. There the installer takes that Podman; everywhere else the minimum stays 5.0.0. podman-compose is
JHT's own on every Linux, brought by the wrapper (tests/test_podman_native_linux_wrapper.py).
The sandbox is the one of tests/test_vps_provisioning_sequence.py; the installer runs straight in it, with a terminal (a pty) or
without. The wrapper it downloads here is a stand-in that records what the installer asks of it.
"""

from __future__ import annotations

import os
import pty
import select
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from test_vps_provisioning_sequence import FAKE_LOGGER, INSTALL, Server, _write, with_podman

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the Linux branch of install.sh, with GNU tools")

NOBLE = 'PRETTY_NAME="Ubuntu 24.04.5 LTS"\nNAME="Ubuntu"\nVERSION_ID="24.04"\nID=ubuntu\nID_LIKE=debian\n'
NOBLE_PODMAN = "4.9.3+ds1-1ubuntu0.2"
NETWORK = ("slirp4netns", "crun")

# sudo as on a home computer: -n is refused until the right password was typed at the terminal; -v asks for it there.
SUDO_WITH_PASSWORD = r"""#!/bin/bash
echo "sudo $*" >> "$FAKE_LOG"
open="$FAKE_STATE/sudo-open"
if [ "$1" = "-n" ]; then
  [ -f "$open" ] || { echo "sudo: a password is required" >&2; exit 1; }
  shift
fi
if [ "$1" = "-v" ]; then
  printf '[sudo] password for app: ' > /dev/tty
  IFS= read -r typed < /dev/tty || exit 1
  [ "$typed" = right ] || { echo "sudo: 1 incorrect password attempt" >&2; exit 1; }
  touch "$open"; exit 0
fi
[ -f "$open" ] || { echo "sudo: no password was typed" >&2; exit 1; }
case "$1" in
  apt-get|env|usermod|loginctl) exec "$@" ;;
  *) exit 0 ;;
esac
"""

# linger as logind has it: the user may turn it on alone (polkit, set-self-linger) unless FAKE_OWN_LINGER=no.
LOGINCTL = r"""#!/bin/bash
echo "loginctl $*" >> "$FAKE_LOG"
own=0
[ "$1" != --no-ask-password ] || { own=1; shift; }
case "$1" in
  enable-linger)
    if [ "$own" = 1 ] && [ "${FAKE_OWN_LINGER:-yes}" = no ]; then exit 1; fi
    touch "$FAKE_STATE/linger" ;;
  *) if [ -f "$FAKE_STATE/linger" ]; then echo "Linger=yes"; else echo "Linger=no"; fi ;;
esac
"""

class Home(Server):
    """A computer at home: Ubuntu 24.04 unless told otherwise, nothing installed, sudo with a password."""

    def __init__(self, tmp: Path, *, release: str | None = NOBLE, podman: str | None = None):
        super().__init__(tmp)
        with_podman(self, bare=podman is None)
        self.podman_version = podman or "4.9.3"
        _write(self.fake / "loginctl", LOGINCTL)
        _write(self.fake / "sudo", SUDO_WITH_PASSWORD)
        if release is not None:
            (self.etc / "os-release").write_text(release)
        for name in NETWORK:
            _write(self.fake / "stock" / name, FAKE_LOGGER)
        self.helpers = tmp / "helpers"
        self.helpers.mkdir()
        # apt-get as in the sandbox, and the packages of 24.04 too
        apt = (self.fake / "apt-get").read_text().replace(
            "podman|podman-compose)", "podman|podman-compose|slirp4netns|crun)"
        ).replace("uidmap) cp", f'netavark|aardvark-dns) cp "$d/stock/crun" "{self.helpers}/$a" ;;\n        uidmap) cp', 1)
        _write(self.fake / "apt-get", apt)

    def has(self, *names: str) -> None:
        """What an administrator already installed."""
        for name in names:
            target = self.helpers / name if name in ("netavark", "aardvark-dns") else self.fake / name
            source = self.fake / "stock" / name
            shutil.copy(source if source.exists() else self.fake / "stock" / "crun", target)

    def install(self, *args: str, typed: str | None = None, **extra: str):
        """(exit code, output). With `typed` the installer runs at a terminal and that is what the person answers to sudo."""
        env = {
            "HOME": str(self.home), "PATH": self.remote_path, "TERM": "dumb", "LANG": "en_US.UTF-8",
            "JHT_RAW_BASE": self.raw.as_uri(), "JHT_ETC_DIR": str(self.etc), "JHT_RUN_USER_DIR": str(self.run),
            "JHT_PODMAN_HELPERS_DIR": str(self.helpers), "JHT_SYSTEM_PYTHON": str(self.python), "JHT_SKIP_ONBOARD": "1",
            "XDG_RUNTIME_DIR": str(self.xdg), "FAKE_LOG": str(self.log), "FAKE_STATE": str(self.state),
            "FAKE_PODMAN_VERSION": self.podman_version, "FAKE_PODMAN_CANDIDATE": NOBLE_PODMAN, "FAKE_COMPOSE_CANDIDATE": "1.0.6-1",
            "FAKE_COMPOSE_VERSION": "1.0.6", "JHT_IMAGE": "", **extra,
        }
        (self.run / "1000").mkdir(exist_ok=True)
        command = ["bash", str(INSTALL), *args]
        if typed is None:
            # a session of its own: no controlling terminal to open, whoever launched the tests
            done = subprocess.run(command, env=env, cwd=self.home, capture_output=True, text=True, timeout=120,
                                  stdin=subprocess.DEVNULL, start_new_session=True)
            return done.returncode, done.stdout + done.stderr
        return self._at_a_terminal(command, env, typed)

    def _at_a_terminal(self, command: list[str], env: dict[str, str], typed: str):
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.home)
            os.execvpe(command[0], command, {**env, "PATH": env["PATH"]})
        seen, answered, deadline = "", 0, time.time() + 120
        while time.time() < deadline:
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                seen += chunk.decode("utf-8", "replace")
            if seen.count("[sudo] password for app: ") > answered:
                answered += 1
                os.write(fd, (typed + "\n").encode())
        else:
            os.kill(pid, 9)
            os.waitpid(pid, 0)
            raise AssertionError("the installer waits for something nobody answers:\n" + seen[-2000:])
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), seen.replace("\r", "")

    @property
    def runtime(self) -> Path:
        return self.home / ".local/share/job-hunter-team/host-runtime"

    def installs(self) -> list[str]:
        return [c for c in self.calls() if c.startswith("apt-get ") and " install " in c]


@pytest.fixture
def home(tmp_path) -> Home:
    return Home(tmp_path)


def test_a_clean_24_04_with_a_password_is_asked_once_and_installed(home):
    code, out = home.install(typed="right")
    assert code == 0, out
    assert out.count("[sudo] password for app: ") == 1
    (line,) = home.installs()
    assert line.endswith("install -y --no-remove podman slirp4netns netavark aardvark-dns crun uidmap"), line
    assert "podman-compose" not in line  # the one of 24.04 is too old: it is never installed
    assert "Podman rootless 4.9.3 for app (podman-compose comes with JHT)" in out
    assert "jht podman-compose-ensure" in home.calls()
    assert (home.runtime / ".runtime-integrity").exists()


# The wrapper of this tree for what it does on its own start; the download of podman-compose is not part of these tests.
REAL_WRAPPER = """#!/bin/bash
JHT_HOST_RUNTIME_PROTOCOL=1
echo "jht $*" >> "$FAKE_LOG"
bash "{wrapper}" "$@" > "$FAKE_STATE/real-wrapper.txt" 2>&1 < /dev/null
exit 0
"""


def _values_of(path: Path) -> dict[str, str]:
    return dict(line.split("=", 1) for line in path.read_text().splitlines())


class Paris:
    """A computer set to Paris, where the installer runs the real wrapper and then host-setup.sh, in the real order."""

    def __init__(self, home: Home, tmp: Path, host_env: str | None = None):
        self.home = home
        _write(home.raw / "scripts" / "jht-wrapper.sh", REAL_WRAPPER.replace("{wrapper}", str(INSTALL.parent / "jht-wrapper.sh")))
        zones = tmp / "share" / "zoneinfo"
        for name in ("Europe/Paris", "America/New_York"):
            (zones / name).parent.mkdir(parents=True)
            (zones / name).write_bytes(b"TZif2")
        (zones / "zone.tab").write_text("FR\t+4852+00220\tEurope/Paris\nUS\t+404251-0740023\tAmerica/New_York\n")
        localtime = home.etc / "localtime"
        localtime.symlink_to(zones / "Europe" / "Paris")
        self.zone = {"JHT_ZONEINFO_DIR": str(zones), "JHT_LOCALTIME": str(localtime)}
        self.jht = home.home / ".jht"
        if host_env is not None:
            self.jht.mkdir()
            (self.jht / "host.env").write_text(host_env)
        code, out = home.install(typed="right", **self.zone)
        assert code == 0, out
        assert "jht podman-compose-ensure" in home.calls() and (home.state / "real-wrapper.txt").exists()

    @property
    def saved(self) -> dict[str, str]:
        values = _values_of(self.jht / "host.env")
        assert _values_of(self.home.runtime / "host-values") == values
        return values

    @property
    def questions_left_to_the_setup(self) -> bool:
        return (self.jht / ".host-setup-unconfirmed").is_file()

    def setup_at_a_terminal(self) -> str:
        """host-setup.sh as `jht setup` runs it, with a person: this computer (1), then Enter to every question."""
        env = {"HOME": str(self.home.home), "PATH": self.home.remote_path, "TERM": "dumb", "LANG": "en_US.UTF-8",
               "FAKE_LOG": str(self.home.log), "FAKE_STATE": str(self.home.state), **self.zone}
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.home.home)
            os.execvpe("bash", ["bash", str(self.home.runtime / "host-setup.sh")], env)
        seen, waiting, deadline = "", "", time.time() + 60
        while time.time() < deadline:
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                seen += chunk.decode("utf-8", "replace")
                waiting += chunk.decode("utf-8", "replace")
            if waiting.rstrip(" ").endswith("]:"):
                os.write(fd, b"1\n" if "Choice [" in waiting.splitlines()[-1] else b"\n")
                waiting = ""
        else:
            os.kill(pid, 9)
            os.waitpid(pid, 0)
            raise AssertionError("the host setup waits for something nobody answers:\n" + seen[-2000:])
        assert os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) == 0, seen
        return seen.replace("\r", "")


def test_a_new_install_keeps_the_time_zone_of_the_computer_and_the_setup_still_asks(home, tmp_path):
    """The defaults the wrapper starts with are not the answers of a person."""
    paris = Paris(home, tmp_path)
    assert paris.saved["JHT_USER_TZ"] == "Europe/Paris"
    assert paris.saved["JHT_LANG"] == "en"
    assert paris.saved["JHT_HOST_TYPE"] in ("local", "vps")  # detected: never the «unknown» of the wrapper
    assert paris.questions_left_to_the_setup
    asked = paris.setup_at_a_terminal()
    assert "Where are you running JHT?" in asked
    assert "Timezone [Europe/Paris]:" in asked
    assert paris.saved == {"JHT_LANG": "en", "JHT_HOST_TYPE": "local", "JHT_USER_TZ": "Europe/Paris"}
    assert not paris.questions_left_to_the_setup


@pytest.mark.parametrize("host_type", ["local", "vps"])
def test_an_update_without_host_values_keeps_what_the_person_chose(home, tmp_path, host_type):
    """An older install left a complete host.env and no host-values: nothing changes and nothing is asked again."""
    chosen = {"JHT_LANG": "en", "JHT_HOST_TYPE": host_type, "JHT_USER_TZ": "America/New_York"}
    paris = Paris(home, tmp_path, "".join(f"{key}={value}\n" for key, value in chosen.items()))
    assert paris.saved == chosen
    assert not paris.questions_left_to_the_setup


def test_a_host_env_with_the_language_alone_is_not_an_answer_about_the_time_zone(home, tmp_path):
    """What a host-setup.sh interrupted halfway leaves."""
    paris = Paris(home, tmp_path, "JHT_LANG=en\n")
    assert paris.saved["JHT_USER_TZ"] == "Europe/Paris"
    assert paris.questions_left_to_the_setup


def test_a_wrong_password_installs_nothing_and_names_what_an_administrator_runs(home):
    code, out = home.install(typed="wrong")
    assert code == 89, out
    assert "sudo did not let app go on: nothing was installed" in out
    assert "apt install podman slirp4netns netavark aardvark-dns crun uidmap" in out
    assert not home.installs() and not (home.home / ".local").exists()


@pytest.mark.parametrize("extra", [{}, {"JHT_MACHINE_OUTPUT": "1"}], ids=["no-terminal", "the-app"])
def test_without_a_person_sudo_is_never_asked_for_a_password(home, extra):
    if extra:  # the app reads the installer through a pipe of its own: even where a terminal exists, no question
        code, out = home.install(typed="right", **extra)
    else:
        code, out = home.install()
    assert code == 89 and "JHT_ERROR podman_sudo_required" in out, out
    assert "[sudo]" not in out
    assert not [c for c in home.calls() if c.startswith("sudo -v")]
    # the commands are the ones that work here, not the podman-compose this installer would refuse
    assert "apt install podman slirp4netns netavark aardvark-dns crun uidmap" in out and "podman-compose uidmap" not in out


def test_a_user_without_sudo_installs_when_the_administrator_already_put_podman_there(home):
    home.has("podman", "newuidmap", "newgidmap", *NETWORK, "netavark", "aardvark-dns")
    (home.etc / "subuid").write_text("app:100000:65536\n")
    (home.etc / "subgid").write_text("app:100000:65536\n")
    (home.fake / "sudo").unlink()
    code, out = home.install()
    assert code == 0, out
    assert "loginctl --no-ask-password enable-linger app" in home.calls()
    assert "linger enabled for app" in out


@pytest.mark.parametrize("dry", [False, True], ids=["install", "dry-run"])
def test_the_range_for_the_administrator_is_a_free_one(home, dry):
    # 100000-165535 is already of the other user of this computer: with the same one, the two would share the uids of their containers.
    home.has("podman", "newuidmap", "newgidmap", *NETWORK, "netavark", "aardvark-dns")
    (home.etc / "subuid").write_text("other:100000:65536\n")
    (home.etc / "subgid").write_text("other:100000:65536\nthird:165536:65536\n")
    code, out = home.install(*(["--dry-run"] if dry else []))
    assert code == 89, out
    assert "usermod --add-subuids 231072-296607 --add-subgids 231072-296607 app" in out and "100000-165535" not in out


def test_linger_the_system_does_not_leave_to_the_user_is_asked_of_the_administrator_alone(home):
    home.has("podman", "newuidmap", "newgidmap", *NETWORK, "netavark", "aardvark-dns")
    (home.etc / "subuid").write_text("app:100000:65536\n")
    (home.etc / "subgid").write_text("app:100000:65536\n")
    code, out = home.install(FAKE_OWN_LINGER="no")
    assert code == 89, out
    assert "as root: loginctl enable-linger app" in out and "apt install" not in out


def test_a_podman_compose_that_cannot_be_brought_has_its_own_code(home):
    code, out = home.install(typed="right", FAKE_ENSURE="1")
    assert code == 92, out
    assert "the podman-compose that JHT uses could not be downloaded" in out


def test_24_04_with_podman_5_is_on_the_path_of_everybody_else(tmp_path):
    home = Home(tmp_path, podman="5.4.2")
    (home.state / "linger").touch()
    code, out = home.install(FAKE_COMPOSE_VERSION="1.5.0")
    assert code == 0, out
    assert "Podman rootless 5.4.2 for app" in out
    assert not home.installs()  # none of the packages that only the Podman of 24.04 needs


@pytest.mark.parametrize("release", [
    'ID=ubuntu\nVERSION_ID="24.10"\n',
    'ID=linuxmint\nVERSION_ID="22"\nID_LIKE="ubuntu debian"\nUBUNTU_CODENAME=noble\n',
    'ID=debian\nVERSION_ID="24.04"\n',
    None,
], ids=["another-ubuntu", "a-derivative", "another-system", "unknown"])
def test_4_9_3_is_taken_on_24_04_and_nowhere_else(tmp_path, release):
    home = Home(tmp_path, release=release)
    code, out = home.install(typed="right")
    assert code == 93, out
    assert "this distribution would install podman 4.9.3" in out
    assert "[sudo]" not in out and not home.installs()  # said before anybody types a password


@pytest.mark.parametrize(("release", "found"), [
    ('ID=debian\nVERSION_ID="12"\n', "4.3.1"), ('ID=ubuntu\nVERSION_ID="22.04"\n', "3.4.4"),
])
def test_an_old_release_is_known_even_with_apt_lists_never_read(tmp_path, release, found):
    home = Home(tmp_path, release=release)
    code, out = home.install(typed="right", FAKE_PODMAN_CANDIDATE="(none)", FAKE_COMPOSE_CANDIDATE="(none)")
    assert code == 93 and f"would install podman {found}" in out, out
    assert "[sudo]" not in out


# ── --dry-run ─────────────────────────────────────────────────────────────

def tree(root: Path) -> list[str]:
    return sorted(str(p.relative_to(root)) for p in root.rglob("*"))


def test_a_dry_run_says_what_it_would_do_changes_nothing_and_does_not_say_installed(home):
    before = tree(home.home)
    code, out = home.install("--dry-run", typed="right")
    assert code == 0, out
    assert "would run with sudo: apt install podman slirp4netns netavark aardvark-dns crun uidmap" in out
    assert "podman >= 4.9.3" in out
    assert "Dry run finished: nothing was installed or changed." in out and "Installation complete" not in out
    assert "jht team chat" not in out  # no command to paste for something that is not there
    assert "[sudo]" not in out and not home.installs()
    assert not [c for c in home.calls() if "usermod" in c or "enable-linger" in c]
    assert tree(home.home) == before


@pytest.mark.parametrize(("release", "extra", "code", "says"), [
    (NOBLE, {"FAKE_UID": "0"}, 91, "as a user that is not root"),
    (NOBLE, {}, 89, "only an administrator can do"),
    ('ID=debian\nVERSION_ID="12"\n', {"FAKE_PODMAN_CANDIDATE": "4.3.1+ds1-8"}, 93, "would install podman 4.3.1"),
], ids=["root", "no-sudo", "old-podman"])
def test_a_dry_run_gives_the_refusal_the_install_would_give(tmp_path, release, extra, code, says):
    home = Home(tmp_path, release=release)
    got, out = home.install("--dry-run", **extra)
    assert got == code and says in out, out
    assert "Dry run finished" not in out


# ── who comes from JHT 0.3 on Docker ──────────────────────────────────────

def from_docker(home: Home, mine: str):
    """The installer with folders whose owner the test decides: nobody here can give a file to another user."""
    (home.home / ".jht").mkdir()
    (home.home / ".jht/jobs.db").write_text("data")
    (home.home / "Documents/Job Hunter Team").mkdir(parents=True)
    script = (f'JHT_INSTALLER_SOURCE_ONLY=1 . "{INSTALL}"\n'
              f'folder_is_mine() {{ {mine}; }}\nstat() {{ echo 1001; }}\nmain\n')
    env = {"HOME": str(home.home), "PATH": home.remote_path, "TERM": "dumb", "LANG": "en_US.UTF-8", "JHT_RAW_BASE": home.raw.as_uri(),
           "JHT_ETC_DIR": str(home.etc), "JHT_RUN_USER_DIR": str(home.run), "XDG_RUNTIME_DIR": str(home.xdg), "JHT_SKIP_ONBOARD": "1",
           "FAKE_LOG": str(home.log), "FAKE_STATE": str(home.state), "FAKE_PODMAN_VERSION": "5.7.0", "JHT_SYSTEM_PYTHON": str(home.python)}
    done = subprocess.run(["bash", "-c", script], env=env, cwd=home.home, capture_output=True, text=True, timeout=120,
                          stdin=subprocess.DEVNULL, start_new_session=True)
    return done.returncode, done.stdout + done.stderr


@pytest.mark.parametrize("mine", [
    "return 1",                                              # both folders are the container's
    'case "$1" in */.jht/jobs.db) return 1 ;; esac',         # the folder came back, what is in it did not
], ids=["the-folders", "what-is-inside"])
def test_folders_left_to_the_container_of_docker_are_said_with_the_command_that_gives_them_back(tmp_path, mine):
    home = Home(tmp_path, podman="5.7.0")
    (home.state / "linger").touch()
    code, out = from_docker(home, mine)
    assert code == 98 and "JHT_ERROR data_folders_of_another_user" in out, out
    assert f'sudo chown -R 1000:1000 "{home.home}/.jht"' in out
    assert "Your data is all there and nothing was changed" in out
    assert not home.installs() and not (home.home / ".local").exists()
    assert (home.home / ".jht/jobs.db").read_text() == "data"


def test_folders_of_this_user_go_on(tmp_path):
    home = Home(tmp_path, podman="5.7.0")
    (home.state / "linger").touch()
    code, out = from_docker(home, "return 0")
    assert code == 0, out


# ── other Linux systems ───────────────────────────────────────────────────

@pytest.mark.parametrize(("manager", "release", "command"), [
    ("dnf", "ID=fedora\nVERSION_ID=43\n", "as root: dnf install podman shadow-utils; loginctl enable-linger app"),
    ("pacman", "ID=arch\n", "as root: pacman -S podman shadow; loginctl enable-linger app"),
])
def test_the_command_for_the_administrator_is_the_one_of_that_system(tmp_path, manager, release, command):
    home = Home(tmp_path, release=release)
    (home.fake / "apt-get").unlink()
    _write(home.fake / manager, FAKE_LOGGER)
    (home.etc / "subuid").write_text("app:100000:65536\n")
    (home.etc / "subgid").write_text("app:100000:65536\n")
    code, out = home.install(FAKE_OWN_LINGER="no")
    assert code == 89 and command in out, out
    assert "apt" not in out.split("as root:")[1]
