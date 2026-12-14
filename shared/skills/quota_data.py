"""Providers that report no usage limits: «there is no quota data» is not «the reading failed».

The Sentinella paces the team on the rate-limit windows the provider reports. Some accesses report none and
never will: an API key (billed by the token, no window), a Codex pointed at another model provider (its status
says «Limits: data not available»). The bridge used to treat that like an outage, and an outage ends in the
FATAL cascade (L4 soft pause of the whole team). Here the two are told apart:

  structural  -> `no_quota_reason()` gives a reason; the loop declares the NO-QUOTA mode once, to the Captain and
                 to the person, and sends no `[BRIDGE FAILURE]`: nothing falls back, nothing pauses.
  transient   -> None; the failure path stays exactly as it was (fallback, FATAL if it lasts).

The mode only declares. It does not measure or stop spending: the ceiling is the one set with the provider for
the key, plus the guards that never depended on quota (host cap, SC-09, burn-intent). A user-declared ceiling
can be written in the config as `no_quota_cap` ({"usd": 10, "tokens_per_hour": 500000}; the older `eur` is converted) and is repeated in the
notice, so the person and the Captain read the same number.
"""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

NO_QUOTA_PREFIX = "no_quota_data:"
RECENT_ROLLOUT_SEC = 30 * 60
ROLLOUT_TAIL_BYTES = 200_000
CODEX_PROVIDERS = ("openai", "codex")
_MODEL_PROVIDER = re.compile(r'^\s*model_provider\s*=\s*"([^"]*)"', re.MULTILINE)


def _auth_method(config, provider):
    providers = config.get("providers") if isinstance(config, dict) else None
    entry = providers.get(str(provider).lower()) if isinstance(providers, dict) else None
    return entry.get("auth_method") if isinstance(entry, dict) else None


def _custom_model_provider(sessions_dir):
    """Codex's config.toml names a model provider that is not OpenAI (GLM, Kimi...): no ChatGPT rate limits there."""
    try:
        text = (Path(sessions_dir).parent / "config.toml").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    found = _MODEL_PROVIDER.search(text)
    return bool(found) and found.group(1).strip().lower() not in ("", "openai")


def _day_dirs(sessions_dir, now):
    """Codex writes sessions/YYYY/MM/DD: only today's and yesterday's folders (UTC and local) are looked at, never the whole history."""
    days = set()
    for moment in (now, now - 86400):
        for convert in (time.gmtime, time.localtime):
            t = convert(moment)
            days.add(Path(sessions_dir) / ("%04d" % t.tm_year) / ("%02d" % t.tm_mon) / ("%02d" % t.tm_mday))
    return sorted(days)


def _limits_of(payload):
    """True when the event carries a rate_limits of ANY non-empty shape. The shape is Codex's to change, so it is not
    parsed: a reading we cannot understand is still data that exists, and a failed fetch then stays an outage."""
    return bool(payload.get("rate_limits") or (payload.get("info") or {}).get("rate_limits"))


def _newest_rollout_tail(sessions_dir, now):
    """The last bytes of the newest rollout when it is alive (touched in the last RECENT_ROLLOUT_SEC), else None."""
    newest = None
    try:
        for day in _day_dirs(sessions_dir, now):
            for path in day.glob("rollout-*.jsonl"):
                try:
                    mtime = path.stat().st_mtime
                except OSError:
                    continue
                if newest is None or mtime > newest[0]:
                    newest = (mtime, path)
        if newest is None or now - newest[0] > RECENT_ROLLOUT_SEC:
            return None
        with newest[1].open("rb") as handle:
            handle.seek(0, 2)
            handle.seek(max(0, handle.tell() - ROLLOUT_TAIL_BYTES))
            return handle.read().decode("utf-8", errors="replace")
    except OSError:
        return None


def _rollout_events(tail):
    """(has_limits, counted): does ANY recent event carry a (non-empty) rate_limits, and did a token_count show up."""
    counted = False
    for line in tail.splitlines():
        if '"token_count"' not in line and '"rate_limits"' not in line:
            continue
        try:
            payload = (json.loads(line) or {}).get("payload") or {}
        except ValueError:
            continue
        if not isinstance(payload, dict):
            continue
        if _limits_of(payload):
            return True, counted
        counted = counted or payload.get("type") == "token_count"
    return False, counted


def _recent_rollout_without_limits(sessions_dir, now):
    """The newest rollout is alive and reports token counts, and NONE of its recent events carries a (non-empty) rate_limits:
    Codex works and reports no limits. One event with a reading is enough to say the data exists, so a failed fetch stays an outage."""
    tail = _newest_rollout_tail(sessions_dir, now)
    if tail is None:
        return False
    has_limits, counted = _rollout_events(tail)
    return counted and not has_limits


def _recent_rollout_with_limits(sessions_dir, now):
    tail = _newest_rollout_tail(sessions_dir, now)
    return tail is not None and _rollout_events(tail)[0]


def _pi_worked_recently(jht_home, now):
    """An agent on the pi harness wrote a session in the last RECENT_ROLLOUT_SEC (pi's own folder, see pi_sessions.py)."""
    root = Path(jht_home) / ".pi" / "agent" / "sessions"
    for folder, _dirs, names in os.walk(root):
        for name in names:
            try:
                if name.endswith(".jsonl") and now - (Path(folder) / name).stat().st_mtime <= RECENT_ROLLOUT_SEC:
                    return True
            except OSError:
                continue
    return False


def no_quota_reason(provider, config, sessions_dir, now, jht_home=None):
    """Why this access has no quota data, or None when the missing reading may be an outage.

    `jht_home` lets the harness be told: agents on the pi harness write no Codex rollout, so a team made of them
    has no file to read the 5h and weekly windows from. That is structural when the configuration puts the agents on
    pi, however long they were quiet (a night out of the hours was told as an outage, JHT-T383), or when pi is really
    working; never while a Codex rollout with limits is alive (a team with both keeps reading the limits from it)."""
    if _auth_method(config, provider) == "api_key":
        return "api_key"
    if str(provider).lower() in CODEX_PROVIDERS and sessions_dir is not None:
        if _custom_model_provider(sessions_dir):
            return "custom_model_provider"
        if _recent_rollout_without_limits(sessions_dir, now):
            return "no_rate_limits_in_rollouts"
        on_pi = (isinstance(config, dict) and config.get("harness") == "pi") \
            or (jht_home is not None and _pi_worked_recently(jht_home, now))
        if on_pi and not _recent_rollout_with_limits(sessions_dir, now):
            return "harness_pi"
    return None


def classify_failure(api, provider, fail_reason):
    """`fail_reason` of a failed fetch, replaced by a NO_QUOTA_PREFIX reason when the data cannot exist.
    Never raises: when the config or the rollouts cannot be read the old reason stays (the outage path)."""
    try:
        config = api._read_config_json()
        sessions = api._path("CODEX_SESSIONS_DIR")
        try:
            home = api._path("JHT_HOME")
        except Exception:  # noqa: BLE001 - without the home the harness is not told, the rest still is
            home = None
        why = no_quota_reason(provider, config, sessions, api.time.time(), home)
    except Exception:  # noqa: BLE001 - unreadable evidence is not proof of a structural gap
        return fail_reason
    return NO_QUOTA_PREFIX + why if why else fail_reason


def _team_budget(config):
    try:
        import team_budget  # the skills folder is on the path wherever this module is

        return team_budget.read(config)
    except Exception:  # noqa: BLE001 - an unreadable budget is no budget here
        return None


def _provider_caps(config):
    """The ceilings declared for the key in the configuration (no_quota_cap), in the dollars the brake compares: '10 USD a day',
    '10 USD a day (declared as 10 EUR, counted at 1 USD per EUR)', '500000 tokens/hour'."""
    parts = []
    cap = config.get("no_quota_cap") if isinstance(config, dict) else None
    if not isinstance(cap, dict):
        return parts
    import team_budget  # the skills folder is on the path wherever this module is

    daily = team_budget.no_quota_cap_usd(config)
    if daily:
        parts.append("%g USD a day%s" % (daily["usd"], "" if daily["currency"] == "USD" else
                                        " (declared as %g EUR, counted at %g USD per EUR)" % (daily["declared"], daily["rate"])))
    tph = cap.get("tokens_per_hour")
    if isinstance(tph, (int, float)) and not isinstance(tph, bool) and tph > 0:
        parts.append("%d tokens/hour" % int(tph))
    return parts


def _declared_ceiling(config):
    """The ceiling as the Captain reads it (English, with the name of the brake)."""
    parts = []
    budget = _team_budget(config)
    if budget:
        when = (lambda moment: time.strftime("%Y-%m-%d %H:%M %z", time.localtime(moment)))
        period = ("with no end (only the dollars, and the ceiling a day, stop the team)" if budget.get("open") else
                  "from %s to %s" % (when(budget["starts"]), when(budget["ends"])) if budget["starts"] is not None else
                  "over %g minutes that start at the first work of a Scout" % (budget["duration"] / 60))
        parts.append("a budget of %g USD %s (pi_spend_cap pauses the team at it, at its pace over the working hours, and "
                     "at the end of the period)" % (budget["usd"], period))
    return "; ".join(parts + _provider_caps(config))


def captain_text(reason, ceiling=""):
    """What the Captain reads: a state, not a request. English, like the other [BRIDGE ...] lines."""
    text = (
        "[BRIDGE INFO] NO-QUOTA MODE (reason=%s): this provider reports no rate-limit data. This is NOT an outage: "
        "the Sentinella will not run the fallback, declare FATAL, soft-pause or freeze the team for missing data, and "
        "a burn-intent in force is not cancelled by it. Pacing by quota is off; the host cap, SC-09 and the daily halt "
        "still apply. Spending is bounded only by the ceiling set with the provider for this key"
        % reason
    )
    text += " (declared: %s)." % ceiling if ceiling else " (no ceiling declared in the configuration)."
    return text + (" INTERNAL: do not pass this on to the person; when no budget is set, the system asks them once whether they "
                   "want one.")


def shared_i18n():
    """shared/i18n.py, the catalog of the shell, the CLI and the bridges. It lives one folder above the skills: a bridge that put only
    shared/skills on its path (sentinel-bridge.py) did not find it, and every user notice of the no-quota mode failed on the import."""
    shared = str(Path(__file__).resolve().parents[1])
    if shared not in sys.path:
        sys.path.insert(0, shared)
    import i18n

    return i18n


def user_text(ceiling="", config=None):
    """What the person reads, in their language. With a budget of the team in the configuration the notice says that the
    budget bounds the spending (giro Windows: it said «only the ceiling set with the provider», then quoted the budget in
    English with the name of an internal brake). `ceiling` alone: the ceilings declared for the key, as before."""
    i18n = shared_i18n()
    budget = _team_budget(config) if config is not None else None
    if budget:
        if budget.get("open"):
            amount = i18n.tf("quota_mode.budget_open", "%g" % budget["usd"])
        elif budget["starts"] is not None:
            when = (lambda moment: time.strftime("%Y-%m-%d %H:%M", time.localtime(moment)))
            amount = i18n.tf("quota_mode.budget_dates", "%g" % budget["usd"], when(budget["starts"]), when(budget["ends"]))
        else:
            amount = i18n.tf("quota_mode.budget_hours", "%g" % budget["usd"], "%g" % (budget["duration"] / 3600))
        text = i18n.tf("quota_mode.noquota_budget", amount)
        caps = _provider_caps(config)
        return text + (" " + i18n.tf("quota_mode.also_declared", "; ".join(caps)) if caps else "")
    if config is not None:
        ceiling = "; ".join(_provider_caps(config))
    return i18n.tf("quota_mode.noquota", ceiling or i18n.t("quota_mode.no_ceiling"))


def _notify_user(text, reason):
    candidates = ["/app/agents/_tools/jht-notify-user",
                  str(Path(__file__).resolve().parents[2] / "agents" / "_tools" / "jht-notify-user")]
    executable = next((c for c in candidates if Path(c).is_file()), None)
    if not executable:
        raise RuntimeError("jht-notify-user is unavailable")
    done = subprocess.run(
        [executable, "--agent", "capitano", "--kind", "alert", "--source-id", "no-quota-mode-" + reason,
         "--source-action", "no_quota_mode_notice", "--source-payload", json.dumps({"reason": reason}), text],
        check=False, capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        said = " ".join((done.stderr or done.stdout or "").split())[-200:]
        if "source-id collision" in said:
            return  # this reason was already told, in other words (another language, another ceiling): the person has it, once
        raise RuntimeError("jht-notify-user failed with exit %d: %s" % (done.returncode, said or "no output"))


def declare(api, run, notify_user=None):
    """Declares the mode once per reason, to the Captain and to the person. A notice that does not go is retried next tick."""
    from sentinel_delivery import notice

    del notify_user  # kept in the signature for the callers: the person is no longer told here (JHT-T354)
    reason = str(run.fail_reason)[len(NO_QUOTA_PREFIX):]
    state = run.state
    try:
        config = api._read_config_json()
        ceiling = _declared_ceiling(config)
    except Exception:  # noqa: BLE001
        config, ceiling = None, ""
    done = state.setdefault("no_quota_declared", {})
    if reason != done.get("reason"):
        done.clear()
        done["reason"] = reason
        print("[bridge V6] NO-QUOTA MODE: %s; no failure cascade" % reason)
    if not done.get("captain"):
        done["captain"] = bool(notice(api, state, "no_quota:captain", api.CAPITANO_SESSION,
                                      captain_text(reason, ceiling)))
    # The person is not told: a provider that reports no limits is internal news for the Captain, and the person reads it as an
    # alarm with configuration words in it, one minute after the brake's own sentence (in a test run: two notices that
    # said nearly the same thing). The one sentence the person gets is the brake's (pi_spend_cap: no budget, do you want one?).


def clear(state):
    """Real data is back: the next structural gap is declared again."""
    state.pop("no_quota_declared", None)
