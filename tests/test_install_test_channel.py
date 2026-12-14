"""Test channel of install.sh and of the host wrapper.

A desktop test build installs one commit's files and one image digest:
`install.sh --source-sha <40 hex> --image <ref> --expected-image-digest
sha256:<64>`. The installer refuses an image whose RepoDigests do not carry
the digest, pins the canonical ref in the host runtime under the integrity
manifest, and every later `jht` runs exactly that image with no environment
variable. A production install drops the pin.
"""

import hashlib
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from private_podman_compose import served_from_disk


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "scripts" / "install.sh"
WRAPPER = ROOT / "scripts" / "jht-wrapper.sh"
SHA = "b" * 40
DIGEST = "sha256:" + "a" * 64
OTHER_DIGEST = "sha256:" + "c" * 64
PINNED = f"ghcr.io/leopu00/jht@{DIGEST}"
TAG = "ghcr.io/leopu00/jht:master-arthur"
RAW = f"https://raw.githubusercontent.com/leopu00/job-hunter-team/{SHA}"


def _fake_bin(tmp_path: Path, repo_digests: str, *, pull_ok: bool = True) -> Path:
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    curl = fake_bin / "curl"
    # Serves the files of this checkout as if they were raw/<SHA>/<path>.
    curl.write_text(
        "#!/usr/bin/env bash\n"
        "set -eu\n"
        "out=''; url=''\n"
        'while [ $# -gt 0 ]; do\n'
        '  case "$1" in -o) out="$2"; shift 2 ;; -*) shift ;; *) url="$1"; shift ;; esac\n'
        "done\n"
        # the podman-compose of the wrapper, from this disk: not one of the files of the commit
        'case "$url" in file://*) cp "${url#file://}" "$out"; exit 0 ;; esac\n'
        'printf \'%s\\n\' "$url" >> "$JHT_TEST_CURL_LOG"\n'
        f'case "$url" in {RAW}/*) ;; *) exit 22 ;; esac\n'
        f'src="$JHT_TEST_REPO/${{url#{RAW}/}}"\n'
        '[ -f "$src" ] || exit 22\n'
        'if [ -n "$out" ]; then cat "$src" > "$out"; else cat "$src"; fi\n',
        encoding="utf-8",
    )
    curl.chmod(0o755)
    docker = fake_bin / "docker"
    docker.write_text(
        "#!/usr/bin/env bash\n"
        "set -eu\n"
        'printf \'JHT_IMAGE=%s %s\\n\' "${JHT_IMAGE:-}" "$*" >> "$JHT_TEST_DOCKER_LOG"\n'
        'case "$1" in\n'
        f"  pull) exit {0 if pull_ok else 1} ;;\n"
        f"  image) printf '%s' {shlex.quote(repo_digests)} ;;\n"
        # rootless and local, as the wrapper asks a native Podman before anything
        "  info) printf 'true false\\n' ;;\n"
        "  --version) printf 'podman version 5.7.0\\n' ;;\n"
        "esac\n"
        # no container of the team yet: `jht up` creates it with compose
        "true\n",
        encoding="utf-8",
    )
    docker.chmod(0o755)
    # Since 0.4 the engine is Podman (rootless on Linux): the same stand-in answers as podman, and the
    # wrapper reaches it through the JHT shim. The real podman of the computer is never called.
    podman = fake_bin / "podman"
    podman.write_text(docker.read_text(encoding="utf-8"), encoding="utf-8")
    podman.chmod(0o755)
    compose = fake_bin / "podman-compose"
    compose.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "${1:-}" = --version ]; then echo "podman-compose version 1.6.0"; echo "podman version 5.7.0"; exit 0; fi\n'
        'printf \'JHT_IMAGE=%s compose %s\\n\' "${JHT_IMAGE:-}" "$*" >> "$JHT_TEST_DOCKER_LOG"\n',
        encoding="utf-8",
    )
    compose.chmod(0o755)
    return fake_bin


def _checkout(tmp_path: Path, fake_bin: Path) -> Path:
    """The files of this checkout, with the wrapper that takes the stand-in podman-compose as the one it downloads."""
    repo = tmp_path / "checkout"
    (repo / "scripts").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "docker-compose.yml", repo / "docker-compose.yml")
    for script in (ROOT / "scripts").glob("*.sh"):
        shutil.copy(script, repo / "scripts" / script.name)
    wrapper = repo / "scripts" / "jht-wrapper.sh"
    wrapper.write_text(served_from_disk(wrapper.read_text(encoding="utf-8"), tmp_path / "origin", fake_bin / "podman-compose"),
                       encoding="utf-8")
    return repo


def _env(tmp_path: Path, fake_bin: Path) -> dict[str, str]:
    home = tmp_path / "home"
    (home / ".jht").mkdir(parents=True, exist_ok=True)
    runtime = (tmp_path / "rt").resolve()
    return {
        **{k: v for k, v in os.environ.items() if not k.startswith("JHT_")},
        "HOME": str(home),
        "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
        "JHT_RUNTIME_DIR": str(runtime),
        "JHT_BIN_DIR": str((tmp_path / "wbin").resolve()),
        "JHT_TEST_REPO": str(_checkout(tmp_path, fake_bin)),
        "JHT_TEST_CURL_LOG": str(tmp_path / "curl.log"),
        "JHT_TEST_DOCKER_LOG": str(tmp_path / "docker.log"),
    }


def _install(env: dict[str, str], *args: str) -> subprocess.CompletedProcess:
    # Only the steps of the test channel on a VPS (Linux, rootless Podman): the image check,
    # then publication.
    script = (
        f"JHT_INSTALLER_SOURCE_ONLY=1 . {shlex.quote(str(INSTALLER))} {' '.join(map(shlex.quote, args))}\n"
        'OS=linux; DOCKER_CLI="$(command -v docker)"\n'
        "verify_test_image\n"
        "download_runtime_files\n"
    )
    return subprocess.run(
        ["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30
    )


def _channel(image: str = TAG, digest: str = DIGEST) -> list[str]:
    return ["--source-sha", SHA, "--image", image, "--expected-image-digest", digest]


@pytest.mark.parametrize(
    "args",
    [
        ["--source-sha", SHA],
        ["--source-sha", SHA, "--image", TAG],
        _channel()[:2] + ["--image", TAG, "--expected-image-digest", "sha256:short"],
        ["--source-sha", "B" * 40, "--image", TAG, "--expected-image-digest", DIGEST],
        _channel(image=f"ghcr.io/leopu00/jht@{OTHER_DIGEST}"),
        _channel(image="ghcr.io/someone/jht:master-arthur"),
        _channel(image="ghcr.io/leopu00/jht:bad tag"),
        _channel() + ["--no-docker"],
    ],
)
def test_partial_or_malformed_channel_is_refused_before_any_io(tmp_path, args):
    fake_bin = _fake_bin(tmp_path, f"{PINNED}\n")
    env = _env(tmp_path, fake_bin)

    result = subprocess.run(
        ["bash", str(INSTALLER), *args],
        env=env, capture_output=True, text=True, timeout=30,
    )

    assert result.returncode == 2, result.stdout + result.stderr
    assert not (tmp_path / "curl.log").exists()
    assert not (tmp_path / "docker.log").exists()
    assert not Path(env["JHT_RUNTIME_DIR"]).exists()


def test_image_without_the_expected_digest_publishes_nothing(tmp_path):
    fake_bin = _fake_bin(tmp_path, f"ghcr.io/leopu00/jht@{OTHER_DIGEST}\n")
    env = _env(tmp_path, fake_bin)

    result = _install(env, *_channel())

    assert result.returncode != 0
    assert "nothing was installed" in result.stderr
    assert not Path(env["JHT_RUNTIME_DIR"]).exists()
    assert not (tmp_path / "curl.log").exists()


def test_channel_installs_the_commit_files_and_pins_the_digest(tmp_path):
    fake_bin = _fake_bin(tmp_path, f"ghcr.io/other/x@{OTHER_DIGEST}\n{PINNED}\n")
    env = {**_env(tmp_path, fake_bin), "JHT_RAW_BASE": "https://example.invalid/elsewhere"}

    result = _install(env, *_channel())

    assert result.returncode == 0, result.stdout + result.stderr
    urls = (tmp_path / "curl.log").read_text(encoding="utf-8").split()
    assert urls and all(u.startswith(RAW + "/") for u in urls), urls
    assert not any("api.github.com" in u for u in urls)
    runtime = Path(env["JHT_RUNTIME_DIR"])
    pin = runtime / "runtime-image"
    assert pin.read_text(encoding="utf-8") == PINNED + "\n"
    assert pin.stat().st_mode & 0o777 == 0o600
    manifest = (runtime / ".runtime-integrity").read_text(encoding="utf-8")
    assert f"runtime-image={hashlib.sha256(pin.read_bytes()).hexdigest()}" in manifest.splitlines()
    docker_log = (tmp_path / "docker.log").read_text(encoding="utf-8")
    assert f"pull {TAG}" in docker_log


def _nothing_published(env: dict[str, str]) -> None:
    runtime = Path(env["JHT_RUNTIME_DIR"])
    for name in ("docker-compose.yml", "host-setup.sh", ".runtime-integrity", "runtime-image"):
        assert not (runtime / name).exists(), name
    assert not (Path(env["JHT_BIN_DIR"]) / "jht").exists()


def test_a_commit_that_does_not_exist_publishes_nothing(tmp_path):
    # raw.githubusercontent.com answers 404 for a commit nobody pushed: the
    # install stops at the first download, with no runtime half published.
    fake_bin = _fake_bin(tmp_path, f"{PINNED}\n")
    env = _env(tmp_path, fake_bin)
    missing = "c" * 40

    result = _install(env, "--source-sha", missing, "--image", TAG, "--expected-image-digest", DIGEST)

    assert result.returncode != 0
    urls = (tmp_path / "curl.log").read_text(encoding="utf-8").split()
    assert urls and all(f"/{missing}/" in url for url in urls), urls
    _nothing_published(env)


def test_network_down_at_the_image_pull_publishes_nothing(tmp_path):
    fake_bin = _fake_bin(tmp_path, f"{PINNED}\n", pull_ok=False)
    env = _env(tmp_path, fake_bin)

    result = _install(env, *_channel())

    assert result.returncode != 0
    assert "Cannot pull the test image" in result.stderr
    assert not (tmp_path / "curl.log").exists()
    _nothing_published(env)


def _installed(tmp_path: Path) -> tuple[dict[str, str], Path]:
    fake_bin = _fake_bin(tmp_path, f"{PINNED}\n")
    env = _env(tmp_path, fake_bin)
    result = _install(env, *_channel())
    assert result.returncode == 0, result.stdout + result.stderr
    (tmp_path / "docker.log").unlink()
    wrapper = Path(env["JHT_BIN_DIR"]) / "jht"
    return env, wrapper


def _run_wrapper(env: dict[str, str], wrapper: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(wrapper), *args],
        env={**env, "JHT_WRAPPER_PATH": str(wrapper)},
        capture_output=True, text=True, timeout=30,
    )


# The installed wrapper runs on the host: on a Linux server it is rootless Podman (here the stand-in); a Mac would
# be a Podman machine, which is not what this file stands for.
LINUX_SERVER = pytest.mark.skipif(sys.platform != "linux", reason="the wrapper on a Linux server: rootless Podman")


@LINUX_SERVER
@pytest.mark.parametrize("shell_override", [None, "ghcr.io/leopu00/jht:latest"])
def test_installed_wrapper_runs_the_pinned_image_without_environment(tmp_path, shell_override):
    env, wrapper = _installed(tmp_path)
    # Even an explicit override from the shell loses against the pin.
    if shell_override:
        env["JHT_IMAGE"] = shell_override

    up = _run_wrapper(env, wrapper, "up")

    log = tmp_path / "docker.log"
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    compose_calls = [line for line in calls if " compose " in f" {line} "]
    assert compose_calls, up.stdout + up.stderr + " | ".join(c.split(" ", 1)[-1] for c in calls)
    assert all(line.startswith(f"JHT_IMAGE={PINNED} ") for line in compose_calls), compose_calls


@LINUX_SERVER
@pytest.mark.parametrize("tamper", ["content", "removed", "symlink", "noncanonical"])
def test_tampered_pin_stops_before_docker(tmp_path, tamper):
    env, wrapper = _installed(tmp_path)
    pin = Path(env["JHT_RUNTIME_DIR"]) / "runtime-image"
    if tamper == "content":
        pin.write_text(f"ghcr.io/leopu00/jht@{OTHER_DIGEST}\n", encoding="utf-8")
    elif tamper == "noncanonical":
        # Even with a matching manifest only the canonical by-digest ref passes.
        pin.write_text("ghcr.io/someone/jht:latest\n", encoding="utf-8")
        manifest = Path(env["JHT_RUNTIME_DIR"]) / ".runtime-integrity"
        lines = [
            line for line in manifest.read_text(encoding="utf-8").splitlines()
            if not line.startswith("runtime-image=")
        ]
        lines.append(f"runtime-image={hashlib.sha256(pin.read_bytes()).hexdigest()}")
        manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    elif tamper == "removed":
        pin.unlink()
    else:
        target = tmp_path / "elsewhere"
        target.write_text(pin.read_text(encoding="utf-8"), encoding="utf-8")
        pin.unlink()
        pin.symlink_to(target)

    result = _run_wrapper(env, wrapper, "up")

    assert result.returncode != 0
    log = tmp_path / "docker.log"
    assert not log.exists() or " compose " not in log.read_text(encoding="utf-8")


@LINUX_SERVER
def test_upgrade_refuses_a_test_channel_install(tmp_path):
    env, wrapper = _installed(tmp_path)

    result = _run_wrapper(env, wrapper, "upgrade", "--json")

    assert result.returncode != 0
    assert "canale di test" in result.stdout + result.stderr



@LINUX_SERVER
@pytest.mark.parametrize("as_json", [True, False])
def test_upgrade_check_on_a_test_channel_install_is_an_answer_not_a_failure(tmp_path, as_json):
    # A check changes nothing: it answers that this install is updated by reinstalling, with rc 0, and never says
    # «non completato» nor «ripristinato» (nothing was done, nothing was restored).
    env, wrapper = _installed(tmp_path)

    result = _run_wrapper(env, wrapper, "upgrade", "--check", *(["--json"] if as_json else []))

    out = result.stdout + result.stderr
    assert result.returncode == 0, out
    assert "canale di test" in out and "reinstallando" in out
    assert "non completato" not in out and "ripristinato" not in out and "Aggiornamento completato" not in out
    if as_json:
        import json
        answer = json.loads(result.stdout)
        assert answer["ok"] is True and answer["changed"] is False and answer["phase"] == "check"
        assert answer["rolledBack"] is False

def test_production_install_drops_an_earlier_pin(tmp_path):
    env, _ = _installed(tmp_path)
    runtime = Path(env["JHT_RUNTIME_DIR"])
    assert (runtime / "runtime-image").exists()

    prod = {**env, "JHT_RAW_BASE": RAW}
    result = _install(prod)

    assert result.returncode == 0, result.stdout + result.stderr
    assert not (runtime / "runtime-image").exists()
    assert "runtime-image=" not in (runtime / ".runtime-integrity").read_text(encoding="utf-8")


def test_image_is_verified_before_anything_is_published():
    source = INSTALLER.read_text(encoding="utf-8")
    main = source[source.index("main_docker() {") : source.index("main_native() {")]

    assert main.index("verify_docker_works") < main.index("verify_test_image")
    assert main.index("verify_test_image") < main.index("download_runtime_files")


def _fake_podman(fake_bin: Path, repo_digests: str) -> None:
    podman = fake_bin / "podman"
    podman.write_text(
        "#!/usr/bin/env bash\n"
        "set -eu\n"
        'printf \'%s\\n\' "$*" >> "$JHT_TEST_PODMAN_LOG"\n'
        '[ "$1" = --connection ] || exit 64\n'
        'case "$3" in\n'
        "  pull) exit 0 ;;\n"
        f"  image) printf '%s' {shlex.quote(repo_digests)} ;;\n"
        "  *) exit 64 ;;\n"
        "esac\n",
        encoding="utf-8",
    )
    podman.chmod(0o755)


@pytest.mark.parametrize("machine_digests, accepted", [(f"{PINNED}\n", True), (f"ghcr.io/leopu00/jht@{OTHER_DIGEST}\n", False)])
def test_on_the_mac_podman_path_the_image_is_checked_inside_the_jht_machine(tmp_path, machine_digests, accepted):
    # The Podman path leaves DOCKER_CLI at "docker": a Docker that happens to
    # be installed (this fake one answers with the right digest) must not
    # decide. The pull and the RepoDigests check go to the JHT machine.
    fake_bin = _fake_bin(tmp_path, f"{PINNED}\n")
    _fake_podman(fake_bin, machine_digests)
    env = {**_env(tmp_path, fake_bin), "JHT_TEST_PODMAN_LOG": str(tmp_path / "podman.log")}
    args = " ".join(map(shlex.quote, ["--runtime", "podman", *_channel()]))
    script = (
        f"JHT_INSTALLER_SOURCE_ONLY=1 . {shlex.quote(str(INSTALLER))} {args}\n"
        'OS=macos; DOCKER_CLI=docker\n'
        "verify_test_image\n"
    )

    result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30)

    assert (result.returncode == 0) is accepted, result.stdout + result.stderr
    calls = (tmp_path / "podman.log").read_text(encoding="utf-8").splitlines()
    assert calls[0] == f"--connection jht-podman pull {TAG}"
    assert calls[1].startswith("--connection jht-podman image inspect ")
    assert not (tmp_path / "docker.log").exists()
