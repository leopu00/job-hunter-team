#!/usr/bin/env python3
"""`jht login chatgpt` of this checkout, run with the Pi of the published images.

The unit tests use an invented Pi; docker.yml asks the images it builds, but only when it builds them. This takes the core and the full
image of release/runtime-image.v1.json, puts the sign-in of this checkout over theirs (read only, no network, the user of the image) and
runs cli/src/auth/chatgpt-login-check.js: the code must be shown and the credential saved, against an invented network.

Before that the same check runs on the sign-in the image carries: it decides nothing, it says whether the published image has the defect.

Usage: chatgpt_login_in_image.py [IMAGE...]
Exit 0 when the sign-in of this checkout works in every image.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = "/app"
CHECK = "cli/src/auth/chatgpt-login-check.js"
SIGN_IN = "cli/src/auth/chatgpt-login.js"
# Where the sign-in and all it imports are: whole folders, because a shorter list broke at each new module of theirs. No package of
# npm is in it, so the checkout is enough.
PARTS = ("cli/src", "cli/wizard", "shared")


def published_images() -> list[str]:
    pin = json.loads((ROOT / "release" / "runtime-image.v1.json").read_text(encoding="utf-8"))
    return [f"{pin['repository']}@{pin[key]}" for key in ("core_digest", "digest")]


def run(image: str, mounts: dict[str, Path], *command: str) -> subprocess.CompletedProcess:
    binds = [word for target, source in mounts.items() for word in ("-v", f"{source}:{APP}/{target}:ro")]
    return subprocess.run(["docker", "run", "--rm", "--network", "none", *binds, "--entrypoint", command[0], image, *command[1:]],
                          capture_output=True, text=True, timeout=180)


def sign_in_of_the_image(image: str) -> str:
    own = run(image, {}, "cat", f"{APP}/{SIGN_IN}")
    if own.returncode != 0:
        return f"not read: {own.stderr.strip()}"
    with tempfile.TemporaryDirectory() as folder:
        # The check imports loadProvider, which the older images do not export: the word is added, nothing else.
        Path(folder, "chatgpt-login.js").write_text(
            own.stdout.replace("\nasync function loadProvider(", "\nexport async function loadProvider("), encoding="utf-8")
        Path(folder, "chatgpt-login-check.js").write_text((ROOT / CHECK).read_text(encoding="utf-8"), encoding="utf-8")
        for path in (Path(folder), *Path(folder).iterdir()):
            path.chmod(0o755)
        result = run(image, {"cli/src/auth": Path(folder)}, "node", f"{APP}/{CHECK}")
    return (result.stdout + result.stderr).strip()


def main(images: list[str]) -> int:
    broken = 0
    for image in images or published_images():
        subprocess.run(["docker", "pull", "--quiet", image], check=True, timeout=900)
        print(f"== {image}\nthe sign-in it carries: {sign_in_of_the_image(image)}")
        result = run(image, {part: ROOT / part for part in PARTS}, "node", f"{APP}/{CHECK}")
        print(f"the sign-in of this checkout: {(result.stdout + result.stderr).strip()}", flush=True)
        if result.returncode != 0 or "CHATGPT_LOGIN_OK" not in result.stdout:
            print(f"FAIL [chatgpt-login] {image}")
            broken += 1
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
