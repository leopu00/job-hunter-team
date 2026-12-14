"""An open `jht team chat` waits as long as the switch of the tools goes on, and says so (JHT-T346).

On a slow disk the switch lasted thirteen minutes: the chat had said «a couple of minutes» and «it comes back by itself», stopped
waiting after five, and closed asking the person to open it again.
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
from wrapper_texts import LANGUAGES, catalog, say_functions  # noqa: E402

NAMES = ("team_chat_ended_by_switch", "wait_for_tools_switch", "team_chat_through_switch")


def _run(tmp_path, call: str, ends_after: int, **env):
    """`call` while a switch goes on for `ends_after` seconds of the wrapper's clock (its `sleep` only counts them)."""
    text = WRAPPER.read_text(encoding="utf-8")
    parts = "".join(re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", text, re.S | re.M).group(0) for name in NAMES)
    fresh = tmp_path / "fresh.sh"
    fresh.write_text('echo "fresh after $(cat "$CLOCK") s"\n', encoding="utf-8")
    (tmp_path / "clock").write_text("0", encoding="utf-8")
    (tmp_path / ".tools-switching").write_text(f"{os.getpid()}\n", encoding="utf-8")
    body = ("set -euo pipefail\n" + say_functions("en") + 'info() { printf "%s\\n" "$*" >&2; }\n'
            f'RUNTIME_DIR="{tmp_path}"\nWRAPPER_PATH="{fresh}"\nexport CLOCK="{tmp_path}/clock"\n'
            'sleep() {\n  local now=$(( $(cat "$CLOCK") + $1 ))\n  echo "$now" > "$CLOCK"\n'
            f'  [ "$now" -lt {ends_after} ] || rm -f "$RUNTIME_DIR/.tools-switching"\n}}\n' + parts + call)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("JHT_")}
    return subprocess.run(["bash", "-c", body], capture_output=True, text=True, timeout=100, env={**clean, **env})


def test_the_chat_waits_for_a_switch_of_thirteen_minutes(tmp_path):
    done = _run(tmp_path, "team_chat_through_switch team chat assistente\n", 796)
    assert done.returncode == 0 and done.stdout == "fresh after 796 s\n", done.stdout + done.stderr


def test_the_chat_says_it_is_still_waiting(tmp_path):
    done = _run(tmp_path, "team_chat_through_switch team chat assistente\n", 796)
    still = catalog("en")["wrapper.tools.chat_still_switching"]
    assert done.stderr.count(still) == 4, done.stderr      # every three minutes


def test_a_quick_switch_says_nothing_more(tmp_path):
    done = _run(tmp_path, "team_chat_through_switch team chat assistente\n", 60)
    assert done.stdout == "fresh after 60 s\n" and len(done.stderr.strip().splitlines()) == 1, done.stderr


def test_the_wait_of_the_chat_still_has_an_end(tmp_path):
    done = _run(tmp_path, "team_chat_through_switch team chat assistente\n", 10 ** 6)
    assert done.stdout == "fresh after 1800 s\n", done.stdout + done.stderr


@pytest.mark.parametrize("mode", ["", "quiet"])
def test_a_command_keeps_its_five_minutes(tmp_path, mode):
    done = _run(tmp_path, f'wait_for_tools_switch {mode}\necho "after $(cat "$CLOCK") s"\n', 10 ** 6)
    assert done.stdout == "after 300 s\n", done.stdout + done.stderr


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_notice_promises_no_couple_of_minutes_to_a_slow_disk(lang):
    texts = catalog(lang)
    word = {"en": "slow disk", "it": "disco lento", "de": "langsamen Festplatte", "es": "disco lento", "fr": "disque lent",
            "hu": "Lassú lemezen", "pt": "disco lento"}[lang]
    for key in ("wrapper.tools.chat_reconnecting", "wrapper.tools.chat_still_switching", "wrapper.tools.switch_wait"):
        assert word.lower() in texts[key].lower(), (lang, key)
