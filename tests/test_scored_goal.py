"""Explicit goals replace the sourcing cap while all spending controls remain independent."""
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared/skills"))
import first_run
import pi_cost_snapshot
import scored_goal


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("JHT_HOME", str(tmp_path))
    monkeypatch.setenv("JHT_LANG", "en")
    monkeypatch.delenv("JHT_DB", raising=False)
    (tmp_path / "state").mkdir()
    with sqlite3.connect(tmp_path / "jobs.db") as db:
        db.execute("CREATE TABLE scores(position_id INTEGER)")
        db.execute("CREATE TABLE position_state_transitions(from_state TEXT,to_state TEXT,ts TEXT,by_agent TEXT)")
        db.executemany("INSERT INTO scores VALUES (?)", [(n,) for n in range(100)])
        db.executemany("INSERT INTO position_state_transitions VALUES (NULL,'new',datetime('now'),'scout-1')", [()] * 50)
    (tmp_path / "state/first-run.json").write_text(json.dumps({"phase": "burst", "scored_at_start": 100,
        "scout_cap_first_pass": 50, "burst_started_at": datetime.now(timezone.utc).isoformat()}))
    return tmp_path


def add(home, count):
    with sqlite3.connect(home / "jobs.db") as db:
        top = db.execute("SELECT MAX(position_id) FROM scores").fetchone()[0] or 0
        db.executemany("INSERT INTO scores VALUES (?)", [(top + n + 1,) for n in range(count)])


def test_first_run_scores_count_but_existing_scores_do_not_and_goal_overrides_full_cap(home):
    add(home, 19)
    assert first_run.sourcing_cap()["reached"]
    goal = scored_goal.set_goal(home, 30, time.time())
    assert goal["ok"] and goal["produced"] == 19
    assert first_run.sourcing_cap() is None
    add(home, 11)
    assert scored_goal.read(home)["produced"] == 30
    assert first_run.sourcing_cap()["reached"]


@pytest.mark.parametrize("target", [None, True, "30", 0, -1, 2.5])
def test_invalid_goals_cannot_lift_the_existing_cap(home, target):
    assert not scored_goal.set_goal(home, target, time.time())["ok"]
    assert first_run.sourcing_cap()["cap"] == 50


def test_corrupt_goal_or_unreadable_database_keeps_the_cap_and_never_claims_zero(home):
    path = home / scored_goal.FILE
    path.write_text("{")
    assert scored_goal.read(home)["state"] == "unknown"
    assert first_run.sourcing_cap()["reached"]
    scored_goal.set_goal(home, 30, time.time())
    (home / "jobs.db").unlink()
    assert scored_goal.read(home)["state"] == "unknown"
    assert not (home / "jobs.db").exists(), "read-only count never creates an empty database"


@pytest.mark.parametrize("record", ["{", "{}", "[]", '{"scored_at_start": null}'])
def test_unreadable_first_run_does_not_write_a_goal(home, record):
    (home / "state/first-run.json").write_text(record)
    assert not scored_goal.set_goal(home, 30, time.time())["ok"]
    assert not (home / scored_goal.FILE).exists()


def test_no_progress_stops_after_thirty_active_minutes_and_pauses_do_not_eat_the_period(home):
    at = time.time()
    scored_goal.set_goal(home, 30, at)
    scored_goal.advance(home, at, True)
    assert scored_goal.advance(home, at + 1000, True)["state"] == "active"
    scored_goal.advance(home, at + 1001, False)
    scored_goal.advance(home, at + 10_000, False)
    scored_goal.advance(home, at + 10_001, True)
    assert scored_goal.advance(home, at + 10_802, True)["state"] == "stalled"
    assert first_run.sourcing_cap()["reached"]


def test_new_score_resets_no_progress_period_and_decreasing_count_is_unknown(home):
    at = time.time()
    scored_goal.set_goal(home, 30, at)
    scored_goal.advance(home, at, True)
    scored_goal.advance(home, at + 1700, True)
    add(home, 1)
    assert scored_goal.advance(home, at + 1750, True)["idle_seconds"] == 0
    assert scored_goal.advance(home, at + 3450, True)["state"] == "active"
    with sqlite3.connect(home / "jobs.db") as db:
        db.execute("DELETE FROM scores")
    assert scored_goal.read(home)["state"] == "unknown"


def test_goal_cli_is_real_and_clear_restores_original_cap(home, capsys):
    assert first_run.main(["goal", "--scored", "30"]) == 0
    assert json.loads(capsys.readouterr().out)["sourcing_policy"] == "replaces_first_pass_cap"
    assert first_run.main(["goal-status"]) == 0
    assert json.loads(capsys.readouterr().out)["target"] == 30
    assert first_run.main(["goal-clear"]) == 0
    assert first_run.sourcing_cap()["cap"] == 50


def test_expiring_goal_pause_cannot_wake_a_stalled_team_or_wake_on_an_unreadable_goal(home, monkeypatch):
    import standby
    calls = []
    at = time.time()
    scored_goal.set_goal(home, 1, at)
    add(home, 1)
    monkeypatch.setattr(standby, "status", lambda: {"state": "expired", "requested_by": "scored_goal"})
    monkeypatch.setattr(standby, "enter", lambda **kwargs: calls.append(kwargs))
    api = SimpleNamespace(_path=lambda key: home)
    scored_goal.keep_paused(api)
    assert len(calls) == 1 and calls[0]["manual"] is True
    (home / scored_goal.FILE).write_text("{")
    scored_goal.keep_paused(api)
    assert len(calls) == 2
    scored_goal.clear(home)
    scored_goal.keep_paused(api)
    assert len(calls) == 2, "explicitly clearing the goal stops renewal, without waking the team here"


def test_goal_stops_through_existing_pause_gate_before_any_notice(home, monkeypatch):
    import pi_spend_cap
    import standby
    events = []
    at = time.time()
    scored_goal.set_goal(home, 1, at)
    add(home, 1)
    monkeypatch.setattr(standby, "status", lambda: {"active": False})
    monkeypatch.setattr(standby, "enter", lambda **kwargs: events.append(("gate", kwargs)))
    monkeypatch.setattr(pi_spend_cap, "_tell", lambda *args, **kwargs: events.append(("notice", args[3])))
    api = SimpleNamespace(_path=lambda key: home if key == "JHT_HOME" else home / "logs/daily-halt.flag",
        time=SimpleNamespace(time=lambda: at + 60), _daily_halt_active=lambda: False,
        _esc_all_sessions=lambda: events.append(("esc",)), _read_config_json=lambda: {})
    scored_goal.step(api, SimpleNamespace(within_hours=True, state={}))
    assert [e[0] for e in events] == ["gate", "esc", "notice"]
    assert events[0][1]["manual"] is True
    assert "1" in events[2][1] and "unknown" in events[2][1]


def test_spending_stop_reports_nineteen_of_thirty_and_measured_five_dollars_without_raising_budget(home, monkeypatch):
    import pi_spend_cap
    import standby
    at = time.time()
    add(home, 19)
    scored_goal.set_goal(home, 30, at)
    (home / "logs").mkdir()
    (home / "logs/daily-halt.flag").write_text(json.dumps({"reason": "pi_spend_cap", "halted_at": at}))
    (home / "state/spend-now.json").write_text(json.dumps({"at": at, "spent_usd": 5}))
    notices = []
    monkeypatch.setattr(standby, "status", lambda: {"active": False})
    monkeypatch.setattr(pi_spend_cap, "_tell", lambda *args, **kwargs: notices.append(args[3]))
    api = SimpleNamespace(_path=lambda key: home if key == "JHT_HOME" else home / "logs/daily-halt.flag",
        time=SimpleNamespace(time=lambda: at), _daily_halt_active=lambda: True, _read_config_json=lambda: {})
    scored_goal.step(api, SimpleNamespace(within_hours=True, state={}))
    assert len(notices) == 1 and all(s in notices[0] for s in ("19", "30", "5.00 USD"))
    assert not (home / "jht.config.json").exists()


def test_pi_snapshot_reads_existing_numbers_suppresses_warning_and_does_not_invent_missing_agent(home):
    import uncounted_usage
    at = time.time()
    path = home / "logs/token-meter-state.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"updated_at": datetime.fromtimestamp(at, timezone.utc).isoformat(),
        "window_hours": 5, "pi": {"agents": {"scout-1": {"cost": 0.5}, "analista-1": {"cost": 0}}}}))
    snapshot = pi_cost_snapshot.read(home, at)
    assert pi_cost_snapshot.agent(snapshot, "SCOUT-1")["pi_cost_usd"] == 0.5
    assert pi_cost_snapshot.agent(snapshot, "analista-1")["pi_cost_usd"] == 0
    assert pi_cost_snapshot.agent(snapshot, "scorer-1") == {}
    assert uncounted_usage.declared_gap(home) is None
    assert pi_cost_snapshot.read(home, at + 901) is None
    path.write_text("{")
    assert pi_cost_snapshot.read(home) is None


def test_all_seven_languages_have_numbers_unknown_and_stall_question(home, monkeypatch):
    import scored_goal_text
    for language in ("en", "it", "de", "es", "fr", "hu", "pt"):
        monkeypatch.setenv("JHT_LANG", language)
        goal = {"produced": 19, "target": 30, "state": "stalled"}
        text = scored_goal_text.sentence({}, goal, 5)
        assert "19" in text and "30" in text and "5" in text and "?" in text
        assert "0.00" not in scored_goal_text.sentence({}, goal, None)
