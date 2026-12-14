#!/usr/bin/env python3
"""
standby.py — standby a SPESA ZERO: ferma anche i ruoli core, senza perdere la sveglia.

Misurato in produzione il 2026-07-29: con tutti e cinque i worker a
`throttle=3600s` e zero posizioni prodotte, il weekly è salito da 98% a 100% in
un'ora — ~2 punti di quota settimanale all'ora a pipeline completamente ferma —
e il team è rimasto bloccato quattro giorni e mezzo fino al reset del provider.
La spesa residua non viene dai worker ma dai ruoli CORE (coordinatore,
assistente, sentinella, dottore, mentore) e dai tre bridge, che si scambiano
tick ogni 5-15 minuti a prescindere dal lavoro: nessuno di loro passa dal
`config/throttle.json`. Le skill che sembrano coprire il caso (`freeze_team`,
`soft_pause_team`) ESCLUDONO esattamente i ruoli che spendono — esclusione
sensata: la Sentinella è quella che deve accorgersi che la quota è tornata.

Il principio che rende il problema risolvibile: **leggere la quota non costa un
turno di modello** — i bridge la ottengono via HTTP/CLI. Quindi in standby i
bridge continuano a LEGGERE e smettono di PARLARE, e la sveglia sta FUORI dal
loop LLM (nel sentinel-bridge, deterministica).

Questo modulo tiene lo stato in UN posto:

    $JHT_HOME/.team-standby.flag        (JSON, falsariga di .burn-intent.flag)

    {"since": 1785690713, "until": null, "reason": "weekly quota exhausted",
     "wake_on": {"weekly_below": 100}, "requested_by": "user"}

`until` per uno standby a tempo, `wake_on` per uno condizionato (il caso
principale: «riaccenditi quando il weekly scende sotto il 100%»). Almeno uno
dei due DEVE essere valorizzato: **uno standby senza condizione di uscita non
si scrive** — è il flag dimenticato-acceso che `.burn-intent.flag` esiste per
non riprodurre (`config/throttle-floor-exempt.txt` porta lo stesso commento).

## Chi legge il flag (vedi ticket [TEAM-STANDBY-ZERO-SPEND])

  • `.launcher/sentinel-bridge.py`   — campiona SEMPRE (sentinel-data.jsonl
                                       cresce), tace in tmux, valuta la sveglia
                                       a ogni tick (until / wake_on)
  • `.launcher/pacing-bridge.py`     — sospende del tutto l'invio dei tick
  • `.launcher/heartbeat-bridge.py`  — sospende del tutto l'invio
  • `.launcher/agent-watchdog.sh`    — non respawna/refresha AGENTI; i BRIDGE
                                       restano sorvegliati (sono la sveglia)
  • `.launcher/doctor-watchdog.sh`   — niente spawn Dottore/Mantenitore
  • `.launcher/stepcap-watchdog.py`  — niente nudge, niente kick-off

NON riusare `.team-halted.flag`: quello dice «l'utente ha fermato il team» e
disabilita il respawn; lo standby è una sospensione TECNICA che si risveglia da
sola. Semantiche diverse, file diversi. E `halted` VINCE: al risveglio, se
`.team-halted.flag` è presente, il flag di standby viene rimosso ma il
[RIPRENDI] NON parte — lo stop dell'utente non è negoziabile.

## Ordine del risveglio (obbligato)

  1. rimuovere `.team-standby.flag`;
  2. mandare `[RIPRENDI]` a tutti i ruoli, core inclusi;
  3. loggare l'uscita su `logs/standby.jsonl`.

Invertirlo lascia il watchdog a risilenziare gli agenti appena svegliati.
`wake()` incapsula l'ordine in UN posto, così nessun chiamante può sbagliarlo.

## Fail-closed (stessa direzione di burn_intent)

Flag assente, illeggibile o SENZA condizione di uscita → `is_active() == False`:
i bridge riprendono a parlare. La direzione sicura è NON restare muti per
sempre — un team che spende si vede (e si rimette in standby), un team muto
in eterno è l'incidente da quattro giorni e mezzo in forma peggiore. Il
sentinel-bridge rimuove da sé un flag invalido e lo scrive nel log.

## Un solo predicato per tutti ([STANDBY-EXPIRY-IGNORED-BY-RESPAWNERS])

Chi deve solo TACERE (i bridge) e chi deve RIACCENDERE (watchdog, roster)
devono rispondere alla STESSA domanda: «lo standby è attivo ADESSO?». Gatare
sulla nuda esistenza del file è la risposta sbagliata per i secondi: un flag
SCADUTO (`until` passato) non è più standby, e se chi doveva rimuoverlo è
morto nessuno respawnerebbe più niente — lo standby eterno, cioè il caso che
il flag esiste per rendere impossibile. Il predicato unico è:

  • Python : `standby.is_active(home=…)`  (`home` esplicito per i chiamanti
             che risolvono `JHT_HOME` a ogni chiamata)
  • shell  : `python3 standby.py active [--quiet]` → exit 0 attivo / 1 no,
             e su stdout lo STATO in una parola (`active|expired|invalid|off`)

Lo stato su stdout non è decorazione: è quello che rende il fallback dei
chiamanti bash **fail-closed**. Un exit code 1 è ambiguo (può venire da un
traceback), una parola no: se non arriva `active|expired|invalid|off` il
chiamante ricade sul vecchio `[ -e <flag> ]` invece di concludere «non in
standby» — un errore Python che riaccende il team a spesa zero è peggio del
bug che si sta correggendo. Errore interno del CLI → exit 3, mai 1.

Uso:
  python3 standby.py status [--json]
  python3 standby.py active [--quiet]
  python3 standby.py on  --reason "…" [--until <iso>] [--wake-on-weekly [pct]]
  python3 standby.py on  --pause [--manual] --reason "…"   (la pausa dell'utente, JHT-T181)
  python3 standby.py off [--reason "…"]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional


sys.path.insert(0, str(Path(__file__).resolve().parent))

from jht_home import PATH_SPECS, jht_home  # noqa: E402

_PATHS = PATH_SPECS["standby"].copy()
def _path(name): return jht_home(paths=_PATHS, key=name)
# Stessa posizione e stessa forma di `.team-halted.flag` / `.burn-intent.flag`:
# chi deve leggerlo lo trova dove già cerca gli altri.
FLAG_NAME = ".team-standby.flag"
# Un record per transizione (enter|exit|wake_check): risponde a «quanto è stato
# in standby» e «perché non si è svegliato», le due domande che arriveranno.
# Lo stop esplicito dell'utente. Qui viene SOLO letto: uscire dallo standby con
# questo flag presente NON fa ripartire il team.
# L'ultimo sample del sensore usage: weekly_usage per i log e per lo status.

# Sessioni tmux a cui non si scrive MAI, nemmeno al risveglio: non sono agenti
# LLM in chat. Tenuta in sync con soft_pause_team.NEVER_MESSAGE (test dedicato).
#   SENTINELLA-WORKER — TUI usata come SENSORE (parse del pane /usage): un
#     messaggio la farebbe rispondere = un turno di modello per niente.
#   DOCTOR-WATCHDOG   — loop bash in tmux: un testo + Enter verrebbe ESEGUITO
#     dalla shell come comando.
NEVER_MESSAGE = {"SENTINELLA-WORKER", "DOCTOR-WATCHDOG"}

# Soglia di default per --wake-on-weekly: «riaccenditi appena il weekly scende
# sotto il 100%», cioè al reset del provider — il caso dell'incidente.
DEFAULT_WEEKLY_BELOW = 100.0

STATE_OFF = "off"          # nessun flag
STATE_ACTIVE = "active"    # standby in corso
STATE_EXPIRED = "expired"  # `until` passato: sveglia pendente, ma NON più muti
STATE_INVALID = "invalid"  # flag illeggibile o senza condizione di uscita

RESUME_TEXT = (
    "[STANDBY] [RIPRENDI] Zero-spend standby ended ({why}). Resume normal "
    "work: bridges and pacing automation are active again. Continue from "
    "your queue without waiting for more instructions."
)

# ── La PAUSA dell'utente (JHT-T181) ──────────────────────────────────────
# Stesso flag e stessi lettori dello standby (bridge, watchdog, doctor,
# heartbeat, stepcap tacciono, nessun respawn né refresh: gli agenti restano
# ACCESI col loro contesto), ma è un'altra cosa per chi la legge:
#   • è una decisione dell'utente («fermatevi, vi dico io quando ricominciare»),
#     non una sospensione tecnica per quota esaurita;
#   • l'ASSISTENTE non viene zittito: è la voce con cui l'utente parla con la
#     squadra e deve poter dire com'è davvero la situazione;
#   • la ripresa dice «riparti dal punto in cui eri», non «dalla tua coda».
# `manual: true` = l'utente ha detto «finché non dico io»: la condizione di uscita
# è la sua parola, con un TETTO (`MANUAL_MAX`) dopo il quale suona la sveglia
# come per ogni `until` — mai muti per sempre (un flag dimenticato acceso è
# l'incidente che questo modulo esiste per non riprodurre).
RESUME_PAUSE_TEXT = (
    "[RIPRENDI] The pause is over ({why}). Your session and context were never closed: "
    "pick up EXACTLY where you were, with the step you had in hand, and do not start over. "
    "Normal automation (bridges, pacing, heartbeat) is active again."
)
MODE_STANDBY = "standby"
MODE_PAUSE = "pause"
MANUAL_MAX = timedelta(days=7)
ASSISTANT = "ASSISTENTE"


def _now(now: Optional[datetime] = None) -> datetime:
    return now or datetime.now(timezone.utc)


def _parse_ts(value) -> Optional[datetime]:
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    # Naive → UTC: il flag lo scriviamo aware, ma un file toccato a mano non
    # deve far esplodere il confronto (stessa scelta di burn_intent).
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _parse_wake_on(value) -> Optional[dict]:
    """Normalizza `wake_on`: oggi solo `weekly_below` (float). None se inutile."""
    if not isinstance(value, dict):
        return None
    wb = value.get("weekly_below")
    if isinstance(wb, bool) or not isinstance(wb, (int, float)):
        return None
    return {"weekly_below": float(wb)}


def flag_path(home=None) -> Path:
    """Path del flag.

    `home=None` usa JHT_HOME alla chiamata. Un `home` esplicito mantiene la
    destinazione del chiamante, come per stepcap-watchdog e team_roster.
    """
    if home is None:
        return _path("STANDBY_FLAG")
    return Path(home) / FLAG_NAME


def read(home=None) -> Optional[dict]:
    """Payload del flag, o None se assente/illeggibile/SENZA condizione di
    uscita (fail-closed: non è uno standby valido)."""
    try:
        raw = flag_path(home).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    # Senza condizione di uscita non è uno standby: è il file dimenticato-acceso
    # che questo modulo esiste per non riprodurre.
    if _parse_ts(data.get("until")) is None and _parse_wake_on(data.get("wake_on")) is None:
        return None
    return data


BRAKE_REASON = "pi_spend_cap"
BRAKE_FLAG_MAX_BYTES = 1024 * 1024


def brake(home=None) -> Optional[dict]:
    """The pause of the spending brake (pi_spend_cap.py: logs/daily-halt.flag with reason «pi_spend_cap»), or None.

    It is not a standby and nothing here lifts it, but it is a pause all the same: the sessions stay on and nobody works.
    `status` without it said «operating normally» to an Assistente whose team had been stopped by its budget for minutes.
    {why, spent, ceiling, budget_usd, ends_at, resumes_at}; the dollars as the brake wrote them."""
    try:
        base = Path(home) if home is not None else _path("JHT_HOME")
        flag = base / "logs" / "daily-halt.flag"
        if not flag.is_file() or flag.is_symlink() or flag.stat().st_size > BRAKE_FLAG_MAX_BYTES:
            return None
        data = json.loads(flag.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("reason") != BRAKE_REASON:
        return None
    rec = data.get("pi_spend_cap") if isinstance(data.get("pi_spend_cap"), dict) else {}
    out = {"why": rec.get("why") if isinstance(rec.get("why"), str) else None}
    for key in ("spent", "ceiling", "budget_usd"):
        value = rec.get(key)
        out[key] = float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None
    for key in ("ends_at", "resumes_at"):
        out[key] = rec.get(key) if isinstance(rec.get(key), str) else None
    return out


def _usd(value) -> str:
    return "?" if value is None else ("%.2f" % value)


def brake_line(b: dict) -> str:
    why = b.get("why")
    if why == "budget":
        head = f"budget spent: {_usd(b['spent'])} USD of {_usd(b['budget_usd'] or b['ceiling'])} USD; it lifts with a new budget (jht budget set)"
    elif why == "period":
        head = f"budget period over at {b.get('ends_at') or '?'} ({_usd(b['spent'])} USD of {_usd(b['budget_usd'] or b['ceiling'])} USD)"
    elif why == "pace":
        when = b.get("resumes_at")
        head = (f"ahead of the budget pace: {_usd(b['spent'])} USD of {_usd(b['budget_usd'])} USD; "
                + (f"it resumes by itself at {when}" if when else "no resume before the period ends"))
    elif why == "credit":
        head = "the provider's credit is exhausted; it resumes when a call goes through again"
    elif why == "brake_error":
        head = "the spending brake could not read its limits; it resumes by itself when it reads them"
    else:
        head = f"spending ceiling reached ({_usd(b['spent'])} of {_usd(b['ceiling'])})"
    return f"PAUSED by the spending brake — {head}. Sessions stay on; nobody works."


def status(now: Optional[datetime] = None, home=None) -> dict:
    """Stato leggibile: {active, state, since, until, wake_on, reason, ...}."""
    base = {"active": False, "state": STATE_OFF, "since": None, "until": None,
            "wake_on": None, "reason": None, "requested_by": None,
            "mode": None, "manual": False}
    if not flag_path(home).exists():
        return base
    data = read(home)
    if data is None:
        # Il flag c'è ma non vale come standby: lo dice lo stato, così il
        # sentinel-bridge può rimuoverlo e loggarlo invece di ignorarlo muto.
        base["state"] = STATE_INVALID
        return base
    until = _parse_ts(data.get("until"))
    expired = until is not None and _now(now) >= until
    return {
        # `expired` NON è attivo: un lettore non resta muto oltre la scadenza
        # anche se chi doveva rimuovere il flag è morto. La sveglia (rimozione
        # + [RIPRENDI]) resta del sentinel-bridge al primo tick utile.
        "active": not expired,
        "state": STATE_EXPIRED if expired else STATE_ACTIVE,
        "since": data.get("since"),
        "until": data.get("until"),
        "wake_on": _parse_wake_on(data.get("wake_on")),
        "reason": data.get("reason"),
        "requested_by": data.get("requested_by"),
        "mode": MODE_PAUSE if data.get("mode") == MODE_PAUSE else MODE_STANDBY,
        "manual": data.get("manual") is True,
    }


def is_active(now: Optional[datetime] = None, home=None) -> bool:
    """True SOLO se lo standby esiste, è valido e non è scaduto. Mai solleva.

    È IL predicato: lo chiamano sia chi deve tacere (bridge) sia chi deve
    riaccendere (agent-watchdog, doctor-watchdog, stepcap-watchdog,
    team_roster, codex-auth-healer), così le due metà del team non possono
    più dare risposte opposte alla stessa domanda.
    """
    try:
        return bool(status(now, home)["active"])
    except Exception:      # noqa: BLE001 — un guard non può abbattere un bridge
        return False


def should_wake(weekly_usage=None, now: Optional[datetime] = None):
    """(wake, why) — la condizione di uscita è soddisfatta?

    • `until` raggiunto → sveglia a tempo.
    • `wake_on.weekly_below` con weekly_usage NOTO e sotto soglia → sveglia.
      weekly_usage=None (fetch fallito, provider senza weekly) NON sveglia:
      senza il dato la condizione non è verificabile, e il wake_check nel log
      dice perché non ci si è svegliati.
    """
    st = status(now)
    if st["state"] == STATE_EXPIRED:
        return True, "--until deadline reached"
    if st["state"] != STATE_ACTIVE:
        return False, None
    wake_on = st.get("wake_on") or {}
    threshold = wake_on.get("weekly_below")
    if (isinstance(threshold, (int, float))
            and isinstance(weekly_usage, (int, float))
            and float(weekly_usage) < float(threshold)):
        return True, f"weekly {weekly_usage:.0f}% below the {threshold:.0f}% threshold"
    return False, None


def log_event(event: str, **fields) -> None:
    """Appende una riga a logs/standby.jsonl. Best-effort: non deve mai far
    fallire la transizione che sta tracciando (stessa forma di burn_intent)."""
    try:
        _path("STANDBY_LOG").parent.mkdir(parents=True, exist_ok=True)
        row = {"ts": int(_now().timestamp()), "event": event}
        row.update(fields)
        row["ts_iso"] = _now().isoformat(timespec="seconds")
        with _path("STANDBY_LOG").open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except (OSError, TypeError, ValueError):
        pass


def last_weekly_usage():
    """weekly_usage dall'ultimo sample del sensore, o None. Solo per i log."""
    try:
        raw = _path("SENTINEL_JSONL").read_text(encoding="utf-8").strip().splitlines()
        for line in reversed(raw):
            try:
                s = json.loads(line)
            except (json.JSONDecodeError, ValueError):
                continue
            w = s.get("weekly_usage")
            if isinstance(w, (int, float)):
                return w
        return None
    except OSError:
        return None


def _atomic_write(payload: dict) -> None:
    _path("STANDBY_FLAG").parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".team-standby-", suffix=".tmp",
                               dir=str(_path("STANDBY_FLAG").parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, _path("STANDBY_FLAG"))
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def enter(reason: str = "", until=None, wake_on_weekly=None,
          by: str = "user", now: Optional[datetime] = None,
          mode: str = MODE_STANDBY, manual: bool = False) -> dict:
    """Scrive il flag di standby. SOLO il flag: chi vuole anche mettere in
    pausa gli agenti usa `activate()` (l'ordine giusto è flag prima, pausa poi:
    fra i due un tick di bridge non deve poter svegliare nessuno).

    Solleva ValueError senza una condizione di uscita valida: uno standby senza
    condizione di uscita non si scrive.
    """
    nowdt = _now(now)
    if mode not in (MODE_STANDBY, MODE_PAUSE):
        raise ValueError(f"unknown mode {mode!r}")
    if manual:
        # «finché non dico io»: la sveglia è il TETTO, la vera uscita è la parola dell'utente.
        if mode != MODE_PAUSE:
            raise ValueError("only a pause can wait for the user")
        until = nowdt + MANUAL_MAX
    until_dt = until if isinstance(until, datetime) else _parse_ts(until)
    if until_dt is not None and until_dt.tzinfo is None:
        until_dt = until_dt.replace(tzinfo=timezone.utc)
    wake_on = None
    if wake_on_weekly is not None:
        try:
            wake_on = {"weekly_below": float(wake_on_weekly)}
        except (TypeError, ValueError):
            wake_on = None
    if until_dt is None and wake_on is None:
        raise ValueError(
            "standby requires an exit condition: use --until <iso> or "
            "--wake-on-weekly [pct]")
    if until_dt is not None and until_dt <= nowdt:
        raise ValueError(f"--until is in the past ({until_dt.isoformat()}): "
                         "standby would already be expired")
    payload = {
        "since": int(nowdt.timestamp()),
        "until": until_dt.isoformat(timespec="seconds") if until_dt else None,
        "wake_on": wake_on,
        "reason": (reason or "").strip(),
        "requested_by": by,
    }
    if mode == MODE_PAUSE:
        # Solo la pausa porta i due campi: il flag dello standby resta com'era.
        payload["mode"] = MODE_PAUSE
        payload["manual"] = bool(manual)
    _atomic_write(payload)
    return payload


def _load_sibling(name: str, filename: str):
    """Import per path di una skill sorella (container prima, repo fallback)."""
    for cand in (Path("/app/shared/skills") / filename,
                 Path(__file__).resolve().parent / filename):
        try:
            if not cand.exists():
                continue
            spec = importlib.util.spec_from_file_location(name, cand)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
        except (OSError, ImportError, AttributeError, SyntaxError):
            continue
    return None


def activate(reason: str = "", until=None, wake_on_weekly=None,
             by: str = "user", now: Optional[datetime] = None,
             mode: str = MODE_STANDBY, manual: bool = False) -> dict:
    """Standby completo: (1) flag, (2) soft-pause CORE INCLUSI, (3) log enter.

    Il flag va scritto PRIMA della pausa: appena c'è, i bridge tacciono e i
    watchdog non nudgeano — così un tick che cade fra i due passi non può
    rimettere in moto quello che stiamo fermando. La pausa è la forma SOFT
    (mai freeze_team: gli Esc abortiscono il turno e lasciano scritture a
    metà — qui non c'è urgenza, la quota è già finita).
    """
    payload = enter(reason=reason, until=until, wake_on_weekly=wake_on_weekly,
                    by=by, now=now, mode=mode, manual=manual)
    paused = None
    sp = _load_sibling("soft_pause_team", "soft_pause_team.py")
    if sp is not None and hasattr(sp, "pause_all"):
        try:
            if mode == MODE_PAUSE:
                # Chi ha chiesto la pausa dall'Assistente non ha bisogno di un secondo avviso.
                paused, _skipped = sp.pause_all(include_core=True, reason=reason, mode=MODE_PAUSE,
                                                notify_assistant=(by != "assistente"))
            else:
                paused, _skipped = sp.pause_all(include_core=True, reason=reason)
        except Exception as e:                                  # noqa: BLE001
            print(f"[standby] WARN soft pause failed: {e}", file=sys.stderr)
    else:
        print("[standby] WARN soft_pause_team could not be loaded: flag written "
              "but agents were NOT notified — pause them manually", file=sys.stderr)
    log_event("enter", reason=payload["reason"], mode=mode, manual=bool(manual),
              weekly_usage=last_weekly_usage(),
              agents_paused=(len(paused) if paused is not None else None),
              until=payload.get("until"), wake_on=payload.get("wake_on"),
              requested_by=by)
    return {"payload": payload, "agents_paused": paused}


def _list_sessions():
    from delivery_sessions import sessions
    return sessions(runner=subprocess.run, home=_path("STANDBY_FLAG").parent)


# Seconds this caller waits for the transport before it sees the deadline (JHT_TMUX_SEND_WAIT_STANDBY_S; the old
# JHT_TMUX_SEND_WAIT_S, one name for every caller, still sets it when the caller's own is absent).
TMUX_SEND_WAIT_S = float(os.environ.get("JHT_TMUX_SEND_WAIT_STANDBY_S", os.environ.get("JHT_TMUX_SEND_WAIT_S", "15")))
# >>> tmux_send_run bootstrap (the same text in every caller: shared/skills/tmux_send_run_bootstrap.txt, scripts/sync_tmux_send_bootstrap.py)
# `subprocess.run(..., timeout=N)` KILLS jht-tmux-send at the deadline; between its paste and its Enter that
# leaves a paste in the composer with no Enter (TEST 5, 27/10). tmux_send_run.py waits as long, raises the same
# TimeoutExpired, and lets the transport finish; without the module the old call is kept.
_tmux_send_run_module = None


def _transport_run(args, timeout, text=True):
    global _tmux_send_run_module
    if _tmux_send_run_module is None:
        import importlib.util
        _tmux_send_run_module = False
        here = Path(__file__).resolve().parent
        for cand in (here / "tmux_send_run.py", Path("/app/shared/skills/tmux_send_run.py"),
                     here.parent / "shared" / "skills" / "tmux_send_run.py"):
            if cand.is_file():
                try:
                    spec = importlib.util.spec_from_file_location("tmux_send_run", cand)
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    _tmux_send_run_module = mod
                    break
                except (OSError, ImportError, SyntaxError):
                    continue
    if _tmux_send_run_module:
        return _tmux_send_run_module.run(args, timeout, text=text)
    return subprocess.run(args, capture_output=True, text=text, timeout=timeout)
# <<< tmux_send_run bootstrap


def _send(session: str, message: str) -> bool:
    try:
        r = _transport_run(["jht-tmux-send", session, message], TMUX_SEND_WAIT_S, text=False)
        return r.returncode == 0
    except (subprocess.TimeoutExpired, OSError):
        return False


def wake(why: str = "", weekly_usage=None, now: Optional[datetime] = None) -> dict:
    """Uscita dallo standby, nell'ORDINE obbligato del ticket:

      1. rimuove `.team-standby.flag` (PRIMA di qualunque messaggio: se il
         flag è ancora lì, watchdog e bridge risilenzierebbero gli agenti
         appena svegliati);
      2. manda `[RIPRENDI]` a tutti i ruoli, core inclusi — MA con
         `.team-halted.flag` presente NON manda niente: lo stop dell'utente
         vince, uscire dallo standby non fa ripartire un team fermato;
      3. logga l'uscita su logs/standby.jsonl.

    Idempotente: senza flag ritorna {removed: False} e non manda nulla.
    """
    payload = None
    try:
        payload = json.loads(_path("STANDBY_FLAG").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        payload = None
    try:
        _path("STANDBY_FLAG").unlink()
        removed = True
    except OSError:
        removed = False
    if not removed:
        return {"removed": False, "resumed": 0, "halted": False, "why": why}

    halted = _path("HALTED_FLAG").exists()
    resumed = 0
    reached, not_reached = [], []
    # Chi l'utente ha messo in pausa DA SOLO (agent_pause.py) non riparte perché riparte la squadra.
    alone = _load_sibling("agent_pause", "agent_pause.py")
    try:
        alone_paused = set(alone.paused_sessions(home=_path("STANDBY_FLAG").parent)) if alone is not None else set()
    except Exception:                                           # noqa: BLE001
        alone_paused = set()
    was_pause = isinstance(payload, dict) and payload.get("mode") == MODE_PAUSE
    if not halted:
        msg = (RESUME_PAUSE_TEXT if was_pause else RESUME_TEXT).format(why=(why or "manual exit"))
        for s in _list_sessions():
            if s in NEVER_MESSAGE or s in alone_paused:
                continue
            if was_pause and s == ASSISTANT and (payload or {}).get("requested_by") == "assistente":
                continue
            if _send(s, msg):
                resumed += 1
                reached.append(s)
            else:
                not_reached.append(s)
                from delivery_status import report
                report("message_not_delivered", home=_path("STANDBY_FLAG").parent)
    since = (payload or {}).get("since") if isinstance(payload, dict) else None
    standby_s = None
    if isinstance(since, (int, float)):
        standby_s = max(0, int(_now(now).timestamp() - since))
    log_event("exit", reason=(why or "manual exit"),
              weekly_usage=(weekly_usage if weekly_usage is not None
                            else last_weekly_usage()),
              agents_resumed=resumed, halted=halted, standby_s=standby_s)
    return {"removed": True, "resumed": resumed, "halted": halted, "why": why,
            "reached": reached, "not_reached": not_reached}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        prog="standby",
        description="Zero-spend team standby (also pauses core roles; bridges "
                    "retain the wake-up mechanism)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("status", help="current standby status")
    p_st.add_argument("--json", action="store_true", help="output machine-readable")

    p_ac = sub.add_parser(
        "active",
        help="predicate for shell scripts: exit 0 when standby is ACTIVE, 1 "
             "when it is not (off/expired/invalid), 3 on internal error")
    p_ac.add_argument("-q", "--quiet", action="store_true",
                      help="no stdout; only the exit code matters")

    p_on = sub.add_parser("on", help="enter standby (requires an exit condition)")
    p_on.add_argument("--reason", default="", help="reason (recorded in logs)")
    p_on.add_argument("--until", default=None,
                      help="timed exit: ISO 8601 (for example 2026-08-03T09:00:00Z)")
    p_on.add_argument("--wake-on-weekly", nargs="?", const=DEFAULT_WEEKLY_BELOW,
                      type=float, default=None, metavar="PCT",
                      help=f"conditional exit: wake when weekly usage falls "
                           f"below PCT (default {DEFAULT_WEEKLY_BELOW:.0f})")
    p_on.add_argument("--by", default="user", help="requester (default: user)")
    p_on.add_argument("--pause", action="store_true",
                      help="the user's PAUSE (JHT-T181): sessions stay on, the Assistente "
                           "stays reachable, [RIPRENDI] says \"pick up where you were\"")
    p_on.add_argument("--manual", action="store_true",
                      help="with --pause: wait for the user's word to resume (the exit "
                           "condition is the user; hard cap 7 days, then the wake-up rings)")

    p_off = sub.add_parser("off", help="leave standby now (remove flag, then [RIPRENDI])")
    p_off.add_argument("--reason", default="", help="reason (recorded in logs)")

    args = ap.parse_args(argv)

    if args.cmd == "active":
        # Una PAROLA su stdout (non solo l'exit code): è quello che permette al
        # chiamante bash di distinguere «non in standby» da «non ho potuto
        # rispondere» e ricadere sul vecchio `[ -e <flag> ]` invece di
        # riaccendere il team per un errore Python.
        st = status()
        if not args.quiet:
            print(st["state"])
        return 0 if st["active"] else 1

    if args.cmd == "status":
        st = status()
        held = brake()
        if args.json:
            print(json.dumps(dict(st, brake=held), ensure_ascii=False))
            return 0
        if held is not None:
            # the brake's pause first: it is the one that holds the team whatever the standby says
            print(brake_line(held))
        if st["state"] == STATE_ACTIVE:
            cond = []
            if st.get("until"):
                cond.append(f"until {st['until']}")
            wo = st.get("wake_on") or {}
            if wo.get("weekly_below") is not None:
                cond.append(f"wake at weekly < {wo['weekly_below']:.0f}%")
            print(f"STANDBY ACTIVE — {'; '.join(cond)}"
                  f" (reason: {st.get('reason') or 'not provided'}).")
            print("Bridges sample silently; sentinel-bridge handles wake-up.")
        elif st["state"] == STATE_EXPIRED:
            print("STANDBY EXPIRED — wake-up pending: sentinel-bridge will "
                  "perform it on the next tick (remove flag, then [RIPRENDI]).")
        elif st["state"] == STATE_INVALID:
            print("INVALID standby flag (no exit condition): it does not count "
                  "as standby and sentinel-bridge will remove it.")
        elif held is None:
            print("STANDBY off — the team is operating normally.")
        return 0

    if args.cmd == "on":
        try:
            res = activate(reason=args.reason, until=args.until,
                           wake_on_weekly=args.wake_on_weekly, by=args.by,
                           mode=MODE_PAUSE if args.pause else MODE_STANDBY,
                           manual=args.manual)
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr)
            return 2
        payload = res["payload"]
        paused = res["agents_paused"]
        cond = payload.get("until") or (
            f"weekly < {payload['wake_on']['weekly_below']:.0f}%"
            if payload.get("wake_on") else "?")
        print(f"STANDBY active (exit: {cond}).")
        print(f"Paused agents: "
              f"{len(paused) if paused is not None else 'N/A (pause failed)'}."
              f" Bridges continue sampling and will handle wake-up.")
        return 0

    if args.cmd == "off":
        res = wake(why=(args.reason or "jht standby off"))
        if not res["removed"]:
            print("STANDBY was not active.")
        elif res["halted"]:
            print("Standby flag removed. Team was NOT restarted: "
                  ".team-halted.flag is present (the user's stop takes "
                  "precedence). Run `jht team start` when ready.")
        else:
            print(f"STANDBY ended: [RIPRENDI] sent to {res['resumed']} sessions.")
        return 0

    return 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except SystemExit:
        raise
    except Exception as _e:      # noqa: BLE001
        # MAI exit 1 per un guasto: 1 significa «non in standby» per i
        # chiamanti shell. 3 = «non lo so», e loro ricadono sul fallback.
        print(f"[standby] internal ERROR: {_e}", file=sys.stderr)
        sys.exit(3)
