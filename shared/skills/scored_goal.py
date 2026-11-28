"""An explicit scored-position goal replaces the first-pass sourcing limit, never the spending brake.

The baseline is the first run's recorded count (including its work when the goal
is declared later). Existing scores are excluded. Thirty active minutes without
a new score close the goal and require another decision from the person.
Only local reads: no model calls, no new spending ledger.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
from pathlib import Path

from plain_file import read_json

FILE = Path("state/scored-goal.json")
STALL_SECONDS = 1800


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def _write(home, data):
    path = Path(home) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(".%s.%d.tmp" % (path.name, os.getpid()))
    try:
        with tmp.open("x", encoding="utf-8") as handle:
            json.dump(data, handle)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _count(home, conn=None):
    own = conn is None
    if own:
        path = Path(os.environ.get("JHT_DB") or Path(home) / "jobs.db")
        conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    try:
        return int(conn.execute("SELECT COUNT(DISTINCT position_id) FROM scores").fetchone()[0])
    finally:
        if own:
            conn.close()


def read(home, conn=None):
    """Absent, unknown or a validated goal with its observed progress. Unknown never opens the sourcing gate."""
    try:
        data = read_json(Path(home) / FILE, max_size=8192)
    except FileNotFoundError:
        return {"state": "absent"}
    except Exception as error:
        return {"state": "unknown", "reason": type(error).__name__}
    try:
        if (not isinstance(data, dict) or not _integer(data.get("target")) or data["target"] < 1
                or not _integer(data.get("baseline")) or not _integer(data.get("last_count"))
                or data["last_count"] < data["baseline"]
                or not all(_number(data.get(k)) for k in ("set_at", "checked_at", "idle_seconds"))
                or not isinstance(data.get("was_running"), bool)
                or data.get("state") not in ("active", "reached", "stalled")):
            raise ValueError("invalid goal")
        scored = _count(home, conn)
        if scored < data["baseline"] or scored < data["last_count"]:
            raise ValueError("score count decreased")
        produced = scored - data["baseline"]
        state = "reached" if produced >= data["target"] else data["state"]
        return dict(data, state=state, produced=produced, observed_count=scored,
                    sourcing_policy="replaces_first_pass_cap")
    except Exception as error:
        return {"state": "unknown", "reason": type(error).__name__}


def set_goal(home, target, now):
    if not _integer(target) or target < 1:
        return {"ok": False, "reason": "scored goal must be a positive integer"}
    try:
        count = _count(home)
        try:
            first = read_json(Path(home) / "state/first-run.json", max_size=65536)
            baseline = first["scored_at_start"]
        except FileNotFoundError:
            baseline = count
        if not _integer(baseline) or baseline > count:
            raise ValueError("first-run baseline is unknown")
        _write(home, {"target": target, "baseline": baseline, "last_count": count,
                      "set_at": now, "checked_at": now, "idle_seconds": 0,
                      "was_running": False, "state": "active"})
        result = read(home)
        return dict(result, ok=result["state"] in ("active", "reached", "stalled"))
    except Exception as error:
        return {"ok": False, "state": "unknown", "reason": type(error).__name__}


def clear(home):
    (Path(home) / FILE).unlink(missing_ok=True)
    return {"ok": True, "state": "absent"}


def advance(home, now, running):
    goal = read(home)
    if goal["state"] not in ("active", "reached", "stalled"):
        return goal
    if goal["state"] == "active":
        if goal["observed_count"] > goal["last_count"]:
            goal["idle_seconds"] = 0
        elif running and goal.get("was_running"):
            goal["idle_seconds"] += max(0, now - goal["checked_at"])
        if goal["idle_seconds"] >= STALL_SECONDS:
            goal["state"] = "stalled"
    goal.update(last_count=goal.pop("observed_count"), checked_at=now, was_running=running)
    _write(home, goal)
    return goal


def keep_paused(api):
    """Hold finished goals before any ordinary wake; an expired technical pause is renewed without model calls."""
    try:
        goal = read(api._path("JHT_HOME"))
        if goal["state"] not in ("reached", "stalled", "unknown"):
            return
        import standby
        pause = standby.status()
        renew = pause.get("requested_by") == "scored_goal" and pause.get("state") == "expired"
        stop = goal["state"] in ("reached", "stalled") and pause.get("active") is False
        if renew or stop:
            standby.enter(reason="scored goal awaiting a decision", by="scored_goal", mode=standby.MODE_PAUSE, manual=True)
            if stop and not renew:
                api._esc_all_sessions()
    except Exception as error:
        print("[bridge V6] WARN scored goal pause: %s" % type(error).__name__)


def step(api, run):
    """Stop first, then notify through the existing deterministic delivery path. Spending stops always win."""
    try:
        import pi_spend_cap
        from scored_goal_text import sentence
        home, now = api._path("JHT_HOME"), api.time.time()
        if read(home)["state"] not in ("active", "reached", "stalled"):
            return
        import standby
        pause = standby.status()
        paused = pause.get("active") is not False or pause.get("state") in ("invalid", "unknown")
        running = not api._daily_halt_active() and not paused and getattr(run, "within_hours", True)
        goal = advance(home, now, running)
        if goal["state"] not in ("active", "reached", "stalled"):
            return
        flag = read_json(api._path("DAILY_HALT_FLAG"), max_size=65536) if api._daily_halt_active() else {}
        stopped = goal["state"] in ("reached", "stalled")
        if stopped and not paused:
            standby.enter(reason="scored goal: " + goal["state"], by="scored_goal",
                          mode=standby.MODE_PAUSE, manual=True)
            api._esc_all_sessions()
        if not stopped and not flag:
            return
        # The existing spending snapshot is authoritative. A missing/stale figure is said as unknown, never zero.
        usd = None
        try:
            snap = read_json(Path(home) / "state/spend-now.json", max_size=65536)
            if _number(snap.get("at")) and 0 <= now - snap["at"] <= 120:
                usd = snap.get("spent_usd")
                if not _number(usd):
                    usd = None
        except Exception:
            pass
        text = sentence(api._read_config_json(), goal, usd)
        pi_spend_cap._tell(api, run, "goal:%s:%s" % (goal["set_at"], goal["state"]),
                           text, text, pi_spend_cap.quota_data._notify_user, assistant=True)
    except Exception as error:
        print("[bridge V6] WARN scored goal: %s" % type(error).__name__)
