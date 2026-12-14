"""One yes, one send: what used to lose the mark of a click, to take one yes for another vacancy, or to click too early.

Synthetic pages, invented positions, a temporary jobs.db; no network and no broker.
"""
from __future__ import annotations

import contextlib
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared" / "skills"))
sys.path.insert(0, str(ROOT / "tests"))

import apply_flow  # noqa: E402
import apply_gate  # noqa: E402
import apply_notary  # noqa: E402
import closer_notices  # noqa: E402
import test_icims_apply as icims  # noqa: E402
from apply_flow import ApplicationFlow, FlowCheckpoint  # noqa: E402
from test_apply_cap_reservation import _home, _reservations  # noqa: E402
from test_apply_flow import GateVerdict, ashby_form, cv_path, page  # noqa: E402,F401

URL = "https://jobs.ashbyhq.com/example/00000000-0000-0000-0000-000000000041/application"
NO_CONFIRMATION = ashby_form().replace("document.body.innerHTML", "window.ignored")


def later(minutes=5):
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def flow(home, cv, url=URL, *, mode="authorised", **kw):
    kw.setdefault("authorisation_claimer", lambda **_k: GateVerdict(True))
    return ApplicationFlow(
        position_id=41, url=url, cv_path=cv, db_path=home / "jobs.db",
        profile={"name": "Test Candidate", "contacts": {"email": "candidate@example.invalid"}},
        essentials_checker=lambda **_k: [], cv_checker=lambda _p: {"ok": True},
        gate_checker=lambda **_k: GateVerdict(True, context={"mode": mode, "at": later()}),
        notifier=lambda **_k: "1", applied_recorder=lambda **_k: None, confirmation_timeout_ms=300, **kw)


def run(page, home, cv, html=NO_CONFIRMATION, **kw):  # noqa: F811
    page.set_content(html)
    result = flow(home, cv, **kw).run(page=page, navigate=False)
    return result, page.evaluate("window.submitCount")


def saved():
    return json.loads(apply_gate.checkpoint_path(41).read_text())


def rows(home, sql, *params):
    with contextlib.closing(sqlite3.connect(home / "jobs.db")) as conn:
        found = conn.execute(sql, params).fetchall()
        conn.commit()
    return found


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(apply_notary, "check", lambda _pid: (True, "", {"destination": "portal:ashby"}))
    home = _home(tmp_path, monkeypatch, max_per_day=10)
    # The address of the fixture changes, which takes the yes back: give it again for the new one.
    rows(home, "UPDATE positions SET url = ? WHERE id = 41", URL)
    rows(home, "UPDATE positions SET apply_requested = 1, apply_requested_at = '2026-09-14T08:00:00.000Z', apply_requested_by = 'user_web'")
    rows(home, "DELETE FROM apply_yes_withdrawn")
    return home


# ── 1. the mark of a click outlives everything ───────────────────────────────


@pytest.mark.parametrize("damage", ["url", "truncated", "deleted"])
def test_no_second_click_after_an_unknown_outcome(page, home, cv_path, damage):  # noqa: F811
    result, clicks = run(page, home, cv_path)
    assert (result.reason, clicks, saved()["submit_started"]) == ("receipt_missing", 1, True)
    path, url = apply_gate.checkpoint_path(41), URL
    if damage == "url":
        url = URL + "?src=rescan"
    elif damage == "truncated":
        path.write_text(path.read_text()[:80])
    else:
        path.unlink()
    assert [run(page, home, cv_path, url=url)[1] for _ in range(3)] == [0, 0, 0]
    assert _reservations(home) == [(41, "browser", "reserved")]


def test_the_losing_run_keeps_the_mark_of_the_winner(page, home, cv_path):  # noqa: F811
    other = page.context.browser.new_page()

    def winner_first(**kwargs):
        assert run(other, home, cv_path)[1] == 1
        return apply_gate.reserve_daily_slot(kwargs["position_id"], "browser", db_path=str(kwargs["db_path"]))

    result, clicks = run(page, home, cv_path, cap_reserver=winner_first)
    assert (result.status, result.reason, clicks) == ("denied", "earlier_send_unknown", 0)
    assert saved()["submit_started"] is True


def test_two_reservations_of_one_position_give_one_send_whatever_the_channel(home):
    db = str(home / "jobs.db")
    assert apply_gate.reserve_daily_slot(41, "browser", db_path=db).allowed
    for channel in ("browser", "email"):
        assert apply_gate.reserve_daily_slot(41, channel, db_path=db).reason == "earlier_send_unknown"
    assert apply_gate.reserve_daily_slot(42, "browser", db_path=db).allowed


def test_a_send_that_certainly_did_not_start_can_be_tried_again(page, home, cv_path):  # noqa: F811
    result, clicks = run(page, home, cv_path, authorisation_claimer=lambda **_k: GateVerdict(False, "authorisation_unproven"))
    assert (result.status, clicks) == ("denied", 0)
    assert run(page, home, cv_path, html=ashby_form())[0].status == "applied"


def test_the_two_known_outcomes_are_not_unknown(home):
    checkpoint = FlowCheckpoint.new(41, URL)
    checkpoint.submit_started, checkpoint.submit_started_at = True, later(-60)
    path = apply_gate.checkpoint_path(41)
    with contextlib.closing(sqlite3.connect(home / "jobs.db")) as conn:
        checkpoint.save(path)
        assert apply_gate.earlier_send(conn, 41)
        checkpoint.verification, checkpoint.verification_seen_at = "code_required", later(-59)
        checkpoint.save(path)
        assert apply_gate.earlier_send(conn, 41) == ""
        checkpoint.verification = "code_entered"
        checkpoint.save(path)
        assert apply_gate.earlier_send(conn, 41)
        checkpoint.receipt = {"confirmation_text": "ok"}
        checkpoint.save(path)
        assert apply_gate.earlier_send(conn, 41) == ""


# ── 2. what the person reads ─────────────────────────────────────────────────


def clicked(home):
    assert apply_gate.reserve_daily_slot(41, "browser", db_path=str(home / "jobs.db")).allowed


def test_after_a_click_the_queue_never_says_unproven(home, monkeypatch):
    monkeypatch.setattr(apply_notary, "check", lambda _pid: (False, "not_authorised", {}))
    clicked(home)
    rows(home, "UPDATE positions SET apply_requested_by = 'user_local'")
    queue = apply_gate.application_queue(db_path=str(home / "jobs.db"))
    held = {item["position_id"]: item["reason"] for item in queue["held"]}
    assert held[41] == "earlier_send_unknown" and held[42] == "authorisation_unproven"
    assert 41 not in {item["position_id"] for item in apply_gate.authorisation_unproven_notices(queue, home, str(home / "jobs.db"))}


def test_a_new_yes_is_refused_by_the_channels_of_this_computer(home):
    import apply_request

    confirm = apply_request.show(41)[0]["confirm"]
    clicked(home)
    shown, _ = apply_request.show(41)
    assert (shown["ok"], shown["reason"]) == (False, "earlier_send_unknown")
    written, code = apply_request.toggle(41, True, confirm)
    assert (written["ok"], written["reason"], code) == (False, "earlier_send_unknown", 1)
    assert apply_request.toggle(41, False)[0]["ok"], "taking a yes back is always possible"


@pytest.mark.parametrize("lang", ("en", "it", "es", "fr", "de", "pt", "hu"))
def test_a_new_yes_from_elsewhere_is_told_once_that_it_may_have_gone_out(home, monkeypatch, lang):
    monkeypatch.setenv("JHT_LANG", lang)
    clicked(home)
    closer_notices.defer(41, "receipt_missing", URL)
    sent = []
    tell = lambda **kwargs: sent.append(kwargs["message"])  # noqa: E731
    queue = lambda: apply_gate.application_queue(db_path=str(home / "jobs.db"))  # noqa: E731
    assert closer_notices.notify_earlier_sends(tell, queue=queue()) == 0, "the step told the yes of the click by itself"
    rows(home, "UPDATE positions SET apply_requested_at = ? WHERE id = 41", later())
    assert [closer_notices.notify_earlier_sends(tell, queue=queue()) for _ in range(2)] == [1, 0]
    assert "#41" in sent[0] and "{" not in sent[0]


@pytest.fixture
def killed(home, monkeypatch):
    """A send whose step was killed after the click. `tell()` is one look at the queue: how many messages left."""
    rows(home, "UPDATE positions SET apply_requested_at = ?", later(-10))
    sent = []

    def tell(alive=False, notifier=lambda **kwargs: sent.append(kwargs["message"])):
        monkeypatch.setattr(closer_notices, "_step_alive", lambda: alive)
        return closer_notices.notify_earlier_sends(notifier, queue=apply_gate.application_queue(db_path=str(home / "jobs.db")))

    tell.sent = sent
    return tell


def ago(home, minutes):
    rows(home, "UPDATE apply_cap_reservations SET reserved_at = ?", later(-minutes))


def test_a_step_killed_after_the_click_is_told_once_without_a_new_yes(home, killed):
    assert killed() == 0, "nothing was started"
    clicked(home)
    assert [killed(), killed(), killed()] == [1, 0, 0]
    assert "#41" in killed.sent[0] and "may already have gone out" in killed.sent[0]


@pytest.mark.parametrize("alive", (True, None))  # running, or a computer where nobody can tell
def test_a_send_still_going_is_not_told(home, killed, alive):
    rows(home, "UPDATE positions SET apply_requested_at = ?", later(-120))
    clicked(home)
    assert killed(alive) == 0
    ago(home, 61)
    assert [killed(alive), killed(alive)] == [1, 0], "longer than any step lives"


def test_a_message_that_did_not_leave_is_tried_again(home, killed):
    clicked(home)

    def broken(**_kwargs):
        raise RuntimeError("no database")

    with pytest.raises(RuntimeError):
        killed(notifier=broken)
    assert [killed(), killed()] == [1, 0]


def test_what_the_step_said_by_itself_is_not_said_again(home, killed):
    clicked(home)
    closer_notices.defer(41, "browser_uncertainty", URL)
    assert killed() == 0, "the summary of the round is still to leave"
    assert closer_notices.flush(lambda **_k: None)["status"] == "sent"
    assert killed() == 0


def test_a_summary_that_never_left_does_not_hide_the_send(home, killed, monkeypatch):
    clicked(home)
    closer_notices.defer(41, "receipt_missing", URL)
    closer_notices.defer(42, "captcha", URL)
    now = closer_notices._now()
    monkeypatch.setattr(closer_notices, "_now", lambda: now + timedelta(minutes=61))
    assert [killed(), killed()] == [1, 0]
    pending = closer_notices._read_state(closer_notices._state_path())["pending"]
    assert [entry["position_id"] for entry in pending] == [42], "and the summary does not say it a second time"


def test_a_stop_for_the_cv_before_the_click_does_not_hide_it(home, killed):
    closer_notices.defer(41, "cv_pdf_layout_bad", URL)
    clicked(home)
    assert killed() == 1


@pytest.mark.parametrize("state", apply_gate.EMAIL_UNRESOLVED_STATES)
def test_an_email_interrupted_in_the_send_is_told_too(home, killed, monkeypatch, state):
    held = {"held": [{"position_id": 41, "reason": f"email_{state}"}]}
    monkeypatch.setattr(apply_gate, "_earlier_email", lambda _conn, _pid: later(-5))
    monkeypatch.setattr(apply_gate, "application_queue", lambda **_k: held)
    assert [killed(), killed()] == [1, 0]


def test_a_step_is_seen_by_its_command(tmp_path):
    import subprocess

    script = tmp_path / "apply_flow.py"
    script.write_text("import time\nprint('up', flush=True)\ntime.sleep(60)\n")
    if not Path("/proc/self/cmdline").exists():
        assert closer_notices._step_alive() is None
        return
    with subprocess.Popen([sys.executable, str(script)], stdout=subprocess.PIPE) as step:
        step.stdout.readline()
        assert closer_notices._step_alive() is True
        step.kill()


def test_no_text_about_an_unknown_outcome_says_that_it_was_or_was_not_sent():
    catalog = json.loads((_db_root() / "shared" / "locales" / "en.json").read_text(encoding="utf-8"))
    for reason in ("submit_outcome_unknown", "receipt_missing"):
        assert "may already have gone out" in catalog[f"closer.reason.{reason}.why"]
    for key in ("closer.earlier_send.message", "wrapper.line.apply.earlier_send"):
        assert "may already have gone out" in catalog[key] and "nothing was sent" not in catalog[key].lower()


def _db_root():
    from pathlib import Path

    return Path(__file__).resolve().parents[1]


# ── 3. no submit before the last check ───────────────────────────────────────


def test_icims_never_sends_the_application_before_the_cap(chromium, tmp_path, monkeypatch, cv_path):  # noqa: F811
    monkeypatch.setenv("JHT_HOME", str(tmp_path))
    form = icims.APPLICATION.replace(" required", "").replace(
        '<button id="send"', '<label for="privacy_ok">Privacy notice</label><input type="checkbox" id="privacy_ok"><button id="send"')
    target = icims.site(chromium, first=form)
    application = icims.build_flow(tmp_path, cv_path)
    application.cap_reserver = lambda **_k: GateVerdict(False, "daily_cap_reached")
    application.run(page=target, navigate=False)
    assert target.evaluate("window.submitCount") == 0


OUTSIDE = """<html><body><h1>Software Engineer</h1><form id="f">
  <label for="n">Full name</label><input id="n"><label for="e">Email</label><input id="e" type="email">
  <label for="c">Resume</label><input id="c" type="file"></form>
  <button type="submit" form="f">Submit application</button>
  <script>window.submitCount=0;document.getElementById('f').addEventListener('submit',e=>{e.preventDefault();window.submitCount+=1})</script>
  </body></html>"""
NO_FORM = """<html><body><h1>Software Engineer</h1>
  <label for="n">Full name</label><input id="n" type="text"><label for="e">Email</label><input id="e" type="email">
  <button type="button" onclick="window.submitCount+=1">Submit application</button>
  <script>window.submitCount=0</script></body></html>"""


@pytest.mark.parametrize("mode", ["dry_run", "authorised"])
@pytest.mark.parametrize("html", [OUTSIDE, NO_FORM], ids=["button_outside_its_form", "no_form_at_all"])
def test_a_company_page_is_never_sent_before_the_cap(page, home, cv_path, mode, html):  # noqa: F811
    url = "https://careers.example.com/jobs/1234"
    page.route("**/*", lambda route: route.fulfill(status=200, content_type="text/html", body=html))
    page.goto(url)
    flow(home, cv_path, url, mode=mode, cap_reserver=lambda **_k: GateVerdict(False, "daily_cap_reached")).run(page=page, navigate=False)
    assert page.evaluate("window.submitCount") == 0


# ── 4. the yes is for the vacancy that was seen ──────────────────────────────


@pytest.mark.parametrize("change, withdrawn", [
    ("url = 'https://jobs.ashbyhq.com/another-company/1'", "changed"), ("company = 'Another company'", "changed"),
    ("status = 'excluded'", "excluded"), ("company = ' fixture co '", None), ("url = url || ' '", None),
    ("title = 'A tidier title'", None), ("status = 'applied'", None),
])
def test_another_vacancy_or_an_exclusion_takes_the_yes_back(home, change, withdrawn):
    before = rows(home, "SELECT apply_requested_at FROM positions WHERE id = 41")[0][0]
    rows(home, f"UPDATE positions SET {change} WHERE id = 41")
    flag, at, by = rows(home, "SELECT apply_requested, apply_requested_at, apply_requested_by FROM positions WHERE id = 41")[0]
    if withdrawn is None:
        assert (flag, at) == (1, before)
        assert rows(home, "SELECT * FROM apply_yes_withdrawn") == []
        return
    assert (flag, by) == (0, None) and at > before
    assert rows(home, "SELECT position_id, reason, at FROM apply_yes_withdrawn") == [(41, withdrawn, at)]
    rows(home, "UPDATE positions SET status = 'ready' WHERE id = 41")  # restored: still no yes
    assert apply_gate.position_verdict(41, db_path=str(home / "jobs.db")).reason == "position_not_authorised"


def test_the_withdrawal_reaches_the_broker_and_a_change_is_told_once(home, monkeypatch):
    revoked, sent, reachable = [], [], [False]
    monkeypatch.setattr(apply_notary, "revoke", lambda pid, at: (revoked.append(pid) or reachable[0], "x"))
    rows(home, "UPDATE positions SET company = 'Another company' WHERE id = 41")
    rows(home, "UPDATE positions SET status = 'excluded' WHERE id = 42")
    tell = lambda **kwargs: sent.append(kwargs["message"])  # noqa: E731
    closer_notices.notify_withdrawn_yeses(tell)
    assert len(rows(home, "SELECT * FROM apply_yes_withdrawn")) == 2, "kept until the broker has it"
    reachable[0] = True
    closer_notices.notify_withdrawn_yeses(tell)
    assert rows(home, "SELECT * FROM apply_yes_withdrawn") == [] and set(revoked) == {41, 42}
    assert len(sent) == 1 and "#41" in sent[0] and "nothing was sent" in sent[0]


def test_a_change_after_a_click_never_says_that_nothing_was_sent(home, monkeypatch):
    monkeypatch.setattr(apply_notary, "revoke", lambda pid, at: (True, "revoked"))
    clicked(home)
    rows(home, "UPDATE positions SET url = 'https://jobs.ashbyhq.com/example/2' WHERE id = 41")
    sent = []
    closer_notices.notify_withdrawn_yeses(lambda **kwargs: sent.append(kwargs["message"]))
    assert "may already have gone out" in sent[0] and "nothing was sent" not in sent[0]


def test_a_position_that_is_not_ready_sends_nothing(home):
    rows(home, "UPDATE positions SET status = 'review' WHERE id = 41")
    assert apply_gate.position_verdict(41, db_path=str(home / "jobs.db")).reason == "position_not_ready"


def test_the_command_refuses_an_address_that_is_not_the_one_of_the_position(home, cv_path, tmp_path, capsys):  # noqa: F811
    profile = tmp_path / "profile.yml"
    profile.write_text("name: Test Candidate\n", encoding="utf-8")
    code = apply_flow.main(["--position-id", "41", "--url", URL.replace("/example/", "/another/"), "--profile", str(profile),
                            "--cv", str(cv_path), "--db", str(home / "jobs.db")])
    assert (code, json.loads(capsys.readouterr().out)["reason"]) == (1, "position_changed")


# ── 5. a yes of the website, which sends nothing in this version ─────────────


@pytest.mark.parametrize("why", ("not_authorised", "web_yes_closed"))  # never recorded, or recorded by an earlier version
@pytest.mark.parametrize("lang", ("en", "it", "es", "fr", "de", "pt", "hu"))
def test_a_yes_of_the_website_is_held_and_where_to_give_it_is_told_once(home, monkeypatch, lang, why):
    monkeypatch.setenv("JHT_LANG", lang)
    monkeypatch.setattr(apply_notary, "check", lambda _pid: (False, why, {}))
    rows(home, "UPDATE positions SET apply_requested_by = 'user_web'")
    sent = []
    tell = lambda **kwargs: sent.append(kwargs["message"])  # noqa: E731
    queue = lambda: apply_gate.application_queue(db_path=str(home / "jobs.db"))  # noqa: E731
    assert {item["reason"] for item in queue()["held"]} == {"web_yes_closed"}
    assert [closer_notices.notify_website_yes(tell, queue=queue()) for _ in range(2)] == [1, 0]
    assert all(part in sent[0] for part in ("#41", "#42", "#43", "Telegram", "jht apply request")) and "jht cloud" not in sent[0]
    assert apply_gate.authorisation_unproven_notices(queue(), home, str(home / "jobs.db")) == []
    at = later()
    rows(home, "UPDATE positions SET apply_requested_at = ? WHERE id = 41", at)
    assert closer_notices.notify_website_yes(tell, queue=queue()) == 1, "a new yes there is told again"


def test_a_yes_the_person_heard_of_when_it_arrived_is_not_told_twice(home, monkeypatch):
    monkeypatch.setattr(apply_notary, "check", lambda _pid: (False, "not_authorised", {}))
    rows(home, "UPDATE positions SET apply_requested_by = 'user_web', apply_requested_at = '2026-12-13T10:00:00.123Z' WHERE id = 41")
    rows(home, "UPDATE positions SET apply_requested = 0 WHERE id <> 41")
    rows(home, "INSERT INTO pending_user_messages (agent, body, kind, source_id) VALUES "
               "('assistente', 'x', 'alert', 'web-action:apply_authorized_from_web:apply:41:1797156000123')")
    queue = apply_gate.application_queue(db_path=str(home / "jobs.db"))
    assert [item["reason"] for item in queue["held"]] == ["web_yes_closed"]
    assert closer_notices.notify_website_yes(lambda **_: pytest.fail("told twice"), queue=queue) == 0


def test_the_yes_of_the_website_refused_at_the_last_step_says_why(monkeypatch):
    monkeypatch.setattr(apply_notary, "claim", lambda _pid, _to: (False, "web_yes_closed", {}))
    verdict = apply_gate.claim_verdict(41, url="https://example.com/jobs/1")
    assert (verdict.allowed, verdict.reason) == (False, "web_yes_closed")


def test_a_broker_of_the_version_before_cannot_give_a_yes_of_the_website(home, monkeypatch):
    held = {"origin": "user_web", "instant": later(), "destination": "web:example.com"}
    monkeypatch.setattr(apply_notary, "check", lambda _pid: (True, "proven", held))
    monkeypatch.setattr(apply_notary, "claim", lambda _pid, _to: (True, "claimed", held))
    assert {item["reason"] for item in apply_gate.application_queue(db_path=str(home / "jobs.db"))["held"]} == {"web_yes_closed"}
    assert apply_gate.claim_verdict(41, url="https://example.com/jobs/1").reason == "web_yes_closed"
