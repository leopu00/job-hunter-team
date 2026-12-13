"""After the switch of the tools the wrapper expects the image of after it, not the one of when it started (JHT-T346).

A core install runs on the core image: the wrapper selects it when it starts and exports JHT_IMAGE, and the container is recognised
by the image the compose resolves with it. The switch takes the core tier away. The wrapper of an open `jht team chat` then starts a
fresh one, which inherited JHT_IMAGE: no container was ever the expected one, and the chat waited three minutes and closed («this chat
has closed», seen on a Mac on 28/11). A command that had waited for the switch to end (`jht team status`) advised a down and an up.

The functions are the wrapper's own; `container_up` is a stand-in that recognises the container as the attestation does, by the image.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "scripts" / "jht-wrapper.sh"
sys.path.insert(0, str(ROOT / "tests"))
from wrapper_texts import say_functions  # noqa: E402

CORE = "sha256:" + "b" * 64
PIN = "ghcr.io/leopu00/jht@sha256:" + "c" * 64
NAMES = ("runtime_selected_image", "require_trusted_runtime", "team_chat_ended_by_switch", "wait_for_tools_switch",
         "team_chat_through_switch", "team_chat_through_update", "ensure_up")


def _functions() -> str:
    text = WRAPPER.read_text(encoding="utf-8")
    found = [re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", text, re.S | re.M).group(0) for name in NAMES]
    select = re.search(r"^runtime_image_select\(\) \{\n.*?^\}\n", text, re.S | re.M)
    return "".join(found + ([select.group(0)] if select else []))


def _run(tmp_path, call: str, *, tier: bool = True, pin: bool = False, **env):
    """A wrapper that has read its runtime, then `call`. The fresh wrapper writes which image it was given."""
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    (runtime / "runtime-integrity").write_text("x\n", encoding="utf-8")
    if tier:
        (runtime / "runtime-tier").write_text("core\n", encoding="utf-8")
    if pin:
        (runtime / "runtime-image").write_text(PIN + "\n", encoding="utf-8")
    fresh = tmp_path / "fresh.sh"
    fresh.write_text('echo "fresh image=${JHT_IMAGE-unset}"\n', encoding="utf-8")
    body = ("set -euo pipefail\n" + say_functions("en") + 'info() { printf "%s\\n" "$*" >&2; }\nerr() { printf "%s\\n" "$*" >&2; }\n'
            f'RUNTIME_DIR="{runtime}"\nRUNTIME_MANIFEST="{runtime}/runtime-integrity"\nRUNTIME_TIER_FILE="{runtime}/runtime-tier"\n'
            f'RUNTIME_IMAGE_PIN="{runtime}/runtime-image"\nCORE_IMAGE_DIGEST="{CORE}"\nWRAPPER_PATH="{fresh}"\nCONTAINER_SERVICE=jht\n'
            'runtime_bundle_trusted() { :; }\nruntime_image_pin_value() { cat "$RUNTIME_IMAGE_PIN"; }\ndocker_reachable() { :; }\n'
            'stale_config_hint() { :; }\nteam_stopped_by_person() { return 1; }\nerr_unattestable() { echo "unattestable" >&2; }\n'
            'tools_job_back() { :; }\n'
            # the container of now: the core image while the tier file is there, the full one after the switch
            'container_up() {\n  local now=full\n  [ ! -f "$RUNTIME_TIER_FILE" ] || now="ghcr.io/leopu00/jht@$CORE_IMAGE_DIGEST"\n'
            '  [ "${JHT_IMAGE:-full}" = "$now" ]\n}\n'
            + _functions() + "require_trusted_runtime\n" + call)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("JHT_")}
    return subprocess.run(["bash", "-c", body], capture_output=True, text=True, timeout=60, env={**clean, **env})


SWITCHED = 'rm -f "$RUNTIME_TIER_FILE"\n'


def test_the_chat_the_switch_ended_comes_back_on_the_full_image(tmp_path):
    done = _run(tmp_path, SWITCHED + "team_chat_through_switch team chat assistente\n")
    assert done.returncode == 0 and done.stdout == "fresh image=unset\n", done.stdout + done.stderr


def test_the_chat_an_update_ended_comes_back_on_the_image_of_now(tmp_path):
    # the tools arrived while the engine was away; container_up of the wrapper of before is made to answer, as it is not the matter here
    done = _run(tmp_path, SWITCHED + "container_up() { :; }\nteam_chat_through_update team chat assistente\n")
    assert done.returncode == 0 and done.stdout == "fresh image=unset\n", done.stdout + done.stderr


def test_a_command_that_waited_for_the_switch_recognises_the_full_container(tmp_path):
    # the switch is on while the command waits: the tier goes, the full container starts, the marker goes
    call = ('sleep 20 >/dev/null 2>&1 &\njob=$!\necho "$job" > "$RUNTIME_DIR/.tools-switching"\n'
            '( sleep 1; rm -f "$RUNTIME_TIER_FILE" "$RUNTIME_DIR/.tools-switching" ) &\n'
            'ensure_up && echo "attached image=${JHT_IMAGE-unset}"\nkill "$job"\n')
    done = _run(tmp_path, call)
    assert done.returncode == 0 and done.stdout == "attached image=unset\n", done.stdout + done.stderr
    assert "unattestable" not in done.stderr


@pytest.mark.parametrize("through", ["team_chat_through_switch", "container_up() { :; }\nteam_chat_through_update"])
def test_the_pin_of_the_test_channel_and_the_image_of_the_person_stay(tmp_path, through):
    pinned = _run(tmp_path, f"{through} team chat assistente\n", tier=False, pin=True)
    assert pinned.stdout == f"fresh image={PIN}\n", pinned.stdout + pinned.stderr
    other = tmp_path / "other"
    other.mkdir()
    own = _run(other, f"{through} team chat assistente\n", tier=False, JHT_IMAGE="localhost/jht:mine")
    assert own.stdout == "fresh image=localhost/jht:mine\n", own.stdout + own.stderr


def test_the_core_image_is_still_the_one_expected_before_the_switch(tmp_path):
    done = _run(tmp_path, 'container_up && echo "image=$JHT_IMAGE"\n', JHT_IMAGE="something-else")
    assert done.stdout == f"image=ghcr.io/leopu00/jht@{CORE}\n", done.stdout + done.stderr
