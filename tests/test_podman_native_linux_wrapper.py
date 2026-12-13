"""Podman rootless on native Linux: the versions are a MINIMUM, the container keeps the user's uid.

macOS and Windows stay on the exact Podman 6.1.3 / podman-compose 1.6.0 (see
test_podman_compose_exact_version_boundary.py). On native Linux the wrapper accepts podman >= 5.0.0 and
podman-compose >= 1.1.0 (the same minimums as install.sh), and `compose` passes a second file that maps
the host user onto uid 1001 (`keep-id:uid=1001,gid=1001`) so `~/.jht` stays writable.

The production functions are cut out of scripts/jht-wrapper.sh and run in bash with fake `podman` and
`podman-compose`; nothing real is touched.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from wrapper_texts import say_functions

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "scripts" / "jht-wrapper.sh"

FUNCTIONS = (
    "version_leading_numbers", "version_at_least", "podman_version_number", "podman_compose_version_number",
    "podman_mac_version_supported", "podman_compose_pair_supported", "podman_native_override_path", "podman_native_override_ensure",
    "compose_project_name", "podman_binary", "podman_compose_binary", "podman_native_rootless", "compose_file", "compose_file_run", "attest_cache_clear", "attest_cache_path", "attest_cache_folder_ok",
    "podman_native_no_pod_arg", "podman_expected_config_hash", "runtime_image_pin_value", "runtime_selected_image",
    "podman_on_noble", "podman_private_compose_wanted", "podman_native_min_version", "podman_private_compose_launcher",
    "podman_private_compose_trusted", "podman_private_compose_fetch", "podman_private_compose_ensure", "podman_native_fetch_image",
    "podman_native_prepare_image", "podman_native_fast_copy_options", "podman_native_note_prepared",
    "podman_native_image_id", "podman_native_prepare_rm", "podman_boot_id", "podman_native_copy_mark", "podman_native_copy_begin",
    "podman_native_copy_end", "podman_native_copy_repair",
    "runtime_node_safe", "runtime_stat", "runtime_sha256",
)


def _source() -> str:
    text = WRAPPER.read_text(encoding="utf-8")
    parts = []
    for name in FUNCTIONS:
        match = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", text, re.S | re.M)
        assert match, name
        parts.append(match.group(0))
    constants = re.findall(r'^PODMAN_(?:COMPOSE_)?NATIVE_MIN_VERSION="[0-9.]+"$', text, re.M)
    assert len(constants) == 2
    mac = re.findall(r'^PODMAN_(?:MAC_SERIES|MAC_MIN_PATCH|COMPOSE_MAC_VERSION)=.*$', text, re.M)
    assert len(mac) == 3
    constants += mac
    noble = re.findall(r'^PODMAN_(?:NOBLE_MIN_VERSION|PRIVATE_[A-Z0-9_]+|PREPARE_CONTAINER)=.*$', text, re.M)
    assert len(noble) == 8
    constants += noble
    cap = re.search(r"^PODMAN_NATIVE_UP_TIMEOUT=300\ncase .*?^esac\n", text, re.S | re.M)
    assert cap
    constants.append(cap.group(0))
    constants.append('COMPOSE_ALL_PROFILES="telegram,broker"')  # the dry run names every profile: the broker's hash is asked too
    return "\n".join(constants + parts)


@pytest.fixture()
def box(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    log = tmp_path / "compose-argv.txt"

    def tools(podman: str, compose: str):
        (bin_dir / "podman").write_text(
            f'#!/bin/sh\nif [ "$1" = --version ]; then echo "podman version {podman}"; exit 0; fi\n'
            'if [ "$1" = info ]; then echo "true false"; fi\nexit 0\n', encoding="utf-8"
        )
        (bin_dir / "podman-compose").write_text(
            "#!/bin/sh\n"
            f'if [ "$1" = --version ]; then echo "podman-compose version {compose}"; echo "podman version {podman}"; exit 0; fi\n'
            f'printf "%s\\n" "$*" >> "{log}"\nexit 0\n',
            encoding="utf-8",
        )
        for tool in ("podman", "podman-compose"):
            (bin_dir / tool).chmod(0o755)

    # not the system the tests run on: CI and the test machines are Ubuntu 24.04 themselves
    etc = tmp_path / "etc"
    etc.mkdir()
    (etc / "os-release").write_text('ID=debian\nVERSION_ID="13"\n', encoding="utf-8")
    base = runtime / "docker-compose.yml"
    base.write_text("services:\n  jht:\n    image: x\n  jht-broker:\n    image: y\n  jht-telegram:\n    image: z\n", encoding="utf-8")

    def run(mode: str, body: str, podman: str = "5.7.0", compose: str = "1.5.0", timeout: float = 60, fakes=None,
            up_cap: str = "3", private: bool = False):
        tools(podman, compose)
        if fakes:
            fakes()
        script = (
            f"set -u\nJHT_PODMAN_UP_TIMEOUT_S={up_cap}\n"
            f'PATH="{bin_dir}:/usr/bin:/bin"\nRUNTIME_DIR="{runtime}"\nPODMAN_ADAPTER_BIN="{runtime}/bin"\nJHT_ETC_DIR="{etc}"\n'
            f'CONTAINER_SERVICE=jht\nDEFAULT_RUNTIME_IMAGE=example.invalid/jht@sha256:{"0" * 64}\ninfo() {{ echo "info: $*"; }}\n'
            f'RUNTIME_IMAGE_PIN="{runtime}/runtime-image"\nRUNTIME_TIER_FILE="{runtime}/runtime-tier"\n'
            f"PODMAN_RUNTIME_MODE={mode}\nPODMAN_MACHINE_NAME=jht-podman\n"
            f"CONTAINER_RUNTIME=podman\nHOST_UID={os.getuid()}\nHOST_KERNEL={os.uname().sysname}\n"
            "PODMAN_NATIVE_REMOTE=0\nerr() { echo \"error: $*\" >&2; }\n" + say_functions() + _source() + "\n"
            # what these tests ask about the options and the versions, they ask with the podman-compose they put in PATH
            + ("" if private else "podman_private_compose_wanted() { return 1; }\n") + body
        )
        return subprocess.run(["bash", "-c", script], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"},
                              timeout=timeout)

    return type("Box", (), {"run": run, "runtime": runtime, "log": log, "base": base, "bin": bin_dir, "tools": tools, "etc": etc})


SUPPORTED = 'podman_compose_pair_supported "$(command -v podman)" "$(command -v podman-compose)" && echo yes || echo no'


@pytest.mark.parametrize(
    ("podman", "compose", "expected"),
    [
        ("5.7.0", "1.5.0", "yes"),   # Ubuntu 26.04 from apt
        ("5.0.0", "1.1.0", "yes"),   # the minimums themselves
        ("5.10.0", "1.12.3", "yes"),  # 10 > 9: numeric, not alphabetical
        ("6.1.3", "1.6.0", "yes"),
        ("4.9.9", "1.5.0", "no"),
        ("5.7.0", "1.0.6", "no"),
        ("5.7.0", "1.0.99", "no"),
        # The same reading as install.sh: the leading numbers count, a suffix after them is dropped.
        ("5.4.2+ds1", "1.5.0", "yes"),    # how Ubuntu and Debian package it
        ("5.7.0", "1.1.0~rc1", "yes"),
        ("5.7.0-dev", "1.5.0", "yes"),
        ("5.7", "1.5.0rc1", "yes"),       # missing components are zero: 5.7.0
        ("4.9.9+ds1", "1.5.0", "no"),
        ("5.7.0", "1.0.99+ds1", "no"),
        ("5..7", "1.5.0", "no"),
        ("dev", "1.5.0", "no"),
    ],
)
def test_native_linux_accepts_the_minimum_and_anything_above(box, podman, compose, expected):
    done = box.run("native", SUPPORTED, podman, compose)
    assert done.stdout.strip() == expected, done.stderr


# The Mac: the 6.1 series from 6.1.3 (Homebrew moved to 6.1.4 on 13/11), never 6.2 or later; podman-compose 1.6.0 exactly.
@pytest.mark.parametrize(("podman", "compose", "expected"), [
    ("6.1.3", "1.6.0", "yes"), ("6.1.4", "1.6.0", "yes"), ("6.1.12", "1.6.0", "yes"),
    ("6.1.2", "1.6.0", "no"), ("6.2.0", "1.6.0", "no"), ("7.1.3", "1.6.0", "no"), ("5.7.0", "1.5.0", "no"),
    ("6.1", "1.6.0", "no"), ("6.1.4-dev", "1.6.0", "no"),
    ("6.1.3", "1.6.1", "no"), ("6.1.4", "1.5.0", "no"),
])
def test_macos_machine_takes_the_6_1_series_from_6_1_3_and_compose_1_6_0(box, podman, compose, expected):
    done = box.run("machine", SUPPORTED, podman, compose)
    assert done.stdout.strip() == expected, done.stderr


def test_the_override_maps_the_host_user_onto_1001_for_every_service_the_file_has(box):
    done = box.run("native", f'podman_native_override_ensure "{box.base}"')
    assert done.returncode == 0, done.stderr
    path = Path(done.stdout.strip())
    assert path == box.runtime / "docker-compose.podman-linux.yml"
    text = path.read_text(encoding="utf-8")
    for service in ("jht", "jht-broker", "jht-telegram"):
        assert re.search(rf'^  {service}:\n    userns_mode: "keep-id:uid=1001,gid=1001"$', text, re.M), service
    assert "network" not in text  # the network is not touched
    assert path.stat().st_mode & 0o077 == 0


def test_the_override_names_only_services_the_compose_has_and_is_rewritten_when_altered(box):
    box.base.write_text("services:\n  jht:\n    image: x\n", encoding="utf-8")
    done = box.run("native", f'podman_native_override_ensure "{box.base}"')
    path = Path(done.stdout.strip())
    assert path.read_text(encoding="utf-8").count("userns_mode") == 1
    path.write_text("services:\n  jht:\n    privileged: true\n", encoding="utf-8")
    box.run("native", f'podman_native_override_ensure "{box.base}"')
    assert "privileged" not in path.read_text(encoding="utf-8")
    path.unlink()
    path.symlink_to(box.runtime / "elsewhere")
    assert box.run("native", f'podman_native_override_ensure "{box.base}"').returncode == 1  # never written through a link


def test_every_service_of_the_compose_that_runs_as_1001_has_the_map_of_the_windows_override(box):
    # Screen, sign-in to LinkedIn and media had none: 1001 was another user in there, and they could write neither in the volumes shared
    # with jht nor in the folders of the person («the browser of the closer does not copy into the volume», Ubuntu 24.04).
    import yaml

    class Loader(yaml.SafeLoader):
        pass

    Loader.add_constructor("!reset", lambda loader, node: None)
    root = WRAPPER.parents[1]
    windows = yaml.load((root / "docker-compose.podman.yml").read_text(encoding="utf-8"), Loader=Loader)["services"]
    mapped = {name for name, service in windows.items() if service.get("userns_mode") == "keep-id:uid=1001,gid=1001"}
    box.base.write_text((root / "docker-compose.yml").read_text(encoding="utf-8"), encoding="utf-8")
    done = box.run("native", f'podman_native_override_ensure "{box.base}"')
    linux = yaml.safe_load(Path(done.stdout.strip()).read_text(encoding="utf-8"))["services"]
    assert set(linux) == mapped and len(mapped) == 9
    assert all(service == {"userns_mode": "keep-id:uid=1001,gid=1001"} for service in linux.values())


def test_the_copy_of_the_tools_image_is_made_on_a_container_never_started_before_the_cap(box):
    asked = box.runtime / "asked"
    done = box.run("native", f'JHT_EXTRAS_IMAGE=extras\ncompose_file "{box.base}" up -d jht-screen', fakes=lambda: (
        (box.bin / "podman").write_text((box.bin / "podman").read_text(encoding="utf-8").replace(
            "#!/bin/sh\n", f'#!/bin/sh\necho "$*" >> "{asked}"\n', 1), encoding="utf-8")))
    assert done.returncode == 0, done.stderr
    made = [line for line in asked.read_text(encoding="utf-8").splitlines() if "jht-image-prepare" in line]
    assert len(made) == 2 and made[0].startswith("create ") and "--userns keep-id:uid=1001,gid=1001" in made[0] and made[0].endswith(" extras")
    assert made[1] == "rm -f -v jht-image-prepare"


@pytest.mark.parametrize(("words", "image"), [
    ("up -d jht-screen", "extras"), ("up -d jht-media", "extras"), ("up -d jht-login-proxy jht-login-view jht-login", "extras"),
    ("run --rm --no-deps -T jht-playwright-populate", "extras"), ("run --rm --no-deps -T --entrypoint python3 jht-login x.py", "extras"),
    ("up -d", "team"), ("up -d jht-telegram", "team"), ("run --rm jht true", ""), ("stop jht-screen", ""),
])
def test_the_image_of_the_tools_is_made_ready_before_the_containers_that_use_it(box, words, image):
    done = box.run("native", 'podman_native_prepare_image() { echo "READY $1"; }\nJHT_EXTRAS_IMAGE=extras JHT_IMAGE=team\n'
                             f'compose_file "{box.base}" {words}')
    assert done.returncode == 0, done.stderr
    assert [line for line in done.stdout.splitlines() if line.startswith("READY")] == ([f"READY {image}"] if image else [])


def test_up_on_native_linux_passes_the_base_file_then_the_override(box):
    done = box.run("native", f'compose_file "{box.base}" up -d jht')
    assert done.returncode == 0, done.stderr
    (argv,) = box.log.read_text(encoding="utf-8").splitlines()
    override = box.runtime / "docker-compose.podman-linux.yml"
    assert f"-f {box.base} -f {override} up -d jht" in argv
    assert "--podman-path" in argv and "-p jht" in argv


def test_a_missing_provider_names_the_package_to_install(box):
    done = box.run("native", f'podman_compose_binary() {{ return 1; }}; compose_file "{box.base}" ps -q', podman="5.7.0")
    assert done.returncode != 0
    assert "podman-compose" in done.stderr and "apt install podman-compose" in done.stderr


def test_a_version_below_the_minimum_says_what_was_found_and_what_is_needed(box):
    done = box.run("native", f'compose_file "{box.base}" ps -q', podman="4.9.4", compose="1.0.6")
    assert done.returncode == 1
    assert "podman >= 5.0.0" in done.stderr and "4.9.4" in done.stderr
    assert "podman-compose >= 1.1.0" in done.stderr and "1.0.6" in done.stderr
    assert not box.log.exists()  # nothing was run


def test_the_override_is_written_through_an_unpredictable_name_with_no_leftover(box):
    done = box.run("native", f'podman_native_override_ensure "{box.base}"')
    assert done.returncode == 0, done.stderr
    path = Path(done.stdout.strip())
    assert sorted(p.name for p in box.runtime.iterdir()) == ["docker-compose.podman-linux.yml", "docker-compose.yml"]
    assert path.stat().st_mode & 0o777 == 0o600
    function = re.search(r"^podman_native_override_ensure\(\) \{\n.*?^\}\n", WRAPPER.read_text(encoding="utf-8"), re.S | re.M).group(0)
    assert 'tmp="$(mktemp "$target.XXXXXX")"' in function and "$$" not in function


# ── no pod: podman refuses a per-container userns inside a pod ──
#
# The fake below behaves as podman-compose does with the keep-id override: in a pod every container
# fails with «--userns and --pod cannot be set together», and then (1.3.0 and later) `up -d` waits for
# the never-created dependency forever. Which flag turns the pod off depends on the version:
# 1.1.x reads --in-pod with Python's bool() (any non-empty string is true), from 1.2.0 «false» works
# and an empty value means the default, a pod.

PODLESS_COMPOSE = r"""#!/bin/sh
if [ "$1" = --version ]; then echo "podman-compose version {compose}"; echo "podman version 5.7.0"; exit 0; fi
printf "%s\n" "$*" >> "{log}"
pod=1
for arg in "$@"; do
  case "{compose}:$arg" in
    1.1.*:--in-pod=) pod=0 ;;
    1.1.*:--in-pod=*) pod=1 ;;
    *:--in-pod=false|*:--in-pod=0) pod=0 ;;
  esac
done
case " $* " in
  *" --dry-run "*) echo "podman create --name=jht-telegram --label io.podman.compose.config-hash=$(printf '%064d' 7) x"; echo "podman create --name=jht --label io.podman.compose.config-hash={hash} jht"; exit 0 ;;
  *" up "*)
    if [ "$pod" -eq 1 ]; then
      echo "Error: --userns and --pod cannot be set together" >&2
      echo "Error: no container with name or ID \"jht-telegram\" found: no such container" >&2
      {hang}
    fi
    echo up-done ;;
esac
exit 0
"""

HASH = "a" * 64


def _podless(box, compose: str, hang: str = "while :; do sleep 1; done") -> None:
    box.tools("5.7.0", compose)
    path = box.bin / "podman-compose"
    path.write_text(PODLESS_COMPOSE.replace("{compose}", compose).replace("{log}", str(box.log))
                    .replace("{hash}", HASH).replace("{hang}", hang), encoding="utf-8")
    path.chmod(0o755)
    if not any(Path(d, "timeout").exists() for d in ("/usr/bin", "/bin")):
        # This Mac has no coreutils `timeout`; native Linux (the only place this path runs) always has it.
        fake = box.bin / "timeout"
        fake.write_text(f"""#!{sys.executable}
import os, signal, subprocess, sys
args = sys.argv[1:]
kill_after = float(args.pop(0).split("=", 1)[1]) if args[0].startswith("--kill-after=") else 0
limit = float(args.pop(0))
child = subprocess.Popen(args, start_new_session=True)
try:
    sys.exit(child.wait(timeout=limit))
except subprocess.TimeoutExpired:
    os.killpg(child.pid, signal.SIGTERM)
    try:
        child.wait(timeout=kill_after)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        sys.exit(137)
    sys.exit(124)
""", encoding="utf-8")
        fake.chmod(0o755)


def run_podless(box, body: str, compose: str, timeout: float = 30, hang: str = "while :; do sleep 1; done"):
    # The cap at 3 s (box.run): a regression that keeps the pod ends in seconds, not at the 300 s default.
    return box.run("native", body, compose=compose, timeout=timeout, fakes=lambda: _podless(box, compose, hang))


@pytest.mark.parametrize(("compose", "flag"), [("1.1.0", "--in-pod="), ("1.1.9", "--in-pod="), ("1.2.0", "--in-pod=false"),
                                               ("1.5.0", "--in-pod=false"), ("1.12.0", "--in-pod=false")])
def test_up_runs_without_a_pod_with_the_flag_each_version_understands(box, compose, flag):
    done = run_podless(box, f'compose_file "{box.base}" up -d', compose)
    assert done.returncode == 0, done.stderr
    assert "up-done" in done.stdout and "cannot be set together" not in done.stderr
    (argv,) = box.log.read_text(encoding="utf-8").splitlines()
    # a global option: before every other argument, so before the subcommand
    assert argv.split(" ")[0] == flag


def test_every_native_call_and_the_attestation_dry_run_see_the_same_choice(box):
    done = run_podless(box, f'compose_file "{box.base}" ps -q && compose_file "{box.base}" down && '
                            f'podman_expected_config_hash "{box.base}" jht', "1.5.0")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip().splitlines()[-1] == HASH
    calls = box.log.read_text(encoding="utf-8").splitlines()
    assert len(calls) == 3 and all(call.split(" ")[0] == "--in-pod=false" for call in calls), calls
    assert "--dry-run" in calls[2]


def test_a_hung_up_is_stopped_at_the_cap_with_a_code_and_a_message(box):
    # The pod still there (a flag the version reads as «pod»), and the endless wait for the dependency after it.
    body = f'podman_native_no_pod_arg() {{ echo --in-pod=true; }}; compose_file "{box.base}" up -d; echo "exit=$?"'
    started = time.monotonic()
    done = run_podless(box, body, "1.5.0", timeout=40)
    assert time.monotonic() - started < 20
    assert "exit=124" in done.stdout, done.stdout + done.stderr
    assert "cannot be set together" in done.stderr  # what Podman said stays visible
    assert "compose_up_timeout" in done.stderr and "3s" in done.stderr


@pytest.mark.parametrize(("given", "cap"), [("", "300"), ("45", "45"), ("0", "300"), ("3601", "300"), ("12s", "300"),
                                            ("1;id", "300"), ("09", "9")])
def test_the_cap_is_300_seconds_unless_a_valid_value_is_given(box, given, cap):
    done = box.run("native", 'echo "$PODMAN_NATIVE_UP_TIMEOUT"', up_cap=f"'{given}'")
    assert done.stdout.strip() == cap, done.stderr


def test_an_up_that_fails_says_so_and_keeps_its_exit(box):
    body = f'podman_native_no_pod_arg() {{ echo --in-pod=true; }}; compose_file "{box.base}" up -d; echo "exit=$?"'
    done = run_podless(box, body, "1.2.0", hang="exit 7")
    assert "exit=7" in done.stdout, done.stdout + done.stderr
    assert "compose_up_failed" in done.stderr and "7" in done.stderr


# ── the attestation's config-hash: one per project, with the image of `up` ──
#
# podman-compose computes io.podman.compose.config-hash from the merged compose, the same for every
# container of the project; the dry-run of `up --force-recreate jht` creates jht and its dependency
# jht-telegram, so 1.5.0 prints it twice. The compose interpolates ${JHT_IMAGE:-...}: `up` runs with
# the test channel's pin (require_trusted_runtime), and the attestation must hash the same file.

DRY_RUN_COMPOSE = r"""#!/bin/sh
if [ "$1" = --version ]; then echo "podman-compose version 1.5.0"; echo "podman version 5.7.0"; exit 0; fi
printf "%s\n" "${JHT_IMAGE:-unset}" >> "{log}"
hash="$(printf '%s' "${JHT_IMAGE:-default}" | shasum -a 256 2>/dev/null | cut -c1-64)"
[ -n "$hash" ] || hash="$(printf '%s' "${JHT_IMAGE:-default}" | sha256sum | cut -c1-64)"
for line in {lines}; do
  case "$line" in
    same) echo "podman create --name=jht --label io.podman.compose.config-hash=$hash jht" ;;
    other) echo "podman create --name=jht-telegram --label io.podman.compose.config-hash={other} x" ;;
    differ) echo "podman create --name=jht --label io.podman.compose.config-hash={other} jht" ;;
  esac
done
exit 0
"""

PIN = "ghcr.io/leopu00/jht@sha256:" + "c" * 64


def _image_hash(image: str) -> str:
    import hashlib
    return hashlib.sha256(image.encode()).hexdigest()


def config_hash(box, lines: str, pin: str | None = None):
    def fakes():
        path = box.bin / "podman-compose"
        path.write_text(DRY_RUN_COMPOSE.replace("{log}", str(box.log)).replace("{lines}", lines)
                        .replace("{other}", "b" * 64), encoding="utf-8")
        path.chmod(0o755)
        if pin is not None:
            (box.runtime / "runtime-image").write_text(pin + "\n", encoding="utf-8")
    return box.run("native", f'podman_expected_config_hash "{box.base}" jht', fakes=fakes)


def test_the_same_hash_printed_for_a_service_and_its_dependency_is_one_hash(box):
    done = config_hash(box, "same same")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == _image_hash("default")


def test_the_dependency_has_its_own_hash_and_it_is_not_the_services(box):
    # podman-compose 1.6.0 hashes each service's own configuration: the dry-run of jht prints the
    # create of jht-telegram (another hash) and then the create of jht; the label of jht's container
    # is the second one
    done = config_hash(box, "other same")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == _image_hash("default")
    done = config_hash(box, "same other")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == _image_hash("default")


def test_two_different_hashes_for_the_service_are_refused(box):
    done = config_hash(box, "same differ")
    assert done.returncode == 1 and done.stdout.strip() == ""


def test_a_plan_without_the_create_of_the_service_is_refused(box):
    # a dependency's hash is never taken for the service's
    done = config_hash(box, "other")
    assert done.returncode == 1 and done.stdout.strip() == ""


def test_the_attestation_hashes_the_compose_with_the_test_channels_image(box):
    done = config_hash(box, "same same", pin=PIN)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == _image_hash(PIN)  # the hash `up` wrote, not the compose default's
    assert box.log.read_text(encoding="utf-8").splitlines() == [PIN]
    # an invalid pin is never replaced by the default: the attestation refuses
    done = config_hash(box, "same", pin="ghcr.io/someone/else:latest")
    assert done.returncode == 1 and done.stdout.strip() == ""


# ── the podman-compose JHT brings on Linux, and Podman 4.9.3 on Ubuntu 24.04 ──

NOBLE = 'ID=ubuntu\nVERSION_ID="24.04"\n'


@pytest.fixture()
def noble(box, tmp_path):
    """A 24.04, and the two files the wrapper downloads served from this disk: small ones, with their own hashes."""
    import hashlib

    (box.etc / "os-release").write_text(NOBLE, encoding="utf-8")
    (box.runtime / "bin").mkdir(mode=0o700)
    origin = tmp_path / "origin"
    origin.mkdir()
    compose = origin / "podman_compose.py"
    compose.write_text(
        "import sys\nfrom dotenv import dotenv_values\n"
        'if "--version" in sys.argv: print("podman-compose version 1.6.0"); print("podman version 4.9.3"); sys.exit(0)\n'
        f'open({str(box.log)!r}, "a").write(" ".join(sys.argv[1:]) + "\\n")\n', encoding="utf-8")
    import zipfile

    wheel = origin / "dotenv.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("dotenv/__init__.py", "def dotenv_values(*a, **k): return {}\n")
    digest = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in (compose, wheel)}
    served = (
        f'PODMAN_PRIVATE_COMPOSE_URL="{compose.as_uri()}"\nPODMAN_PRIVATE_COMPOSE_SHA256={digest[compose]}\n'
        f'PODMAN_PRIVATE_DOTENV_URL="{wheel.as_uri()}"\nPODMAN_PRIVATE_DOTENV_SHA256={digest[wheel]}\n'
    )

    def run(body: str, podman: str = "4.9.3", compose: str = "1.0.6", **extra):
        return box.run("native", served + body, podman, compose, private=True, **extra)

    return type("Noble", (), {"run": staticmethod(run), "box": box, "bin": box.runtime / "bin", "compose": compose, "wheel": wheel})


PAIR = ('podman_private_compose_ensure && podman_compose_pair_supported "$(command -v podman)" "$(podman_compose_binary)" '
        '&& podman_compose_binary || echo no')


def test_the_wrapper_brings_its_own_podman_compose_and_uses_only_that(noble):
    done = noble.run(PAIR)
    assert done.stdout.strip() == str(noble.bin / "podman-compose"), done.stderr
    assert sorted(p.name for p in noble.bin.iterdir()) == [
        "podman-compose", "podman_compose-1.6.0.py", "python_dotenv-1.0.1-py3-none-any.whl"]
    assert all(p.stat().st_mode & 0o077 == 0 for p in noble.bin.iterdir())
    up = noble.run(f'compose_file "{noble.box.base}" up -d')
    assert up.returncode == 0, up.stderr
    assert "up -d" in noble.box.log.read_text(encoding="utf-8")


@pytest.mark.parametrize(("release", "podman"), [
    ('ID=ubuntu\nVERSION_ID="24.10"\n', "4.9.3"), ('ID=linuxmint\nVERSION_ID="22"\nID_LIKE="ubuntu debian"\n', "4.9.3"),
    (NOBLE, "4.9.2"), (NOBLE, "4.3.1"),
])
def test_an_older_podman_or_another_system_is_still_refused(noble, release, podman):
    (noble.box.etc / "os-release").write_text(release, encoding="utf-8")
    done = noble.run(f'compose_file "{noble.box.base}" ps -q', podman=podman, compose="1.6.0")
    assert done.returncode == 1, done.stderr
    assert "podman >= " in done.stderr and podman in done.stderr


@pytest.mark.parametrize(("release", "podman", "system_compose"), [
    ('ID=debian\nVERSION_ID="13"\n', "5.4.2", "1.3.0"), ('ID=ubuntu\nVERSION_ID="26.04"\n', "5.7.0", "1.5.0"),
    (NOBLE, "5.4.2", "1.5.0"), (NOBLE, "4.9.3", "1.0.6"), ('ID=fedora\nVERSION_ID=43\n', "5.7.0", "1.6.0"),
])
def test_every_linux_runs_on_the_same_podman_compose_and_leaves_the_systems_alone(noble, release, podman, system_compose):
    # Debian 13: the dry run of 1.3.0 says «run» where 1.6.0 says «create», and the team was never recognised
    (noble.box.etc / "os-release").write_text(release, encoding="utf-8")
    done = noble.run(PAIR + f'; compose_file "{noble.box.base}" ps -q', podman=podman, compose=system_compose)
    assert done.stdout.split()[0] == str(noble.bin / "podman-compose"), done.stderr
    assert f"podman-compose version {system_compose}" in (noble.box.bin / "podman-compose").read_text(encoding="utf-8")
    assert "ps -q" in noble.box.log.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["podman-compose", "podman_compose-1.6.0.py", "python_dotenv-1.0.1-py3-none-any.whl"])
def test_a_changed_file_is_never_run_and_the_next_command_puts_the_right_one_back(noble, name):
    assert noble.run("podman_private_compose_ensure").returncode == 0
    mark = noble.bin.parent / "ran"
    good = (noble.bin / name).read_bytes()
    (noble.bin / name).write_bytes(f"#!/bin/sh\ntouch '{mark}'\n".encode())
    assert noble.run("podman_compose_binary").returncode == 1
    done = noble.run(f'compose_file "{noble.box.base}" ps -q')
    assert done.returncode == 0, done.stderr
    assert (noble.bin / name).read_bytes() == good and not mark.exists()


def test_a_download_with_other_bytes_is_not_kept(noble):
    noble.compose.write_text("print('something else')\n", encoding="utf-8")
    done = noble.run(f'compose_file "{noble.box.base}" ps -q')
    assert done.returncode == 127
    assert "podman-compose that JHT uses could not be downloaded" in done.stderr
    assert not list(noble.bin.iterdir()) and not noble.box.log.exists()


def test_with_the_files_there_no_network_is_needed(noble):
    assert noble.run("podman_private_compose_ensure").returncode == 0
    noble.compose.unlink()
    noble.wheel.unlink()
    assert noble.run("podman_private_compose_ensure").returncode == 0


def test_another_python_first_in_path_is_not_the_one_that_runs(noble):
    def conda():
        for name in ("python3", "python"):
            (noble.box.bin / name).write_text("#!/bin/sh\necho conda >&2\nexit 9\n", encoding="utf-8")
            (noble.box.bin / name).chmod(0o755)

    done = noble.run("export PYTHONHOME=/nonexistent PYTHONPATH=/nonexistent\n" + PAIR, fakes=conda)
    assert done.stdout.strip() == str(noble.bin / "podman-compose"), done.stderr


# ── the image is here, and copied for the user, before the cap of `up` starts ──

def _slow_podman(box, log, *, pull_rc=0, container_image="", seconds=4):
    """podman as on a slow line and a slow disk: the pull and the first mapped copy take longer than the cap of these tests (3 s)."""
    (box.bin / "podman").write_text(
        "#!/bin/sh\n"
        f'echo "$*" >> "{log}"\n'
        'case "$1 $2" in\n'
        '  "--version ") echo "podman version 5.7.0" ;;\n'
        f'  "info --format") case "$*" in *GraphRoot*) echo "{box.runtime}" ;; *) echo "true false" ;; esac ;;\n'
        f'  "image exists") [ -f "{box.runtime}/pulled" ] ;;\n'
        f'  "image inspect") echo image-id ;;\n  "container inspect") echo "{container_image}" ;;\n'
        f'  "pull "*) sleep {seconds}; [ {pull_rc} -eq 0 ] || exit {pull_rc}; touch "{box.runtime}/pulled" ;;\n'
        f'  "rmi "*) rm -f "{box.runtime}/pulled" "{box.runtime}/copied" ;;\n'
        f'  "create "*) [ -f "{box.runtime}/copied" ] || sleep {seconds}; touch "{box.runtime}/copied" ;;\n'
        "esac\n", encoding="utf-8")
    # the provider creates the container from the image: whatever is not ready yet, it waits for under the cap
    (box.bin / "podman-compose").write_text(
        '#!/bin/sh\n[ "$1" != --version ] || { echo "podman-compose version 1.5.0"; exit 0; }\n'
        f'case " $* " in *" up "*) [ -f "{box.runtime}/pulled" ] || podman pull x; podman create x ;; esac\necho "$*" >> "{box.log}"\n',
        encoding="utf-8")
    for tool in ("podman", "podman-compose"):
        (box.bin / tool).chmod(0o755)


def test_a_slow_download_and_a_slow_copy_do_not_count_as_a_service_that_does_not_start(box, tmp_path):
    log = tmp_path / "podman.log"
    done = box.run("native", f'compose_file "{box.base}" up -d', fakes=lambda: _slow_podman(box, log))
    assert done.returncode == 0, done.stdout + done.stderr
    assert "compose_up_timeout" not in done.stderr
    created = [line for line in log.read_text(encoding="utf-8").splitlines() if line.startswith("create --name jht-image-prepare")]
    assert len(created) == 1 and "--userns keep-id:uid=1001,gid=1001" in created[0]


def test_the_person_is_told_of_the_download_and_of_the_copy_once(box, tmp_path):
    log = tmp_path / "podman.log"
    body = 'podman_native_prepare_image "$DEFAULT_RUNTIME_IMAGE" say'
    done = box.run("native", body, fakes=lambda: _slow_podman(box, log, seconds=0))
    assert done.returncode == 0, done.stderr
    assert "info: Downloading the team's image" in done.stdout and "info: Preparing the image for your user" in done.stdout
    again = box.run("native", body, fakes=lambda: _slow_podman(box, log, seconds=0, container_image="image-id"))
    assert again.returncode == 0 and "info:" not in again.stdout
    # after `jht down`: no container, and the copy is there
    down = box.run("native", body, fakes=lambda: _slow_podman(box, log, seconds=0))
    assert down.returncode == 0 and "info:" not in down.stdout, down.stdout
    assert "rm -f -v jht-image-prepare" in log.read_text(encoding="utf-8"), "its anonymous volumes go with it"


@pytest.mark.parametrize(("store", "fast_rc", "expected"), [
    ("overlay true map[]", 0, ["volatile"]),
    ("overlay true map[overlay.mountopt:nodev]", 0, ["nodev,volatile"]),       # the mount options of storage.conf are kept
    ("overlay true map[]", 125, ["volatile", "slow"]),                         # refused: the copy is made as before
    ("overlay true map[overlay.mount_program:/usr/bin/fuse-overlayfs]", 0, ["slow"]),
    ("overlay true map[overlay.mountopt:nodev overlay.imagestore:/srv]", 0, ["slow"]),
    ("overlay false map[]", 0, ["slow"]),
    ("overlay <no value> map[]", 0, ["slow"]),
    ("vfs <no value> map[]", 0, ["slow"]),
], ids=["no-options", "mount-options", "refused", "mount-program", "two-options", "no-volatile", "older-podman", "vfs"])
def test_the_copy_waits_for_the_disk_once_where_podman_can(box, tmp_path, store, fast_rc, expected):
    # The copy holds Podman's storage: with a wait at every file no `jht` command answered for 12 minutes (Ubuntu 24.04, 14/12).
    log = tmp_path / "podman.log"

    def fakes():
        _slow_podman(box, log, seconds=0)
        podman = box.bin / "podman"
        podman.write_text(podman.read_text(encoding="utf-8").replace(
            'case "$1 $2" in\n',
            f'case "$*" in *GraphDriverName*) echo "{store}"; exit 0 ;; "--storage-opt "*) exit {fast_rc} ;; esac\ncase "$1 $2" in\n', 1),
            encoding="utf-8")

    done = box.run("native", 'podman_native_prepare_image "$DEFAULT_RUNTIME_IMAGE"', fakes=fakes)
    assert done.returncode == 0, done.stderr
    made = [line for line in log.read_text(encoding="utf-8").splitlines() if "create --name jht-image-prepare" in line]
    assert [line.split()[1].removeprefix("overlay.mountopt=") if line.startswith("--storage-opt ") else "slow" for line in made] == expected


def _volatile_podman(box, log, *, rmi="", container_image=""):
    """_slow_podman whose storage can be mounted volatile; every copy notes the marks that are on the disk while it runs."""
    _slow_podman(box, log, seconds=0, container_image=container_image)
    podman = box.bin / "podman"
    podman.write_text(podman.read_text(encoding="utf-8").replace('case "$1 $2" in\n', (
        'case "$*" in *GraphDriverName*) echo "overlay true map[]"; exit 0 ;;\n'
        f'  "--storage-opt "*) cat "{box.runtime}"/image-copy-open.* > "{box.runtime}/mark-seen" 2>/dev/null; exit 0 ;;\n'
        f'  "rmi "*) {rmi or ":"} ;; esac\ncase "$1 $2" in\n'), 1), encoding="utf-8")


def _prepare(box, tmp_path, boot, **fakes):
    """One preparation in the start ``boot`` of the computer ("" = its boot_id cannot be read): the result and what podman was asked."""
    log = tmp_path / "podman.log"
    log.write_text("", encoding="utf-8")
    boot_file = tmp_path / "boot_id"
    boot_file.write_text(boot and f"{boot}\n", encoding="utf-8")
    done = box.run("native", f'JHT_BOOT_ID_FILE="{boot_file}"\npodman_native_prepare_image "$DEFAULT_RUNTIME_IMAGE" say',
                   fakes=lambda: _volatile_podman(box, log, **fakes))
    asked = [" ".join(line.split()[:2]) for line in log.read_text(encoding="utf-8").splitlines()]
    return done, [line for line in asked if line.split()[0] in ("pull", "rmi", "create", "--storage-opt")]


def _open_mark(box, boot):
    """What a computer that went off in the middle of the copy leaves: the image, the copy, and the mark of that start."""
    (box.runtime / "pulled").touch()
    number = subprocess.run(["cksum"], input=f"example.invalid/jht@sha256:{'0' * 64}".encode(), capture_output=True, check=True)
    mark = box.runtime / f"image-copy-open.{number.stdout.split()[0].decode()}"
    mark.write_text(f"{boot}\n", encoding="utf-8")
    return mark


def _marks(box):
    return list(box.runtime.glob("image-copy-open.*"))


FAST = "--storage-opt overlay.mountopt=volatile"
linux_sync = pytest.mark.skipif(os.uname().sysname != "Linux", reason="the mark is written out with the sync of Linux")


@linux_sync
def test_the_fast_copy_is_made_under_a_mark_that_goes_when_it_is_on_the_disk(box, tmp_path):
    done, asked = _prepare(box, tmp_path, "start-1")
    assert done.returncode == 0 and asked == ["pull -q", FAST], done.stderr
    assert (box.runtime / "mark-seen").read_text(encoding="utf-8") == "start-1\n" and not _marks(box)
    assert "The computer went off" not in done.stdout


@linux_sync
def test_a_copy_the_computer_went_off_on_is_thrown_away_and_made_again(box, tmp_path):
    # Mounted volatile, what was not yet written out is lost with the power, and Podman would take the copy as it is, files empty.
    _open_mark(box, "start-1")
    done, asked = _prepare(box, tmp_path, "start-2")
    assert done.returncode == 0, done.stderr
    assert "info: The computer went off while JHT was preparing the team's image" in done.stdout
    assert asked == ["rmi -f", "pull -q", FAST] and not _marks(box)


@linux_sync
def test_a_command_stopped_in_the_same_start_throws_nothing_away_and_closes_the_mark(box, tmp_path):
    _open_mark(box, "start-1")
    # even with the container of the team already there: killed between the copy and its `sync`, then started again
    done, asked = _prepare(box, tmp_path, "start-1", container_image="image-id")
    assert done.returncode == 0 and asked == [FAST] and not _marks(box), done.stderr


def test_a_copy_that_cannot_be_thrown_away_starts_nothing_and_says_what_to_do(box, tmp_path):
    mark = _open_mark(box, "start-1")
    done, asked = _prepare(box, tmp_path, "start-2", rmi="exit 125")
    assert done.returncode == 1 and asked == ["rmi -f"] and mark.exists()
    assert "image_redo_failed:" in done.stderr and "jht uninstall --confirm" in done.stderr


def test_without_a_mark_on_the_disk_the_copy_is_the_slow_one(box, tmp_path):
    done, asked = _prepare(box, tmp_path, "")
    assert done.returncode == 0 and asked == ["pull -q", "create --name"], done.stderr


def test_a_download_that_fails_says_so_and_starts_nothing(box, tmp_path):
    log = tmp_path / "podman.log"
    done = box.run("native", f'compose_file "{box.base}" up -d', fakes=lambda: _slow_podman(box, log, pull_rc=125, seconds=0))
    assert done.returncode == 1
    assert "image_download_failed: The team's image could not be downloaded" in done.stderr
    assert not _marks(box), "nothing was downloaded: nothing to make again"
    assert not box.log.exists()


def test_reading_commands_prepare_nothing(box, tmp_path):
    log = tmp_path / "podman.log"
    for words in ("ps -q", "down", "stop jht"):
        assert box.run("native", f'compose_file "{box.base}" {words}', fakes=lambda: _slow_podman(box, log, seconds=0)).returncode == 0
    assert not [line for line in log.read_text(encoding="utf-8").splitlines() if line.split()[0] in ("pull", "create", "image")]
