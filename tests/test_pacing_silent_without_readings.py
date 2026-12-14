"""The pacing bridge gives no turn to the Sentinella when there is nothing to read (JHT-T383).

With every agent on pi, or an API key, the provider reports no usage: every row of the series is NO-QUOTA, and the tick of the
pacing was «tick skipped reason=insufficient_samples», sent to the Sentinella every 15 minutes: up to 96 turns of the model a day.
"""

from __future__ import annotations

import importlib.util
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

BRIDGE = Path(__file__).resolve().parents[1] / ".launcher" / "pacing-bridge.py"


@pytest.fixture()
def pacing(tmp_path, monkeypatch):
    (tmp_path / "logs").mkdir()
    monkeypatch.setenv("JHT_HOME", str(tmp_path))
    spec = importlib.util.spec_from_file_location("pacing_bridge_silent", BRIDGE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert str(module.SENTINEL_JSONL).startswith(str(tmp_path) + os.sep)   # never the series of the person
    return module


def _series(module, rows):
    now = datetime.now(timezone.utc)
    module.SENTINEL_JSONL.parent.mkdir(parents=True, exist_ok=True)
    module.SENTINEL_JSONL.write_text("".join(
        json.dumps({"ts": (now - timedelta(minutes=5 * i + 1)).isoformat(), **row}) + "\n" for i, row in enumerate(rows)),
        encoding="utf-8")


def _one_turn_of_the_loop(module, monkeypatch, tick=None):
    """One tick of the real loop: what went to the Sentinella, and what stayed in the mailbox."""
    sent, mailbox, sleeps = [], [], []

    def sleep(_seconds):
        sleeps.append(1)
        if len(sleeps) > 1:
            raise KeyboardInterrupt   # the second tick: enough

    monkeypatch.setattr(module.time, "sleep", sleep)
    monkeypatch.setattr(module, "next_quarter", lambda now=None: datetime.now(timezone.utc) + timedelta(minutes=15))
    for name, value in {
        "_load_helpers": lambda: (None, None, None), "_load_working_hours": lambda: None, "_load_target_helpers": lambda: (None, None),
        "acquire_singleton_lock": lambda: None, "write_state": lambda *a, **k: None, "_standby_active": lambda: False,
        "_burn_intent_active": lambda: False, "_daily_halt_active": lambda: False, "write_agent_usage_table": lambda *a: None,
        "_pace_shadow_log": lambda *a: None, "send_to_capitano": lambda msg: sent.append(msg) or 0,
        "append_to_mailbox": lambda msg, **k: mailbox.append((k["kind"], k["delivered_via_tmux"])),
    }.items():
        monkeypatch.setattr(module, name, value)
    if tick is not None:
        monkeypatch.setattr(module, "compute_tick", lambda *a, **k: tick)
    with pytest.raises(KeyboardInterrupt):
        module.loop()
    return sent, mailbox


@pytest.mark.parametrize("rows", [[], [{"status": "NO-QUOTA", "reason": "no_quota_data:harness_pi"}] * 3])
def test_no_reading_of_the_usage_gives_no_turn_to_the_sentinella(pacing, monkeypatch, rows):
    _series(pacing, rows)
    sent, mailbox = _one_turn_of_the_loop(pacing, monkeypatch)
    assert sent == []
    assert mailbox == [("skip", False)]   # the skipped tick is still on file for whoever looks


@pytest.mark.parametrize("tick,kind", [
    ({"ok": False, "error": "pipeline_stalled", "usage_now": 10}, "stalled"),
    ({"ok": False, "error": "effective_window_too_short"}, "skip"),
])
def test_the_ticks_with_readings_still_reach_the_sentinella(pacing, monkeypatch, tick, kind):
    monkeypatch.setattr(pacing, "format_message", lambda d: "[BRIDGE PACING] " + d["error"])
    sent, mailbox = _one_turn_of_the_loop(pacing, monkeypatch, tick=tick)
    assert sent == ["[BRIDGE PACING] " + tick["error"]] and mailbox == [(kind, True)]
