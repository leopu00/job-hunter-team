#!/usr/bin/env python3
"""
plan_registry.py — which subscription plan the user has and what it can do.

The provider alone (`kimi`, `claude`, `openai`) is NOT enough to decide how
many agents to keep active: Kimi Moderato and Kimi Vivace use
the same `active_provider`, but their capacities differ by 30x. Until a plan
is selected, the team uses cautious calibration (1 worker → observe for 30
minutes → move up one step), so a new user sees only one position in ten
minutes and may reasonably think the product is broken.

This module is the single source of truth for:
  - which plans each provider offers (for the setup UI)
  - whether a plan has a WEEKLY cap in addition to the 5-hour window
  - how many workers to spawn on first run (`burst roster`)

⚠️ The multipliers are a seed dated 2026-07-26 (web research). They
age and are used to size the roster, not for billing. No price is kept here:
they belong to the providers and change. Real pacing remains
measurement-driven (`window_ratio_meter` → `provider_capacity`) and corrects
these values as soon as actual data is available.

Usage:
  python3 plan_registry.py list [provider]      # human-readable plans
  python3 plan_registry.py list --json          # every plan, for the UI
  python3 plan_registry.py get                  # active plan from jht.config.json
  python3 plan_registry.py suggest <provider>   # the plan the account's Codex reading names (never declares it)
  python3 plan_registry.py roster               # first-run roster (JSON)
  python3 plan_registry.py roster --plan kimi:allegretto
"""
from __future__ import annotations

import json
import os
import re
import secrets
import stat
import sys
from pathlib import Path
from typing import Optional


# The registry is executed directly from /app/shared/skills, so shared/ is not
# normally importable. Reuse the backend catalog without changing the command
# contract; legacy images still receive readable English instead of raw keys.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from i18n import t as _t, tf as _tf  # type: ignore
except ImportError:
    _FALLBACK = {
        "plan.free": "free",
        "plan.unknown": "unknown plan: %s",
        "plan.config_unreadable": "%s cannot be read (damaged, or not a JSON object): the plan was not written and the file was left as it is",
        "plan.not_selected": "subscription plan not selected",
        "plan.select_hint": "the user has not declared a subscription plan: do not guess a roster. Ask them with `python3 /app/shared/skills/first_run.py ask-plan` — the only way to ask: it posts the card with the plans and the one Codex reports, and it never posts a second while the first has no answer; never write the question as plain text in your pane. When the user answers, write exactly their choice with `python3 /app/shared/skills/plan_registry.py set <provider>:<id>` (the id of the card works: `pro_max` is `pro-max`) and run begin-burst again",
        "plan.question_subject": "Which subscription plan do you have?",
        "plan.question_text": "The team sizes its work on your %s plan, so that your usage window is not burnt on the first day. Pick the one you really have. If you pick «I do not know», it starts from the smallest one and you can change it later.",
        "plan.question_suggested": "suggested",
        "plan.question_unknown": "I do not know",
        "plan.none_known": "no known plans",
        "plan.weekly_cap": "weekly cap",
        "plan.no_weekly_cap": "no weekly cap",
        "plan.window_5h": "5-hour window",
        "plan.no_window_5h": "no 5-hour window",
        "plan.codex_reports": "Codex reports: %s \u2192 %s",
        "plan.codex_reports_unlisted": "Codex reports: %s (not in this table)",
        "plan.assumed_tell": "I do not know your plan, so the team starts from the smallest one, %s, which uses the least. "
                             "When you know yours, write it to me here and I change it.",
        "plan.usage_pair": "usage: plan_registry.py set <provider>:<plan> | <provider> <plan>",
        "plan.usage_single": "usage: plan_registry.py set <provider>:<plan>",
    }

    def _t(key: str) -> str:  # type: ignore
        return _FALLBACK.get(key, key)

    def _tf(key: str, *args) -> str:  # type: ignore
        try:
            return _t(key) % args
        except (TypeError, ValueError):
            return _t(key)


# ── Provider canonici ───────────────────────────────────────────────────
# Allineati a cli/src/commands/providers.js: `codex`→`openai`, `moonshot`→`kimi`,
# `anthropic` e `claude` convivono entrambi (li scrivono web e launcher).
_PROVIDER_ALIASES = {
    "codex": "openai",
    "codex-plus": "openai",
    "moonshot": "kimi",
    "anthropic": "claude",
    "claude-max5": "claude",
}


def normalize_provider(provider: str | None) -> str:
    p = (provider or "").strip().lower()
    return _PROVIDER_ALIASES.get(p, p)


# ── Tabella piani (seed 2026-07-26) ─────────────────────────────────────
#
# Campi:
#   id            — chiave stabile scritta in jht.config.json
#   label         — nome commerciale mostrato all'utente
#   (nessun prezzo: sono di terzi e cambiano, non li dichiariamo; la tabella tiene nomi e id)
#   tier          — capacità relativa al tier base del provider (1 / 5 / 15 / 20 / 30)
#   weekly_capped — il piano ha un tetto oltre la finestra 5h (settimanale o
#                   di ciclo di fatturazione). Se True il pacing DEVE
#                   distribuire il budget, non solo centrare la finestra.
#   window_5h     — esiste una finestra rolling 5h che può bloccarti prima
#                   che il weekly sia finito.
#
# Fonti: Kimi/Moonshot 5 tier (Adagio free · Moderato · Allegretto · Allegro ·
# Vivace, quote settimanali + finestra 5h) · Claude (Pro · Max 5x · Max 20x,
# 5h + due tetti settimanali) · Codex/OpenAI (Plus · Pro · Pro 20x; la finestra
# 5h è stata RIMOSSA il 2026-07-12, resta il weekly).
PLANS: dict[str, list[dict]] = {
    "kimi": [
        {"id": "adagio",     "label": "Adagio (free)",
         "tier": 0.2, "weekly_capped": True, "window_5h": True},
        {"id": "moderato",   "label": "Moderato",
         "tier": 1,   "weekly_capped": True, "window_5h": True},
        {"id": "allegretto", "label": "Allegretto",
         "tier": 5,   "weekly_capped": True, "window_5h": True},
        {"id": "allegro",    "label": "Allegro",
         "tier": 15,  "weekly_capped": True, "window_5h": True},
        {"id": "vivace",     "label": "Vivace",
         "tier": 30,  "weekly_capped": True, "window_5h": True},
    ],
    "claude": [
        {"id": "pro",     "label": "Pro",
         "tier": 1,  "weekly_capped": True, "window_5h": True},
        {"id": "max5",    "label": "Max 5x",
         "tier": 5,  "weekly_capped": True, "window_5h": True},
        {"id": "max20",   "label": "Max 20x",
         "tier": 20, "weekly_capped": True, "window_5h": True},
    ],
    "openai": [
        {"id": "plus",    "label": "Plus",
         "tier": 1,  "weekly_capped": True, "window_5h": False},
        {"id": "pro",     "label": "Pro",
         "tier": 5,  "weekly_capped": True, "window_5h": False},
        {"id": "pro-max", "label": "Pro 20x",
         "tier": 20, "weekly_capped": True, "window_5h": False},
    ],
}


# ── Cosa dice Codex del piano ───────────────────────────────────────────
#
# Il bridge (sentinel-bridge.py, `_remember_codex_reading`) tiene l'ultima lettura di Codex in
# logs/codex-plan-reading.json: {plan_type, single_weekly, observed_at}. Serve a due cose:
#   - il nome: Codex dice `prolite`, la tabella ha plus / pro / pro-max. Qui sotto, quali coincidono;
#   - la finestra 5h: `window_5h` della tabella e' un seme scritto a mano, la lettura e' il fatto. Se Codex
#     ha mostrato UNA sola finestra settimanale (single_weekly) il piano non ha la 5h, se ne ha mostrate
#     due si'. Senza lettura (o troppo vecchia) vale il seme.
# Una lettura vale per il piano che l'account ha davvero, non per tutta la riga del provider.
#
# Where each name comes from: `prolite` is what `codex app-server` reported (planType) on the real account of the
# 27/10 collaudo, whose plan is the table's `pro`. `plus` is the table's own id. Codex's `pro` is ChatGPT Pro, the
# table's `pro-max`: this pair is from the public plan list, not yet from a reading of such an account.
# The reading is per machine, not per account: the bridge refreshes it at least once a day while it runs, and it
# is ignored after 30 days without one.
_CODEX_PLAN_TYPE_TO_ID = {
    "prolite": "pro",
    "plus": "plus",
    "pro": "pro-max",
}
_CODEX_READING_MAX_AGE_SEC = 30 * 86400
_CODEX_READING_MAX_BYTES = 4096
_CODEX_PLAN_TYPE = re.compile(r"[A-Za-z0-9_-]{1,32}")


def _codex_reading() -> Optional[dict]:
    """L'ultima lettura di Codex, o None se manca, e' illeggibile, e' vecchia o ha una forma strana."""
    try:
        with (_jht_home() / "logs" / "codex-plan-reading.json").open(encoding="utf-8") as f:
            # a file the agents can write: three small fields, so anything bigger is not ours
            raw = f.read(_CODEX_READING_MAX_BYTES + 1)
        if len(raw) > _CODEX_READING_MAX_BYTES:
            return None
        data = json.loads(raw)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    plan_type, single, seen = data.get("plan_type"), data.get("single_weekly"), data.get("observed_at")
    if not isinstance(single, bool) or isinstance(seen, bool) or not isinstance(seen, (int, float)):
        return None
    if plan_type is not None and not (isinstance(plan_type, str) and _CODEX_PLAN_TYPE.fullmatch(plan_type)):
        return None
    import time
    if not 0 <= time.time() - seen <= _CODEX_READING_MAX_AGE_SEC:
        return None
    return {"plan_type": plan_type, "single_weekly": single}


def _declared_plan_id(prov: str) -> Optional[str]:
    cfg = _read_config()
    entry = ((cfg.get("providers") or {}).get(prov) or {})
    plan_id = entry.get("plan") if isinstance(entry, dict) else None
    plan_id = plan_id or cfg.get("provider_plan")
    return str(plan_id).strip().lower() if plan_id else None


def _plan_the_reading_is_about(prov: str, reading: dict) -> Optional[str]:
    """L'id della riga di tabella a cui la lettura si riferisce: il piano che Codex nomina se lo conosciamo,
    altrimenti quello che l'utente ha dichiarato."""
    if prov != "openai":
        return None
    return _CODEX_PLAN_TYPE_TO_ID.get(reading.get("plan_type") or "") or _declared_plan_id(prov)


# ── Roster di primo avvio, per fascia di capacità ───────────────────────
#
# Non è il roster "a regime" (quello lo calibra il Capitano sui dati veri):
# è la formazione con cui il team PARTE, per dare all'utente nuovo posizioni
# CON PUNTEGGIO nella prima mezz'ora invece che una sola posizione grezza.
#
# Il rapporto conta più del numero assoluto: uno Scout produce materiale che
# Analista e Scorer devono digerire. Roster tutto-Scout = 50 posizioni grezze
# e 3 punteggiate (run reale 2026-07-26), che per l'utente vale zero.
#
# Misurato sulla corsa del 10/11 (tier 15, 3/2/1, API key): l'Analista e lo Scorer non lavoravano, aspettavano (pausa fissa
# dopo ogni unita', ora tolta quando la coda del ruolo ha posizioni: pause-rules.json, queued_work). Tolta quella, un Analista
# fa ~0,85 posizioni/min e due ne smaltiscono 1,7/min: si mettono in pari da soli con gli Scout (~2,1/min nei primi 11 minuti),
# e il limite torna all'offerta degli Scout (29 posizioni in 34 minuti) e allo Scorer (56 s a posizione, 1/min).
# Per 20 punteggi in 30 minuti, con ~58% delle posizioni che arrivano a punteggio, servono ~35-40 posizioni: piu' Scout,
# 3 Analisti e 2 Scorer. Una simulazione con quei tempi: 3/2/1 ~14 punteggi, 4/3/2 ~18, 5/3/2 col tetto a 40 ~22.
_BURST_ROSTER = [
    # (tier minimo, scout, analista, scorer)
    (20, 6, 3, 2),
    (15, 5, 3, 2),
    (5,  2, 1, 1),
    (1,  1, 1, 1),
    (0,  1, 1, 1),
]

# Quante posizioni lo Scout porta a casa nel PRIMO giro prima di fermarsi e
# lasciare la finestra al downstream. Senza questo cap lo scouting si mangia
# la finestra e il punteggio non arriva mai (root cause del run 2026-07-26).
# Resa misurata sulla corsa del 10/11 (quarta): 19 posizioni su 37 analizzate arrivano a punteggio, il 51%. 20 punteggi chiedono ~40 posizioni
# e con 40 si arriva a 20 solo una volta su due; con 50 i punteggi attesi sono ~25 e almeno 20 in ~95 casi su 100 (tre Analisti smaltiscono
# 3 posizioni/min, piu' dei 5-6 Scout, ~2,3/min: il limite e' il numero di posizioni, non gli Analisti). Le fasce piccole restano a 30.
_BURST_SCOUT_CAP = {20: 50, 15: 50, 5: 30, 1: 30, 0: 30}

# Obiettivo dichiarato del burst: quante posizioni PUNTEGGIATE far vedere
# all'utente prima di passare al regime normale.
_BURST_TARGET_SCORED = {20: 20, 15: 20, 5: 20, 1: 20, 0: 20}

def _jht_home() -> Path:
    return Path(os.environ.get("JHT_HOME") or str(Path.home() / ".jht"))


def _config_path() -> Path:
    return _jht_home() / "jht.config.json"


def _read_config() -> dict:
    try:
        with _config_path().open(encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _read_config_to_write() -> dict:
    """The configuration as it is, for a write: a file that is not there is an empty configuration, but a file
    that is there and cannot be read as a JSON object (damaged, a list, not text, not a regular file) is never
    read as empty, or the write would replace everything in it with the one key."""
    path = _config_path()
    try:
        with path.open(encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):  # ValueError: json.JSONDecodeError and UnicodeDecodeError
        raise ValueError(_tf("plan.config_unreadable", str(path))) from None
    if not isinstance(data, dict):
        raise ValueError(_tf("plan.config_unreadable", str(path)))
    return data


def list_plans(provider: str | None = None) -> dict[str, list[dict]]:
    """Piani disponibili. Senza `provider`: tutti."""
    if provider:
        prov = normalize_provider(provider)
        return {prov: [_localized_plan(plan, prov) for plan in PLANS.get(prov, [])]}
    return {prov: [_localized_plan(plan, prov) for plan in plans]
            for prov, plans in PLANS.items()}


def _localized_plan(plan: dict, prov: str | None = None) -> dict:
    """Return display-only localized fields without mutating the registry.

    With `prov`, `window_5h` of the plan the account really has comes from the last Codex reading, not from the
    table's seed (`window_5h_observed` says so)."""
    localized = dict(plan)
    reading = _codex_reading() if prov == "openai" else None
    if reading is not None and _plan_the_reading_is_about(prov, reading) == plan["id"]:
        localized["window_5h"] = not reading["single_weekly"]
        localized["window_5h_observed"] = True
    if plan["id"] == "adagio":
        localized["label"] = f"Adagio ({_t('plan.free')})"
    return localized


def find_plan(provider: str, plan_id: str) -> Optional[dict]:
    prov = normalize_provider(provider)
    wanted = (plan_id or "").strip().lower()
    for p in PLANS.get(prov, []):
        # the card of the question writes the id with `_` where the table has `-` (an option id takes no hyphen)
        if wanted in (p["id"], option_id(p["id"])):
            return dict(_localized_plan(p, prov), provider=prov)
    return None


def option_id(plan_id: str) -> str:
    """The id of a plan as a button of the question card: the table's id, `-` written `_` (`pro-max` → `pro_max`)."""
    return plan_id.replace("-", "_")


_PROVIDER_NAMES = {"openai": "OpenAI", "claude": "Claude", "kimi": "Kimi"}
UNKNOWN_OPTION = "unknown"


def question_options(provider: str | None = None) -> dict:
    """What the card that asks for the plan shows: the provider's plans (each id as `option_id` writes it), the one
    Codex reports marked as suggested, and «I do not know». Empty when there is no provider or the table has none.

    The labels and the question are in the user's language (i18n-prefs.json, then JHT_LANG)."""
    prov = normalize_provider(provider or _read_config().get("active_provider"))
    plans = list_plans(prov).get(prov) or []
    if not plans:
        return {}
    reading = _codex_reading() if prov == "openai" else None
    suggested = _CODEX_PLAN_TYPE_TO_ID.get((reading or {}).get("plan_type") or "") if reading else None
    options = []
    for plan in plans:
        label = plan["label"]
        if plan["id"] == suggested:
            label = f"{label} ({_t('plan.question_suggested')})"
        options.append({"id": option_id(plan["id"]), "label": label})
    options.append({"id": UNKNOWN_OPTION, "label": _t("plan.question_unknown")})
    return {
        "provider": prov,
        "subject": _t("plan.question_subject"),
        "text": _tf("plan.question_text", _PROVIDER_NAMES.get(prov, prov.capitalize())),
        "options": options,
        "suggested": suggested if suggested and any(p["id"] == suggested for p in plans) else None,
    }


def active_plan() -> Optional[dict]:
    """Piano dichiarato dall'utente in jht.config.json, o None se mancante.

    None NON è un errore di lettura: è lo stato "l'utente non ce l'ha ancora
    detto". Il chiamante deve trattarlo come gate di setup non superato, non
    come piano minimo (assumere il minimo farebbe partire il team in prima
    marcia su un abbonamento da 200$).
    """
    cfg = _read_config()
    prov = normalize_provider(cfg.get("active_provider"))
    if not prov:
        return None
    entry = ((cfg.get("providers") or {}).get(prov) or {})
    plan_id = entry.get("plan") or cfg.get("provider_plan")
    if not plan_id:
        return api_key_plan(cfg, prov)
    return find_plan(prov, str(plan_id))


# ── No plan to ask for (JHT-T308) ───────────────────────────────────────
# The card with the subscription plans must not hold the first burst. With an API key there is no subscription plan at
# all. With the budget of the setup (`team.budget`: a trial, a night, a few days) the burst opens on the full roster of tier 15,
# cut to what the machine carries (host_capacity.py): the spending brake (pi_spend_cap.py) spreads the budget over the
# period and pauses the team at its pace, so the roster need not be small to keep the spending inside it. With only the
# older `no_quota_cap.eur` the roster is a tier per step of the ceiling per day, and the smallest one when nothing is
# declared («no limit»: then nothing but the provider stops the spending). With a subscription the person did not name («I do not know», no
# answer) the burst opens on the provider's lowest plan, which is DECLARED: the plan carries `assumed`, the burst's
# answer says so and the Capitano's diary gets the line. The card stays open: nothing here waits for it.
# Known limit: a plan the person declares AFTER the burst opened does not resize that burst (the roster is fixed at its start).
_API_KEY_TIER_BY_EUR = ((30, 15), (10, 5))  # (ceiling EUR/day at least, roster tier); below, or no ceiling: tier 1


_API_KEY_TIER_WITH_BUDGET = 15  # 5 Scout, 3 Analisti, 2 Scorer (the roster measured for 20 scored in 30 min), cut by the machine's cap

# A short budget with the pace on is spent at its own rate: a team that spends faster is paused, and every session that wakes pays to
# read its context again. With the full team (about 0.35 $ a minute) on 5 $ for 30 minutes, three dollars out of four went there and a
# quarter of the positions got a score; a team of the size of the budget works without stopping. (dollars a minute at least, roster tier)
_PACED_TIER_BY_USD_PER_MIN = ((0.35, _API_KEY_TIER_WITH_BUDGET), (0.15, 5))   # below: tier 1
_PACED_SHORT_SEC = 2 * 3600   # longer ones pause and resume whatever the roster: the full team, as before


def _budget_tier(budget: dict) -> int:
    """The roster tier of a budget of the setup: the full team, or one that spends about what a short paced budget allows."""
    length = budget["duration"] if budget["duration"] is not None else (budget["ends"] or 0) - (budget["starts"] or 0)
    if not budget.get("pace") or not 0 < length <= _PACED_SHORT_SEC:
        return _API_KEY_TIER_WITH_BUDGET
    return next((tier for rate, tier in _PACED_TIER_BY_USD_PER_MIN if budget["usd"] / (length / 60.0) >= rate), 1)


def _setup_budget(cfg: dict) -> Optional[dict]:
    """The budget of the setup as team_budget.py reads it, or None (none declared, or not readable)."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import team_budget

        return team_budget.read(cfg)
    except Exception:  # noqa: BLE001 - an unreadable budget: the older ceiling, or none
        return None


def spend_ceiling_eur(cfg: dict) -> Optional[float]:
    """The spending allowed per day: the budget of the setup spread over its period (a period shorter than a day counts
    as one day), else the daily ceiling of an older config (`no_quota_cap.usd`, or `eur` converted: team_budget.no_quota_cap_usd).
    Dollars both (pi prices in dollars)."""
    budget = _setup_budget(cfg)
    if budget is not None:
        if budget.get("open"):
            return budget["usd"]   # dollars with no end: the whole of them may go in a day
        length = budget["duration"] if budget["duration"] is not None else budget["ends"] - budget["starts"]
        return budget["usd"] / max(1.0, length / 86400.0)
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import team_budget

        daily = team_budget.no_quota_cap_usd(cfg)
    except Exception:  # noqa: BLE001 - an unreadable ceiling: none
        return None
    return daily["usd"] if daily else None


def api_key_plan(cfg: dict, prov: str) -> Optional[dict]:
    """The plan of a provider used with an API key (`auth_method: api_key`): the largest roster with a budget of the
    setup, sized by the older ceiling otherwise. None for any other access."""
    entry = (cfg.get("providers") or {}).get(prov)
    if not isinstance(entry, dict) or entry.get("auth_method") != "api_key":
        return None
    plan = {"provider": prov, "id": "api-key", "weekly_capped": False, "window_5h": False}
    budget = _setup_budget(cfg)
    if budget is not None:
        period = ("with no end" if budget.get("open") else
                  "from %s to %s" % (_stamp(budget["starts"]), _stamp(budget["ends"])) if budget["starts"] is not None
                  else "for %g minutes from the first work of the team" % (budget["duration"] / 60))
        return dict(plan, tier=_budget_tier(budget), label=(
            "API key, budget %g USD %s (the spending brake keeps the team to it)" % (budget["usd"], period)))
    eur = spend_ceiling_eur(cfg)
    tier = next((t for floor, t in _API_KEY_TIER_BY_EUR if eur is not None and eur >= floor), 1)
    plan.update(tier=tier, label="API key, ceiling %g USD per day" % eur if eur is not None else "API key, no budget declared")
    if eur is None:
        plan["assumed"] = ("API key with no budget declared («no limit» in the setup): the burst opens on the smallest "
                           "roster (1 Scout, 1 Analista, 1 Scorer), since nothing but the provider stops the spending. "
                           "The person gets the full team by choosing a budget with jht setup.")
    return plan


def _stamp(moment: float) -> str:
    import time as _time

    return _time.strftime("%Y-%m-%d %H:%M %z", _time.localtime(moment))


def default_plan(prov: str) -> Optional[dict]:
    """The provider's lowest plan, marked `assumed`, for a burst whose person named none. None if the provider has none."""
    plans = PLANS.get(normalize_provider(prov)) or []
    if not plans:
        return None
    lowest = min(plans, key=lambda plan: plan["tier"])
    return dict(lowest, provider=normalize_provider(prov), assumed=(
        "Plan not declared (the person answered «I do not know» or did not answer): the burst opens on the default plan "
        "%s. When the person names their plan, write it with plan_registry.py set %s:<plan>; this burst keeps its "
        "roster." % (lowest["label"], normalize_provider(prov))))


def assumed_for_the_person(prov: str) -> Optional[dict]:
    """{"plan", "tell_user"}: the plan a run opens on when the person named none, and the sentence that tells them, in their
    language (JHT-T393). None when the provider has no plan to assume."""
    lowest = default_plan(prov)
    if lowest is None:
        return None
    return {"plan": lowest["id"], "tell_user": _tf("plan.assumed_tell", _localized_plan(lowest)["label"])}


def report_assumed(info: dict) -> dict:
    """What a burst that opened on an assumed plan says: `plan_assumed` in the answer, and the line in the Capitano's
    diary (a diary that cannot be written is no reason to stop the burst). {} for a declared plan."""
    note = info.get("assumed")
    if not note:
        return {}
    try:
        import contextlib, importlib.util, io
        spec = importlib.util.spec_from_file_location("captain_diary", Path(__file__).with_name("captain_diary.py"))
        diary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(diary)
        with contextlib.redirect_stdout(io.StringIO()):  # the answer of the burst is JSON: the diary's «saved to» is not
            diary.add("First run: " + note)
    except Exception:  # noqa: BLE001
        pass
    return {"plan_assumed": note}


def set_plan(provider: str, plan_id: str) -> dict:
    """Scrive il piano in jht.config.json (providers.<prov>.plan). Idempotente."""
    plan = find_plan(provider, plan_id)
    if plan is None:
        raise ValueError(_tf("plan.unknown", f"{provider}:{plan_id}"))
    prov = plan["provider"]
    cfg = _read_config_to_write()
    providers = cfg.setdefault("providers", {})
    if not isinstance(providers, dict):
        providers = cfg["providers"] = {}
    entry = providers.setdefault(prov, {})
    if not isinstance(entry, dict):
        entry = providers[prov] = {}
    entry["plan"] = plan["id"]
    _write_config_privately(_config_path(), cfg)
    return plan


def _write_config_privately(path: Path, cfg: dict) -> None:
    """Write the configuration the way the CLI's private writer does (cli/src/lib/secure-config-io.js): the file
    can hold the Telegram bot_token, so it is never created with the umask's mode and never goes through a temp
    file with a name anyone can guess. A new file is 0600; an existing one keeps the mode it has. The temp file
    sits in the same folder (so the rename is atomic), is created with O_EXCL under a name that is not fixed, and
    is removed if anything fails before the rename."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
    except OSError:
        mode = 0o600
    body = json.dumps(cfg, indent=2, ensure_ascii=False) + "\n"
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}-{secrets.token_hex(8)}")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(body)
            f.flush()
            try:
                os.fchmod(f.fileno(), mode)
            except (AttributeError, OSError):  # Windows / v9fs: the host ACL owns the permissions
                pass
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _tier_bucket(tier: float) -> int:
    for floor, *_ in _BURST_ROSTER:
        if tier >= floor:
            return floor
    return 0


_HOST_CAPACITY_MODULE = None


def _host_capacity_module():
    """host_capacity.py, loaded once and kept: every call gets the same module object, like an import."""
    global _HOST_CAPACITY_MODULE
    if _HOST_CAPACITY_MODULE is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("host_capacity", Path(__file__).with_name("host_capacity.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _HOST_CAPACITY_MODULE = module
    return _HOST_CAPACITY_MODULE


def _host_capacity() -> Optional[dict]:
    """Capacity of this machine from measurements (shared/skills/host_capacity.py), or None when it cannot be read."""
    try:
        mod = _host_capacity_module()
        config = _read_config()
        return mod.capacity(mod.read_probe(), mod.harness_of(normalize_provider(config.get("active_provider")), config=config))
    except Exception:  # noqa: BLE001 - an unreadable machine has no cap, as before
        return None


def _host_agent_cap(info: Optional[dict] = None) -> Optional[int]:
    """How many workers this machine carries: RAM per agent of the harness, cores and load. None if not measurable.

    The cap comes from measurements (host_capacity.py): the RAM of a session of that harness, the free RAM of the
    machine, its cores and its load. It is the one source for the stepcap watchdog, the spawn gate and the roster.
    `info` is a reading already taken, so a caller that also wants the note reads the machine once."""
    info = info if info is not None else _host_capacity()
    return info["cap"] if info else None


def burst_roster(plan: dict | None = None, host_cap: int | None = None, assume_default: bool = False) -> dict:
    """Formazione di primo avvio per il piano dato.

    Ritorna sempre un dict; `ok=False` quando il piano non è dichiarato —
    il Capitano in quel caso NON deve indovinare, deve dirlo all'utente.
    """
    plan = plan or active_plan()
    if plan is None and assume_default:
        plan = default_plan(_read_config().get("active_provider"))
    if plan is None:
        return {"ok": False,
                "reason": _t("plan.not_selected"),
                "hint": _t("plan.select_hint")}

    bucket = _tier_bucket(float(plan.get("tier") or 0))
    scout, analista, scorer = next(
        (s, a, sc) for floor, s, a, sc in _BURST_ROSTER if floor == bucket)

    info = _host_capacity() if host_cap is None else None
    cap = host_cap if host_cap is not None else _host_agent_cap(info)
    capped_by_host = False
    if cap is not None and scout + analista + scorer > cap:
        capped_by_host = True
        # Si taglia a cascata partendo dalla testa: uno Scout in meno costa
        # posizioni trovate, un Analista o uno Scorer in meno costa posizioni
        # PUNTEGGIATE — cioè l'unico risultato che l'utente vede. Sotto un
        # worker per ruolo non si scende: una pipeline monca non produce
        # nulla, e a quel punto il limite non è più il roster ma la macchina.
        # Il terzo Analista, dove la tabella lo da', e' il primo a saltare ma non sotto due: con la pausa tolta due Analisti si mettono
        # in pari da soli, e sono gli Scout a fare l'offerta (la simulazione dei tempi misurati: con tetto 8 la fascia 15 da 5/3/2 a
        # 4/2/2 fa ~18 punteggi in 30 minuti, a 3/3/2 ~14). Poi, come prima, dalla testa: Scout, Analista, Scorer.
        for role, floor in (("analista", 2), ("scout", 1), ("analista", 1), ("scorer", 1)):
            excess = scout + analista + scorer - cap
            if excess <= 0:
                break
            if role == "scout":
                scout = max(floor, scout - excess)
            elif role == "analista":
                analista = max(floor, analista - excess) if analista > floor else analista
            else:
                scorer = max(floor, scorer - excess)

    return {
        "ok": True,
        "provider": plan["provider"],
        "plan": plan["id"],
        "plan_label": plan["label"],
        "assumed": plan.get("assumed"),
        "tier": plan["tier"],
        "weekly_capped": bool(plan.get("weekly_capped")),
        "window_5h": bool(plan.get("window_5h")),
        "roster": {"scout": scout, "analista": analista, "scorer": scorer},
        "total_workers": scout + analista + scorer,
        "scout_cap_first_pass": _BURST_SCOUT_CAP[bucket],
        "target_scored": _BURST_TARGET_SCORED[bucket],
        "host_agent_cap": cap,
        "capped_by_host": capped_by_host,
        "host_note": info["message"] if info and info["cap"] == cap else None,
    }


# ── CLI ─────────────────────────────────────────────────────────────────
def _cmd_list(argv: list[str]) -> int:
    as_json = "--json" in argv
    rest = [a for a in argv if not a.startswith("-")]
    data = list_plans(rest[0] if rest else None)
    if as_json:
        print(json.dumps(data, ensure_ascii=False))
        return 0
    for prov, plans in data.items():
        if not plans:
            print(f"{prov}: {_t('plan.none_known')}")
            continue
        print(f"{prov}:")
        for p in plans:
            weekly = _t("plan.weekly_cap") if p["weekly_capped"] \
                else _t("plan.no_weekly_cap")
            win = _t("plan.window_5h") if p["window_5h"] \
                else _t("plan.no_window_5h")
            print(f"  {p['id']:<12} {p['label']:<16} "
                  f"{p['tier']:>4}x  [{weekly}, {win}]")
        note = _codex_note(prov, plans)
        if note:
            print(f"  {note}")
    return 0


def _codex_note(prov: str, plans: list[dict]) -> Optional[str]:
    """«Codex reports: prolite → Pro»: the name Codex gives the plan, in the table's terms."""
    reading = _codex_reading() if prov == "openai" else None
    plan_type = reading.get("plan_type") if reading else None
    if not plan_type:
        return None
    mapped = next((p for p in plans if p["id"] == _CODEX_PLAN_TYPE_TO_ID.get(plan_type)), None)
    if mapped is None:
        return _tf("plan.codex_reports_unlisted", plan_type)
    return _tf("plan.codex_reports", plan_type, mapped["label"])


def suggested_plan_id(provider: str) -> Optional[str]:
    """The plan the last Codex reading names, if it is in the table: a SUGGESTION for the person to confirm.

    Nothing here writes: a plan is declared only by `set`, with what the person chose."""
    prov = normalize_provider(provider)
    if prov != "openai":
        return None
    reading = _codex_reading()
    if reading is None:
        return None
    plan_id = _CODEX_PLAN_TYPE_TO_ID.get(reading.get("plan_type") or "")
    return plan_id if plan_id and find_plan(prov, plan_id) else None


def _cmd_suggest(argv: list[str]) -> int:
    plan_id = suggested_plan_id(argv[0]) if argv else None
    if plan_id is None:
        return 1
    print(plan_id)
    return 0


def _cmd_get() -> int:
    plan = active_plan()
    if plan is None:
        print("PLAN_MISSING")
        return 1
    print(json.dumps(plan, ensure_ascii=False))
    return 0


def _cmd_set(argv: list[str]) -> int:
    if len(argv) < 1:
        print(_t("plan.usage_pair"), file=sys.stderr)
        return 2
    if ":" in argv[0]:
        provider, plan_id = argv[0].split(":", 1)
    elif len(argv) >= 2:
        provider, plan_id = argv[0], argv[1]
    else:
        print(_t("plan.usage_single"), file=sys.stderr)
        return 2
    try:
        plan = set_plan(provider, plan_id)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(plan, ensure_ascii=False))
    return 0


def _cmd_roster(argv: list[str]) -> int:
    plan = None
    if "--plan" in argv:
        spec = argv[argv.index("--plan") + 1]
        provider, _, plan_id = spec.partition(":")
        plan = find_plan(provider, plan_id)
        if plan is None:
            print(_tf("plan.unknown", spec), file=sys.stderr)
            return 1
    out = burst_roster(plan)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "get"
    rest = argv[1:]
    if cmd == "list":
        return _cmd_list(rest)
    if cmd == "get":
        return _cmd_get()
    if cmd == "suggest":
        return _cmd_suggest(rest)
    if cmd == "set":
        return _cmd_set(rest)
    if cmd == "roster":
        return _cmd_roster(rest)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
