"""Pi dollars are already counted; CLI account-quota percentages cannot be inferred from session files.

Only flag a missing spending snapshot when recent pi session files exist. A fresh
meter snapshot is sufficient and suppresses the warning; never add to its total.
An unreadable session tree is unknown, never an empty tree.
"""

from __future__ import annotations

import os
from pathlib import Path

# Same folder as jht_pi_agent_dir in .launcher/spawn-lib.sh, plus pi's own
# default `sessions` subfolder.
PI_SESSIONS = (".pi", "agent", "sessions")
NOTE = ("Pi spending is counted by the model-usage ledger, separately from account quota. "
        "The spending snapshot is unavailable; account quota cannot be inferred from pi sessions.")



def pi_sessions(jht_home: Path, since_ts: float | None = None) -> int:
    """How many pi session files changed since `since_ts` (all when None)."""
    root = Path(jht_home).joinpath(*PI_SESSIONS)
    count = 0
    # os.walk on a missing or unreadable folder yields nothing: 0, not an error.
    def unreadable(error):
        raise error
    for folder, _dirs, files in os.walk(root, onerror=unreadable):
        for name in files:
            if not name.endswith(".jsonl"):
                continue
            if since_ts is not None:
                try:
                    if os.stat(os.path.join(folder, name)).st_mtime < since_ts:
                        continue
                except OSError:
                    raise
            count += 1
    return count


def declared_gap(jht_home: Path, since_ts: float | None = None) -> dict | None:
    """`{"pi_sessions": N, "note": ...}` when pi worked in the window, else None."""
    from pi_cost_snapshot import read
    if read(jht_home) is not None:
        return None  # the existing ledger snapshot already supplies the numbers
    try:
        count = pi_sessions(jht_home, since_ts)
    except FileNotFoundError:
        return None
    except OSError:
        return {"pi_sessions": None, "note": "Pi session availability is unknown. " + NOTE}
    if count == 0:
        return None
    return {"pi_sessions": count, "note": NOTE}
