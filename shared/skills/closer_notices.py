#!/usr/bin/env python3
"""What the CLOSER tells the user: in the user's language, and one summary per round.

Why. On 14/09 position 1817 stopped with `ats_unsupported` and the user got a
Telegram message in English ("CLOSER stopped before any blind retry. Reason:
ats_unsupported…") while the profile is Italian; six more LinkedIn positions
were about to send six more of the same. The facts were right, the delivery
was not: a stop the user cannot act on one by one is a list, and it has to be
readable.

1. `stop_message(reason, detail, position_id)` — the per-position stop, in the
   language of the profile (`shared/i18n.py`: i18n-prefs.json → JHT_LANG →
   host.env), saying why and what the user can do. The technical reason and
   detail stay at the end, in brackets, for support.
2. `defer(position_id, reason, url)` — every stop that is not a form question
   (14/09): nothing is sent now, the stop joins the pending
   list, one line per position (the latest stop wins). `flush()` sends ONE message for all
   of them; the CLOSER runs `closer_notices.py flush` when it ends its round.
   If a stop waits longer than FLUSH_AFTER (the CLOSER died before the end of
   its round), the next `defer` flushes by itself.
3. The prose of the form questions (`question_dashboard_hint`,
   `question_essential_note`, `question_telegram_hint`, `email_stop_message`).
   NOT the head of a question: "CLOSER needs one required application answer
   before it can continue.\\nQuestion: …\\nField type: …\\nOptions:" up to the
   first blank line is read by web/lib/application-answer-request.ts and by
   the Telegram reply matcher. Only what follows the blank line is localized.

State: $JHT_HOME/.cache/apply-flow/notices.json, written atomically. A key per
position + reason + authorisation instant: a rerun of the same stop is not a
second line, a stop after the user authorised the position again is — and it
replaces that position's older pending line (patch 20, 14/09: 2071 and 1798
were listed twice, once per authorisation).

The message goes through agents/_tools/jht-notify-user, which accepts a
source id only with its action and payload (source metadata incomplete →
exit 1): patch 20 flushed nothing for that, behind a test with a fake notifier.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

SHARED = Path(__file__).resolve().parents[1]
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

import i18n  # noqa: E402

try:
    from external_content import flatten_to_one_line
except ImportError:  # pragma: no cover - package import
    from shared.skills.external_content import flatten_to_one_line

# Reasons with their own why/action text. Any other reason gets the default.
KNOWN_REASONS = (
    "ats_unsupported",
    "ats_conflict",
    "linkedin_manual_apply",
    "application_form_embedded",
    "application_redirect_untrusted",
    "generic_form_missing",
    "vacancy_closed",
    "captcha",
    "two_factor",
    "login_required",
    "account_creation",
    "cover_letter_required",
    "cv_pdf_layout_bad",
    "cv_pdf_check_unavailable",
    "submit_outcome_unknown",
    "receipt_missing",
    "confirmation_ambiguous",
    "page_unavailable",
    "browser_uncertainty",
    "url_refused",
    "page_not_found",
    "bot_protection",
    "page_temporarily_unavailable",
    # Every stop goes to the summary now (14/09): the live round
    # had 8 separate notices, 6 of them the same LinkedIn stop. A sent or
    # probably sent email must never read as "nothing was sent".
    "receipt_incomplete",
    "send_outcome_unknown",
    "unknown_required_control",
)
FLUSH_AFTER = timedelta(hours=6)
SOURCE_ACTION = "closer_digest"
KEEP_SENT = 500
MAX_LINES = 25


# ── localisation ────────────────────────────────────────────────────────────


class _Blank(dict):
    def __missing__(self, key: str) -> str:
        return ""


def text(key: str, **params: Any) -> str:
    """The catalog string for `key` in the user's language, with {named} fields."""
    template = i18n.t(key)
    try:
        return template.format_map(_Blank({k: "" if v is None else v for k, v in params.items()}))
    except (ValueError, IndexError):
        return template


def localized(key: str, default: str, **params: Any) -> str:
    """`text(key)`, or `default` when the key is unknown or anything fails.

    For callers whose message must go out whatever happens (a question that
    does not leave blocks the application): never an exception, never a key.
    """
    try:
        if i18n.t(key) == key:
            return default
        rendered = text(key, **params)
    except Exception:
        return default
    return rendered if rendered.strip() else default


def reason_why(reason: str) -> str:
    key = f"closer.reason.{reason}.why"
    value = i18n.t(key)
    return value if value != key else text("closer.reason.default.why")


def reason_action(reason: str) -> str:
    key = f"closer.reason.{reason}.action"
    value = i18n.t(key)
    return value if value != key else text("closer.reason.default.action")


# ── the database, best effort ───────────────────────────────────────────────


def _jht_home() -> Path:
    return Path(os.environ.get("JHT_HOME") or (Path.home() / ".jht"))


def _db_path() -> Path:
    return Path(os.environ["JHT_DB"]) if os.environ.get("JHT_DB") else _jht_home() / "jobs.db"


def _position(position_id: int) -> dict[str, str]:
    """Title, company and authorisation instant; empty strings when unreadable."""
    empty = {"title": "", "company": "", "apply_requested_at": ""}
    db = _db_path()
    if not db.is_file():
        return empty
    try:
        with contextlib.closing(sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=5)) as conn:
            columns = {row[1] for row in conn.execute("PRAGMA table_info(positions)")}
            wanted = [c for c in ("title", "company", "apply_requested_at") if c in columns]
            if not wanted:
                return empty
            row = conn.execute(f"SELECT {', '.join(wanted)} FROM positions WHERE id = ?", (int(position_id),)).fetchone()
    except (sqlite3.Error, ValueError, OSError):
        return empty
    if not row:
        return empty
    found = dict(empty)
    for name, value in zip(wanted, row):
        # Scraped from the vacancy: no bidi overrides or format characters in a notice.
        found[name] = flatten_to_one_line(value)
    return found


def _position_label(position_id: int, facts: Mapping[str, str]) -> str:
    if facts.get("title") and facts.get("company"):
        return text("closer.position.full", id=position_id, title=facts["title"], company=facts["company"])
    if facts.get("title"):
        return text("closer.position.title", id=position_id, title=facts["title"])
    return text("closer.position.bare", id=position_id)


# ── per-position messages ───────────────────────────────────────────────────


def _stop(key: str, reason: str, detail: str, position_id: int, default: str) -> str:
    try:
        return localized(
            key,
            default,
            position=_position_label(position_id, _position(position_id)),
            why=reason_why(reason),
            action=reason_action(reason),
            reason=reason,
            detail=flatten_to_one_line(detail)[:300],
        )
    except Exception:
        return default


def stop_message(reason: str, detail: str, position_id: int, default: str = "") -> str:
    """The stop of one application, in the user's language (`default` if that fails)."""
    return _stop("closer.stop.message", reason, detail, position_id, default)


def email_stop_message(reason: str, detail: str, position_id: int, default: str = "") -> str:
    """The stop of an email application, in the user's language (`default` if that fails)."""
    return _stop("closer.email.stop", reason, detail, position_id, default)


def question_dashboard_hint(default: str = "") -> str:
    return localized("closer.question.dashboard_hint", default)


def question_essential_note(default: str = "") -> str:
    return localized("closer.question.essential_note", default)


def question_telegram_hint(code: str, default: str = "") -> str:
    """The code stays the same token: application_answers._CODE finds it anywhere."""
    hint = localized("closer.question.telegram_hint", default, code=code)
    return hint if code in hint else default


# ── the per-round summary ───────────────────────────────────────────────────


def _state_path() -> Path:
    return _jht_home() / ".cache" / "apply-flow" / "notices.json"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _read_state(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"version": 1, "pending": [], "sent": []}
    except (OSError, ValueError):
        # An unreadable file must not swallow the stops: start again, the
        # checkpoints still hold every one of them.
        return {"version": 1, "pending": [], "sent": []}
    if not isinstance(value, dict):
        return {"version": 1, "pending": [], "sent": []}
    value.setdefault("pending", [])
    value.setdefault("sent", [])
    return value


def _write_state(path: Path, state: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    )
    try:
        with handle:
            json.dump(state, handle, ensure_ascii=False, sort_keys=True)
        os.chmod(handle.name, 0o600)
        os.replace(handle.name, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(handle.name)
        raise


def _entry_key(position_id: int, reason: str, authorised_at: str) -> str:
    return f"{int(position_id)}:{reason}:{authorised_at}"


def _entry_position(entry: Mapping[str, Any]) -> int | None:
    try:
        return int(entry.get("position_id"))
    except (TypeError, ValueError):
        return None


def _latest_per_position(pending: list[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The last pending entry of each position, in queue order."""
    last: dict[Any, int] = {}
    for index, entry in enumerate(pending):
        last[_entry_position(entry)] = index
    return [entry for index, entry in enumerate(pending) if last[_entry_position(entry)] == index]


def defer(position_id: int, reason: str, url: str, *, sheet: str = "") -> None:
    """Queue a site stop for the round's summary instead of notifying now.

    `sheet` is the name of the file with the material to apply by hand (linkedin_manual.py): its line also carries the link.
    """
    path = _state_path()
    state = _read_state(path)
    facts = _position(position_id)
    key = _entry_key(position_id, reason, facts["apply_requested_at"])
    known = {entry.get("key") for entry in state["pending"]} | set(state["sent"])
    if key not in known:
        # One line per position: a newer stop replaces the older pending one.
        state["pending"] = [
            entry for entry in state["pending"] if _entry_position(entry) != int(position_id)
        ]
        try:
            host = (urllib.parse.urlsplit(str(url)).hostname or "").casefold()
        except ValueError:
            host = ""
        state["pending"].append({
            "key": key,
            "position_id": int(position_id),
            "reason": str(reason),
            "host": host,
            "at": _now().isoformat(),
            **({"sheet": str(sheet), "url": str(url)} if sheet else {}),
        })
        _write_state(path, state)
    oldest = min((entry.get("at", "") for entry in state["pending"]), default="")
    try:
        stale = bool(oldest) and _now() - datetime.fromisoformat(oldest) > FLUSH_AFTER
    except ValueError:
        stale = True
    if stale:
        flush()


def summary_message(pending: list[Mapping[str, Any]]) -> str:
    lines = [text("closer.digest.header", count=len(pending))]
    for entry in pending[:MAX_LINES]:
        pid = int(entry["position_id"])
        action = reason_action(str(entry["reason"]))
        if entry["reason"] == "linkedin_manual_apply" and not entry.get("sheet"):
            action = text("closer.by_hand.no_sheet")  # no file was written: never «the material is ready»
        lines.append(text(
            "closer.digest.line",
            position=_position_label(pid, _position(pid)),
            why=reason_why(str(entry["reason"])),
            action=action,
            host=flatten_to_one_line(entry.get("host", "")),
        ))
        if entry.get("sheet"):
            lines.append("  " + text(
                "closer.by_hand.material",
                url=flatten_to_one_line(entry.get("url", "")),
                file=flatten_to_one_line(entry["sheet"]),
            ))
    if len(pending) > MAX_LINES:
        lines.append(text("closer.digest.more", count=len(pending) - MAX_LINES))
    lines.append("")
    lines.append(text("closer.digest.footer"))
    return "\n".join(lines)


def _default_notifier(*, message: str, source_id: str, payload: Mapping[str, Any]) -> str:
    candidates = [
        shutil.which("jht-notify-user"),
        "/app/agents/_tools/jht-notify-user",
        str(Path(__file__).resolve().parents[2] / "agents" / "_tools" / "jht-notify-user"),
    ]
    executable = next((value for value in candidates if value and Path(value).is_file()), None)
    if not executable:
        raise RuntimeError("jht-notify-user is unavailable")
    command = [
        executable, "--agent", "closer", "--kind", "digest",
        "--source-id", source_id,
        "--source-action", SOURCE_ACTION,
        "--source-payload", json.dumps(dict(payload), sort_keys=True),
    ]
    if os.environ.get("JHT_APPLY_FLOW_NO_EXTERNAL_NOTIFY") == "1":
        command.append("--no-telegram")
    command.append(message)
    result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        raise RuntimeError(f"jht-notify-user failed with exit {result.returncode}")
    return result.stdout.strip()


def flush(notifier: Callable[..., Any] | None = None) -> dict[str, Any]:
    """Send the pending site stops as one message. Returns {status, count}."""
    path = _state_path()
    state = _read_state(path)
    queued = list(state["pending"])
    if not queued:
        return {"status": "empty", "count": 0}
    # Every queued key is settled by this message, the replaced lines too.
    keys = [str(entry.get("key")) for entry in queued]
    pending = _latest_per_position(queued)
    source_id = "closer-digest:" + hashlib.sha256("\n".join(keys).encode("utf-8")).hexdigest()[:24]
    message = summary_message(pending)
    payload = {"position_ids": [_entry_position(entry) for entry in pending]}
    try:
        (notifier or _default_notifier)(message=message, source_id=source_id, payload=payload)
    except Exception as exc:
        # Kept pending: the next flush tries again with the same source id, so
        # a message that did reach the database is not duplicated.
        return {"status": "failed", "count": len(pending), "error": type(exc).__name__}
    state = _read_state(path)
    sent_now = set(keys)
    state["pending"] = [entry for entry in state["pending"] if entry.get("key") not in sent_now]
    state["sent"] = (list(state["sent"]) + keys)[-KEEP_SENT:]
    _write_state(path, state)
    return {"status": "sent", "count": len(pending), "source_id": source_id}


def notify_daily_cap(
    notifier: Callable[..., Any] | None = None, *, today: str | None = None, queue: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Tell the person, once a local day, that authorised applications wait for the daily cap of sends.

    The queue closes by itself (`daily_cap_reached`) and the person would see only a yes that does not go out. Asked at the end
    of a round (`flush`) and at every plain read of the queue, so a yes given later in the day is told too. The LinkedIn
    positions are not counted: they wait for no cap. The day is the one of the person, and it is written after the message
    left: a message that did not leave is tried again.
    """
    try:
        import apply_gate
        from linkedin_address import is_linkedin_address
    except ImportError:  # pragma: no cover - package import
        from shared.skills import apply_gate
        from shared.skills.linkedin_address import is_linkedin_address
    queue = queue if queue is not None else apply_gate.application_queue()
    waiting = [int(item["position_id"]) for item in queue.get("held", []) if item.get("reason") == "daily_cap_reached"]
    if queue["reason"] == "daily_cap_reached":
        waiting += [int(item["position_id"]) for item in queue["positions"] if not is_linkedin_address(item.get("url"))]
    if not waiting:
        return {"status": "empty", "count": 0}
    day = today or apply_gate._user_day()[0]
    path = _state_path()
    if _read_state(path).get("daily_cap_day") == day:
        return {"status": "already_sent", "count": len(waiting)}
    message = text("closer.daily_cap.message", cap=queue["max_per_day"], count=len(waiting))
    try:
        (notifier or _default_notifier)(
            message=message, source_id=f"closer-daily-cap:{day}", payload={"position_ids": waiting}
        )
    except Exception as exc:
        return {"status": "failed", "count": len(waiting), "error": type(exc).__name__}
    _write_state(path, {**_read_state(path), "daily_cap_day": day})
    return {"status": "sent", "count": len(waiting)}


def _tell_once(key: str, message: str, position_id: int, notifier: Callable[..., Any] | None) -> bool:
    """One message of its own, once per key: kept with the keys of the summary, written after the message left."""
    path = _state_path()
    if key in _read_state(path)["sent"]:
        return False
    (notifier or _default_notifier)(
        message=message, source_id="closer-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:24],
        payload={"position_ids": [position_id]},
    )
    state = _read_state(path)
    state["sent"] = (list(state["sent"]) + [key])[-KEEP_SENT:]
    _write_state(path, state)
    return True


def _gate():
    try:
        import apply_gate
    except ImportError:  # pragma: no cover - package import
        from shared.skills import apply_gate
    return apply_gate


# Longer than any step lives after its click: the site's answer, the code by email and the answer to the code take minutes.
STEP_MAX = timedelta(hours=1)


def _step_alive() -> bool | None:
    """Is a step that sends (a site or an email) running in this container? None where processes cannot be listed."""
    found = list(Path("/proc").glob("[0-9]*/cmdline"))
    for entry in found:
        with contextlib.suppress(OSError):  # gone meanwhile
            if any(name in entry.read_bytes() for name in (b"apply_flow.py", b"email_application.py")):
                return True
    return False if found else None


def _told_by_the_step(position_id: int, asked_at: str) -> bool:
    """Did the step stop by itself after the click and say so? Sent, or in a summary that may still leave: not for ever, the
    CLOSER that sends it may be gone. A stop for the CV's layout is of before the click: the same yes goes on after it."""
    state = _read_state(_state_path())
    recent = (_now() - STEP_MAX).isoformat()
    keys = [*state["sent"], *(entry.get("key") for entry in state["pending"] if str(entry.get("at")) > recent)]
    said = {str(key).split(":", 2)[1] for key in keys if str(key).startswith(f"{position_id}:") and str(key).endswith(f":{asked_at}")}
    return bool(said - set(_gate().CV_LAYOUT_REASONS))


def _drop_pending(position_id: int) -> None:
    """The line of a summary that never left, for a position whose person has just been told."""
    state = _read_state(_state_path())
    kept = [entry for entry in state["pending"] if _entry_position(entry) != position_id]
    if len(kept) != len(state["pending"]):
        _write_state(_state_path(), {**state, "pending": kept})


def notify_earlier_sends(notifier: Callable[..., Any] | None = None, *, queue: Mapping[str, Any]) -> int:
    """A new yes for an application that may already have gone out: say so, once per yes. The number of messages sent.

    Also for the yes of that send, when the step was killed in the middle (the team stopped, the computer off) and told nobody:
    not while a step is alive, and not when the step said it by itself.
    """
    gate, told = _gate(), 0
    unresolved = {gate.EARLIER_SEND, *(f"email_{state}" for state in gate.EMAIL_UNRESOLVED_STATES)}
    alive = _step_alive()  # before the records are read: a step that ends meanwhile has written its own by then
    for item in queue.get("held", []):
        if item.get("reason") not in unresolved:
            continue
        pid = int(item["position_id"])
        facts = _position(pid)
        with contextlib.closing(sqlite3.connect(f"{_db_path().resolve().as_uri()}?mode=ro", uri=True, timeout=5)) as conn:
            since = gate._parse_instant(gate.earlier_send(conn, pid) or gate._earlier_email(conn, pid))
        asked = gate._parse_instant(facts["apply_requested_at"])
        if since is None or asked is None:
            continue
        if asked <= since and (
            (alive is not False and _now() - since < STEP_MAX) or _told_by_the_step(pid, facts["apply_requested_at"])
        ):
            continue
        message = text("closer.earlier_send.message", position=_position_label(pid, facts), day=since.date().isoformat())
        if _tell_once(f"earlier:{pid}:{facts['apply_requested_at']}", message, pid, notifier):
            _drop_pending(pid)
            told += 1
    return told


def _told_on_arrival(position_id: int, instant: Any) -> bool:
    """Did the pull of the website already tell the person about this yes (web_action_notice.py), with the same words?"""
    at = _gate()._parse_instant(instant)
    if at is None:
        return False
    source = f"web-action:apply_authorized_from_web:apply:{position_id}:{(at - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(milliseconds=1)}"
    try:
        with contextlib.closing(sqlite3.connect(f"{_db_path().resolve().as_uri()}?mode=ro", uri=True, timeout=5)) as conn:
            return conn.execute("SELECT 1 FROM pending_user_messages WHERE source_id = ? LIMIT 1", (source,)).fetchone() is not None
    except sqlite3.Error:
        return False


def notify_website_yes(notifier: Callable[..., Any] | None = None, *, queue: Mapping[str, Any]) -> int:
    """Applications authorised on the website, where a yes sends nothing in this version: why they are still, and where to give
    it. One message for all the new ones, once per yes; one given before an update is told here."""
    fresh = []
    sent = set(_read_state(_state_path())["sent"])
    for item in queue.get("held", []):
        if item.get("reason") == _gate().WEB_YES_CLOSED:
            pid = int(item["position_id"])
            facts = _position(pid)
            key = f"web_yes:{pid}:{facts['apply_requested_at']}"
            if key not in sent and not _told_on_arrival(pid, facts["apply_requested_at"]):
                fresh.append((key, pid, _position_label(pid, facts)))
    if not fresh:
        return 0
    shown = ", ".join(label for _, _, label in fresh[:MAX_LINES]) + (" …" if len(fresh) > MAX_LINES else "")
    keys = [key for key, _, _ in fresh]
    (notifier or _default_notifier)(
        message=text("closer.web_yes.message", positions=shown),
        source_id="closer-" + hashlib.sha256("\n".join(keys).encode("utf-8")).hexdigest()[:24],
        payload={"position_ids": [pid for _, pid, _ in fresh]},
    )
    path = _state_path()
    state = _read_state(path)
    state["sent"] = (list(state["sent"]) + keys)[-KEEP_SENT:]
    _write_state(path, state)
    return 1


def notify_withdrawn_yeses(notifier: Callable[..., Any] | None = None, *, queue: Mapping[str, Any] | None = None) -> int:
    """The yeses the database took back (`apply_yes_withdrawn`): narrowed in the broker too, and told when the vacancy
    changed. An exclusion is the person's own doing: no message. A row stays until both are done."""
    del queue  # the same call as the others; the rows are the source
    try:
        import apply_notary
    except ImportError:  # pragma: no cover - package import
        from shared.skills import apply_notary
    told = 0
    with contextlib.closing(sqlite3.connect(_db_path(), timeout=10)) as conn:
        if not _gate()._table_exists(conn, "apply_yes_withdrawn"):
            return 0
        for pid, reason, at in conn.execute("SELECT position_id, reason, at FROM apply_yes_withdrawn").fetchall():
            done, _status = apply_notary.revoke(pid, at)
            again = conn.execute("SELECT apply_requested FROM positions WHERE id = ?", (pid,)).fetchone()
            if reason == "changed" and not (again and again[0] == 1):
                label = _position_label(pid, _position(pid))
                since = _gate().earlier_send(conn, pid)
                # «Nothing was sent» only when no send had started.
                message = text("closer.changed.message", position=label) if not since else text(
                    "closer.earlier_send.message", position=label, day=since[:10])
                told += _tell_once(f"changed:{pid}:{at}", message, pid, notifier)
            if done:
                conn.execute("DELETE FROM apply_yes_withdrawn WHERE position_id = ? AND at = ?", (pid, at))
                conn.commit()
    return told


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CLOSER notices: send the round's summary")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("flush", help="send the pending site stops as one message, and once a day that the daily cap is reached")
    sub.add_parser("pending", help="print the pending stops as JSON")
    args = parser.parse_args(argv)
    if args.command == "pending":
        print(json.dumps(_read_state(_state_path())["pending"], ensure_ascii=False))
        return 0
    result = flush()
    result["daily_cap"] = cap = notify_daily_cap()
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] in {"sent", "empty"} and cap["status"] != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
