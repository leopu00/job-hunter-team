"""The usage pi writes in its session files: tokens, cache and cost, per call to the model.

An agent on the pi harness (JHT_AGENT_HARNESS_<ROLE>=pi, see .launcher/spawn-lib.sh) writes one jsonl per session under
`$JHT_HOME/.pi/agent/sessions/--<cwd>--/<timestamp>_<id>.jsonl` (pi's own layout, grouped by working directory). The first
line is the header (`{"type":"session","version":3,"cwd":...}`), then one line per entry; every call to the model is an
assistant message that carries its own `usage`:

  {"type":"message","timestamp":"2026-11-09T10:52:19.587Z","message":{"role":"assistant","model":"...","durationMs":4339,
   "usage":{"input":3,"output":121,"cacheRead":0,"cacheWrite":13772,"reasoning":26,"totalTokens":13896,
            "cost":{"total":0.035888,"totalFromProvider":false}}}}

Read from pi 1.5.0 sessions (the format of its docs/session-format.md, version 3). Things worth knowing:
  * `output` already includes `reasoning`: do not add it again.
  * With OpenAI, `cacheWrite` is the `cache_write_tokens` that OpenAI itself reports (the part of the prompt written to
    the cache by this call), `cacheRead` its `cached_tokens`, and `input` the rest. OpenAI's pricing page (read 09/11)
    has a column "30m write" at 1.25x the input price (terra 2.50 vs 2.00 USD per 1M), and pi sends no cache option, so
    the default 30-minute retention applies: pi's price for the write is OpenAI's. `cost.total` is still pi's own
    computation (`totalFromProvider: false`): it knows nothing of the long-context tier (above 272k input tokens) nor of
    a web search fee. OUR exact cost is the token meter's `state["cost"]`, from the shared price list (model_pricing.py).
  * The `system` message of a session is huge (the whole prompt and the tool schemas): only assistant lines are parsed.

Pure reading: nothing is written, a missing or unreadable folder is "no usage", a half-written last line is skipped.
The state of the agent (running, idle, blocked) is read elsewhere (agent_pi_log.py); this file is for the meters.

Web search: pi does not price the fee of a search call (the hosted search tool of the provider: OpenAI, Anthropic, Z.ai;
the fee of each in shared/config/model-prices.json). The extension shared/runtime/pi-harness/web-search.js writes, at the
end of a turn that searched, a custom entry `{"type":"custom","customType":"jht-web-search","data":{"searches":n,
"provider":p}}` in the same session file,
and once per session a `jht-web-search-status` entry saying whether the search is on for that provider (and why not).
`search_events` reads the first, `web_search_status` the second. The tokens of the search results are already in the
call's own `usage`.
"""

from __future__ import annotations

import json
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path

SESSIONS = (".pi", "agent", "sessions")
SEARCH_CALL_USD = 0.01  # OpenAI pricing page, 09/11: 10 USD / 1000 calls for the reasoning models


def search_fee(provider) -> float:
    """The fee of one web search of `provider` (pi's name: openai, anthropic, zai), from the one price list
    (shared/config/model-prices.json, `web_search_per_call`). A provider without a fee there, or a list that cannot be
    read, costs SEARCH_CALL_USD a search: the spending brake must never count a search as free."""
    try:
        import model_pricing  # same folder; imported here so a broken price list never stops reading the sessions
        book = model_pricing.load_prices()
        fee = (book.get(model_pricing.PROVIDER_OF.get(provider, provider)) or {}).get("web_search_per_call")
        return float(fee) if fee is not None else SEARCH_CALL_USD
    except Exception:  # noqa: BLE001 — the fallback is the point
        return SEARCH_CALL_USD
SEARCH_ENTRY = "jht-web-search"
STATUS_ENTRY = "jht-web-search-status"
TOKEN_FIELDS = ("input", "output", "cache_read", "cache_write", "reasoning")


def sessions_root(jht_home) -> Path:
    return Path(jht_home).joinpath(*SESSIONS)


def _unread(problems, error):
    """Note in `problems` (a list, or None when the caller does not ask) what could not be read. A file or a folder that is not
    there is not a problem: nothing was ever written, or it was removed."""
    if problems is not None and not isinstance(error, FileNotFoundError):
        problems.append("%s: %s" % (type(error).__name__, getattr(error, "filename", None) or error))


def iter_session_files(root, since_ts=None, problems=None):
    """The `.jsonl` files under `root` modified at or after `since_ts` (all when None), oldest first. What could not be looked at
    is skipped, and noted in `problems` when a list is given."""
    found = []
    for folder, _dirs, names in os.walk(root, onerror=lambda error: _unread(problems, error)):  # a missing folder yields nothing
        for name in names:
            if not name.endswith(".jsonl"):
                continue
            path = Path(folder) / name
            try:
                mtime = path.stat().st_mtime
            except OSError as error:
                _unread(problems, error)
                continue
            if since_ts is None or mtime >= since_ts:
                found.append((mtime, path))
    return [path for _mtime, path in sorted(found)]


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        return 0
    return value


def _epoch(stamp) -> float | None:
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None


def _header(path: Path, problems=None) -> dict:
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            first = json.loads(handle.readline())
    except (OSError, ValueError) as error:
        if isinstance(error, OSError):
            _unread(problems, error)
        return {}
    return first if isinstance(first, dict) and first.get("type") == "session" else {}


def agent_of(header) -> str | None:
    """The agent's folder name from the header's working directory (`.../agents/scout-1` -> `scout-1`)."""
    cwd = header.get("cwd") if isinstance(header, dict) else None
    name = Path(cwd).name.lower() if isinstance(cwd, str) and cwd.strip("/") else ""
    return name or None


def _event(entry, session, agent):
    message = entry.get("message") if isinstance(entry, dict) else None
    if entry.get("type") != "message" or not isinstance(message, dict) or message.get("role") != "assistant":
        return None
    usage = message.get("usage")
    if not isinstance(usage, dict):
        return None
    moment = _epoch(entry.get("timestamp"))
    if moment is None:
        return None
    cost = usage.get("cost") if isinstance(usage.get("cost"), dict) else {}
    return {
        "ts": moment, "session": session, "agent": agent, "model": str(message.get("model") or ""),
        "provider": str(message.get("provider") or ""),
        "input": _number(usage.get("input")), "output": _number(usage.get("output")),
        "cache_read": _number(usage.get("cacheRead")), "cache_write": _number(usage.get("cacheWrite")),
        "reasoning": _number(usage.get("reasoning")), "cost": float(_number(cost.get("total"))),
        "cost_from_provider": cost.get("totalFromProvider") is True,
        "duration_ms": _number(message.get("durationMs")),
    }


def _scan(jht_home, since_ts, needle, problems=None):
    """(entry, session, agent) for every line of the sessions touched since `since_ts` that contains `needle` and parses.
    The huge system line is never parsed: it holds neither needle. A file that cannot be opened is skipped, and noted in
    `problems` when a list is given."""
    for path in iter_session_files(sessions_root(jht_home), since_ts, problems):
        header = _header(path, problems)
        session, agent = str(header.get("id") or path.stem), agent_of(header)
        try:
            handle = path.open(encoding="utf-8", errors="replace")
        except OSError as error:
            _unread(problems, error)
            continue
        with handle:
            for line in handle:
                if needle not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:  # the line pi is writing right now
                    continue
                if isinstance(entry, dict):
                    yield entry, session, agent


def usage_events(jht_home, since_ts=None, problems=None) -> list[dict]:
    """One event per call to the model whose assistant message is stamped at or after `since_ts`, oldest first. `problems`: a list
    that receives what could not be read, for the caller that must tell «nothing spent» from «not read» (the spending brake)."""
    events = []
    for entry, session, agent in _scan(jht_home, since_ts, '"usage"', problems):
        event = _event(entry, session, agent)
        if event and (since_ts is None or event["ts"] >= since_ts):
            events.append(event)
    return sorted(events, key=lambda event: event["ts"])


def error_events(jht_home, since_ts=None) -> list[dict]:
    """One event per call that ended in an error (`stopReason` "error"): `{ts, session, agent, provider, model, message}`,
    oldest first. `message` is what the provider answered, cut to 400 characters; nothing of the request is in it."""
    events = []
    for entry, session, agent in _scan(jht_home, since_ts, '"errorMessage"'):
        message = entry.get("message") if entry.get("type") == "message" else None
        if not isinstance(message, dict) or message.get("role") != "assistant" or message.get("stopReason") != "error":
            continue
        moment = _epoch(entry.get("timestamp"))
        if moment is None or (since_ts is not None and moment < since_ts):
            continue
        events.append({"ts": moment, "session": session, "agent": agent, "provider": str(message.get("provider") or ""),
                       "model": str(message.get("model") or ""), "message": str(message.get("errorMessage") or "")[:400]})
    return sorted(events, key=lambda event: event["ts"])


def _custom(jht_home, since_ts, kind):
    for entry, session, agent in _scan(jht_home, since_ts, kind):
        data = entry.get("data")
        moment = _epoch(entry.get("timestamp"))
        if entry.get("type") == "custom" and entry.get("customType") == kind and isinstance(data, dict) \
                and moment is not None and (since_ts is None or moment >= since_ts):
            yield moment, session, agent, data


def search_events(jht_home, since_ts=None) -> list[dict]:
    """One event per turn that searched the web: `{ts, session, agent, searches, provider, cost}`, the cost being the fee
    pi does not price (`search_fee` of the provider each), oldest first."""
    events = []
    for moment, session, agent, data in _custom(jht_home, since_ts, SEARCH_ENTRY):
        count = int(_number(data.get("searches")))
        if count:
            provider = str(data.get("provider") or "openai")  # an entry written before 18/11 is OpenAI's
            fee = search_fee(provider)
            events.append({"ts": moment, "session": session, "agent": agent, "searches": count,
                           "provider": provider, "cost": round(count * fee, 6)})
    return sorted(events, key=lambda event: event["ts"])


def web_search_status(jht_home, since_ts=None) -> dict:
    """The latest `jht-web-search-status` of each agent: `{agent: {enabled, provider, api, reason?, ts}}`. An agent that
    never started with the extension is absent; one with `enabled: false` is running WITHOUT web search, and says why."""
    latest: dict = {}
    for moment, _session, agent, data in _custom(jht_home, since_ts, STATUS_ENTRY):
        if agent not in latest or moment >= latest[agent]["ts"]:
            latest[agent] = {"ts": moment, "enabled": data.get("enabled") is True,
                             "provider": str(data.get("provider") or ""), "api": str(data.get("api") or ""),
                             **({"reason": str(data["reason"])} if data.get("reason") else {})}
    return latest


def totals(events) -> dict:
    """Sum of tokens, cost and calls of `events`."""
    out = {name: 0 for name in TOKEN_FIELDS}
    out.update(cost=0.0, calls=0)
    for event in events:
        for name in TOKEN_FIELDS:
            out[name] += event[name]
        out["cost"] += event["cost"]
        out["calls"] += 1
    out["cost"] = round(out["cost"], 6)
    return out


# ── by role and model ───────────────────────────────────────────────────

_INSTANCE = re.compile(r"-s?\d+$", re.IGNORECASE)


def role_of(agent) -> str:
    """`scout-2` -> `scout`, `critico-S1` -> `critico`; an agent with no name is `?unknown`."""
    return _INSTANCE.sub("", str(agent or "").strip().lower()) or "?unknown"


def breakdown(events, searches=()) -> dict:
    """`{role: {model: {calls, input, cache_read, cache_write, output, reasoning, pi_cost, searches, search_fee}}}`: the
    tokens of each kind and pi's own cost, apart for every role and every model. `reasoning` is part of `output`, shown
    apart. The exact dollars are NOT here: they are `state["cost"]` of the token meter (model_pricing.Ledger, per agent
    and per model), the only place of the exact money."""
    out: dict = {}

    def cell(agent, model):
        return out.setdefault(role_of(agent), {}).setdefault(model or "?unknown", {
            "calls": 0, "input": 0, "cache_read": 0, "cache_write": 0, "output": 0, "reasoning": 0,
            "pi_cost": 0.0, "searches": 0, "search_fee": 0.0})

    for e in events:
        c = cell(e["agent"], e["model"])
        c["calls"] += 1
        for name in ("input", "cache_read", "cache_write", "output", "reasoning"):
            c[name] += e[name]
        c["pi_cost"] = round(c["pi_cost"] + e["cost"], 6)
    for e in searches:  # the search fee is not tied to a model in the session: it goes to the role's last model cell
        models = out.get(role_of(e["agent"]), {})
        c = cell(e["agent"], next(reversed(models)) if models else None)
        c["searches"] += e["searches"]
        c["search_fee"] = round(c["search_fee"] + e["cost"], 6)
    return out
