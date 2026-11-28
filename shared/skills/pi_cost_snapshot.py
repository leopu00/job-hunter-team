"""Read the already-counted pi spending of the meter's window. Never recount sessions."""
import math
import time
from datetime import datetime
from pathlib import Path

from plain_file import read_json


def read(home, now=None):
    try:
        path = Path(home) / "logs/token-meter-state.json"
        data = read_json(path, max_size=1024 * 1024)
        at = datetime.fromisoformat(data["updated_at"]).timestamp()
        if not -60 <= (time.time() if now is None else now) - at <= 900:
            return None
        agents = data["pi"]["agents"]
        hours = data["window_hours"]
        if (not isinstance(agents, dict) or isinstance(hours, bool) or not isinstance(hours, (int, float))
                or not math.isfinite(hours) or hours <= 0):
            return None
        costs = {}
        for name, value in agents.items():
            usd = value.get("cost") if isinstance(value, dict) else None
            if (isinstance(name, str) and isinstance(usd, (int, float)) and not isinstance(usd, bool)
                    and math.isfinite(usd) and usd >= 0):
                costs[name.lower()] = usd
        return {"agents": costs, "at": at, "hours": hours}
    except Exception:
        return None


def agent(snapshot, name):
    if snapshot is None or name.lower() not in snapshot["agents"]:
        return {}
    return {"pi_cost_usd": snapshot["agents"][name.lower()], "pi_cost_at": snapshot["at"],
            "pi_cost_hours": snapshot["hours"]}
