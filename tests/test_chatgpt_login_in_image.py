"""scripts/ci/chatgpt_login_in_image.py fails when the sign-in of the checkout fails, whatever the one of the image does."""
import importlib.util
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("chatgpt_login_in_image", ROOT / "scripts" / "ci" / "chatgpt_login_in_image.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)
pytestmark = pytest.mark.skipif(os.name == "nt", reason="a fake docker in sh; the job runs on Linux")

# The first check is on the sign-in the image carries (one mount), the second on the checkout (several).
DOCKER = r"""#!/bin/sh
echo "$*" >> "$FAKE_LOG"
case "$*" in
  pull*) exit 0 ;;
  *"--entrypoint cat"*) printf 'x\nasync function loadProvider() {}\n'; exit 0 ;;
  *:/app/shared:ro*) [ "$NEW" = ok ] && echo CHATGPT_LOGIN_OK && exit 0 ;;
  *) [ "$OLD" = ok ] && echo CHATGPT_LOGIN_OK && exit 0 ;;
esac
echo "CHATGPT_LOGIN_FAILED: no module" >&2; exit 1
"""


@pytest.mark.parametrize("old, new, code", [("broken", "ok", 0), ("ok", "broken", 1), ("ok", "ok", 0)])
def test_the_checkout_decides_and_the_image_is_reported(tmp_path, monkeypatch, capsys, old, new, code):
    docker = tmp_path / "docker"
    docker.write_text(DOCKER, encoding="utf-8")
    docker.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    for key, value in (("FAKE_LOG", str(tmp_path / "log")), ("OLD", old), ("NEW", new)):
        monkeypatch.setenv(key, value)
    assert script.main([]) == code
    said = capsys.readouterr().out
    assert said.count("the sign-in it carries: CHATGPT_LOGIN_" + ("OK" if old == "ok" else "FAILED")) == 2
    runs = [line for line in (tmp_path / "log").read_text().splitlines() if line.startswith("run")]
    assert len(runs) == 6 and all("--network none" in line for line in runs)


def test_the_images_are_the_core_and_the_full_one_of_the_release():
    pin = json.loads((ROOT / "release" / "runtime-image.v1.json").read_text(encoding="utf-8"))
    assert script.published_images() == [f"ghcr.io/leopu00/jht@{pin['core_digest']}", f"ghcr.io/leopu00/jht@{pin['digest']}"]
    assert all((ROOT / part).is_dir() for part in script.PARTS)
