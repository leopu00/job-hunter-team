#!/usr/bin/env python3
"""The two containers the wrapper starts with a small /tmp, on the real Docker and on the real Podman.

The tests of the wrapper use an invented engine, and with it green the relay died at its start on every Podman: Podman copies the /tmp of
the image into the small one the wrapper gives. This builds an image with the sign-in of this checkout over the published core one, and with
the functions of scripts/jht-wrapper.sh starts the relay, sends it a return of the browser from this computer and reads it back, then makes
the inventory of the old Telegram tokens, without which `jht upgrade` goes back to the version before.

Usage: chatgpt_relay_real_engines.py [ENGINE...]   (docker and podman when none is named)
Exit 0 when both work on every engine.
"""
from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chatgpt_login_in_image import APP, PARTS, ROOT, published_images  # noqa: E402

TAG = "localhost/jht-relay-check:latest"
STATE = "s" * 43
RETURN = f"http://127.0.0.1:1455/auth/callback?code=synthetic&client_id=synthetic&state={STATE}"
HARNESS = r"""
set -euo pipefail
warn() { printf '%s\n' "$*" >&2; }
jht_say() { printf '%s ' "$@"; }
CHATGPT_RELAY="jht-chatgpt-check-$$"
trap 'chatgpt_relay_stop' EXIT
chatgpt_relay_start || { echo "the relay did not start"; exit 1; }
docker exec "$CHATGPT_RELAY" node "$CHATGPT_LOGIN_HELPER" --arm "$STATE"
curl -fsS --max-time 10 "$RETURN" >/dev/null
docker exec "$CHATGPT_RELAY" node "$CHATGPT_LOGIN_HELPER" --relay-read
"""


INVENTORY = r"""
set -euo pipefail
telegram_image() { printf '%s\n' "$IMAGE"; }
host_data_dirs_supported() { return 0; }
telegram_legacy inventory assistente && echo "inventory made"
"""


def telegram_functions() -> str:
    source = (ROOT / "scripts" / "jht-wrapper.sh").read_text(encoding="utf-8")
    return source[source.index("telegram_legacy() {"):source.index("read_hidden_tty() {")]


def inventory(folder: Path, runtime: str) -> subprocess.CompletedProcess:
    home = folder / "jht-home"
    home.mkdir(exist_ok=True)
    env = {**os.environ, "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}", "CONTAINER_RUNTIME": runtime, "JHT_HOME_HOST": str(home),
           "IMAGE": TAG}
    return subprocess.run(["bash", "-c", telegram_functions() + INVENTORY], env=env, capture_output=True, text=True, timeout=180)


def wrapper_functions() -> str:
    source = (ROOT / "scripts" / "jht-wrapper.sh").read_text(encoding="utf-8")
    return source[source.index("CHATGPT_LOGIN_HELPER="):source.index("chatgpt_bridge_watch() {")]


def relay(folder: Path, team: str, runtime: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}", "CONTAINER_RUNTIME": runtime, "ATTESTED_CONTAINER_ID": team,
           "STATE": STATE, "RETURN": RETURN}
    return subprocess.run(["bash", "-c", wrapper_functions() + HARNESS], env=env, capture_output=True, text=True, timeout=180)


def check(engine: str) -> bool:
    def run(*words: str, **options) -> str:
        return subprocess.run([engine, *words], check=True, stdout=subprocess.PIPE, text=True, timeout=1200, **options).stdout.strip()

    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        context = folder / "context"
        for part in PARTS:
            shutil.copytree(ROOT / part, context / part, ignore=shutil.ignore_patterns("node_modules"))
        (context / "Dockerfile").write_text(
            f"FROM {published_images()[0]}\n" + "".join(f"COPY {part} {APP}/{part}\n" for part in PARTS), encoding="utf-8")
        run("build", "--quiet", "--tag", TAG, str(context))
        # The wrapper always says `docker`: with Podman it is a shim of that name, as here.
        shim = folder / "docker"
        shim.write_text(f'#!/bin/sh\nexec {shutil.which(engine)} "$@"\n', encoding="utf-8")
        shim.chmod(0o755)
        team = run("run", "--detach", "--rm", "--network", "none", "--entrypoint", "sleep", TAG, "900")
        try:
            result = relay(folder, team, engine)
            came_back = result.returncode == 0 and result.stdout == base64.urlsafe_b64encode(RETURN.encode()).decode().rstrip("=")
            print(f"== {engine}: {'RELAY_OK' if came_back else 'RELAY_FAILED ' + result.stdout + result.stderr}", flush=True)
            if engine == "podman":
                # It decides nothing: it says whether the image still needs the option that only Podman has.
                bare = relay(folder, team, "docker")
                print(f"   without notmpcopyup: {'starts' if bare.returncode == 0 else 'does not start'}", flush=True)
            telegram = inventory(folder, engine)
            made = telegram.returncode == 0 and telegram.stdout == "inventory made\n"
            print(f"   {engine}: {'INVENTORY_OK' if made else 'INVENTORY_FAILED ' + telegram.stdout + telegram.stderr}", flush=True)
            return came_back and made
        finally:
            run("stop", "--time", "1", team)


if __name__ == "__main__":
    sys.exit(0 if all([check(engine) for engine in sys.argv[1:] or ["docker", "podman"]]) else 1)
