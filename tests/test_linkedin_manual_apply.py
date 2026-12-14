"""JHT never applies on LinkedIn: zero clicks and no browser, whatever was authorised; the other platforms send only after the yes.

Synthetic only: pages answered by a Playwright route, invented person and company, a temporary jobs.db. Nothing reaches the network.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "shared" / "skills"
sys.path.insert(0, str(SKILLS))
sys.path.insert(0, str(ROOT / "tests"))

import _db  # noqa: E402
import apply_flow  # noqa: E402
import apply_flow_recipes  # noqa: E402
import closer_notices  # noqa: E402
import linkedin_manual  # noqa: E402
from apply_flow import ApplicationFlow, BlockedHuman, FlowCheckpoint, PlatformHandoff, is_linkedin_address  # noqa: E402
from test_lever_apply_flow import APPLY as LEVER_APPLY, GateVerdict, lever_form, serve  # noqa: E402

JOB = "https://www.linkedin.com/jobs/view/4000000001/"
LANGS = ("en", "it", "es", "fr", "de", "pt", "hu")
PERSON = {"name": "Test Candidate", "contacts": {"email": "candidate@example.invalid", "phone": "+10000000000"},
          "notice_period": "30 days", "salary_expectations": "40000 EUR", "relocation": False}


@pytest.fixture
def page(chromium):
    return chromium.new_page()


@pytest.fixture
def home(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.setenv("JHT_HOME", str(tmp_path))
    monkeypatch.setenv("JHT_LANG", "en")
    monkeypatch.delenv("JHT_DB", raising=False)
    with sqlite3.connect(tmp_path / "jobs.db") as conn:
        conn.row_factory = sqlite3.Row
        _db.ensure_schema(conn)
        conn.execute("INSERT INTO positions (id, title, company, url, status) "
                     "VALUES (71, 'Synthetic role', 'Synthetic company', ?, 'ready')", (JOB,))
        conn.execute("INSERT INTO applications (position_id, cl_pdf_path) VALUES (71, '/somewhere/letter.pdf')")
    (tmp_path / "cv").mkdir()
    (tmp_path / "cv" / "cv.pdf").write_bytes(b"%PDF-1.4\n% test fixture only\n")
    return tmp_path


def build(home: Path, url: str = JOB, **overrides) -> ApplicationFlow:
    def never(**_kwargs):
        raise AssertionError("a send was prepared")

    options = dict(
        essentials_checker=lambda **_kwargs: [], cv_checker=lambda _path: {"ok": True, "reasons": []},
        cap_reserver=never, authorisation_claimer=never, applied_recorder=never,
        gate_checker=lambda **_kwargs: GateVerdict(), notifier=lambda **_kwargs: "1",
    )
    options.update(overrides)
    return ApplicationFlow(
        position_id=71, url=url, profile=PERSON, cv_path=home / "cv" / "cv.pdf", db_path=home / "jobs.db",
        checkpoint_path=home / ".cache" / "apply-flow" / "71.json", receipt_dir=home / "receipts",
        confirmation_timeout_ms=1500, **options,
    )


def no_browser(monkeypatch) -> None:
    def opened(self):
        raise AssertionError("a browser was opened for LinkedIn")

    monkeypatch.setattr(ApplicationFlow, "_managed_page", opened)


def save(home: Path, **fields) -> FlowCheckpoint:
    saved = FlowCheckpoint.new(71, JOB)
    for name, value in fields.items():
        setattr(saved, name, value)
    saved.save(home / ".cache" / "apply-flow" / "71.json")
    return saved


# ── LinkedIn: zero sends ─────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("url, expected", [
    (JOB, True), ("http://es.linkedin.com/jobs/view/1", True), ("www.linkedin.com/jobs/view/1", True),
    ("https://LinkedIn.com./jobs/view/1", True), ("https://user@www.linkedin.com:443/company/x", True),
    ("https://lnkd.in/abc", True), ("https://notlinkedin.com/jobs/1", False), ("https://linkedin.com.example.invalid/", False),
    ("https://jobs.lever.co/x/1?source=linkedin.com", False), ("", False), (None, False), ("https://[broken", False),
])
def test_what_counts_as_linkedin(url, expected):
    assert is_linkedin_address(url) is expected


@pytest.mark.parametrize("mode", ("authorised", "dry_run"))
@pytest.mark.parametrize("url", (JOB, "https://es.linkedin.com/jobs/view/a-role-4000000001", "https://lnkd.in/abc"))
def test_an_authorised_linkedin_position_opens_no_browser_and_sends_nothing(home, monkeypatch, url, mode):
    no_browser(monkeypatch)
    flow = build(home, url, gate_checker=lambda **_kwargs: GateVerdict(context={"mode": mode}))
    result = flow.run()
    assert (result.status, result.reason) == ("blocked_human", "linkedin_manual_apply")
    assert not flow.checkpoint_path.read_text().count('"submit_started": true')
    with sqlite3.connect(home / "jobs.db") as conn:
        assert conn.execute("SELECT status FROM positions").fetchone() == ("ready",)
        assert conn.execute("SELECT applied_at, applied_via FROM applications").fetchone() == (None, None)


def test_a_page_already_open_on_linkedin_is_never_touched(page, home):
    serve(page, {JOB: lever_form()})
    page.goto(JOB)
    result = build(home).run(page=page, navigate=False)
    assert result.reason == "linkedin_manual_apply"
    assert page.evaluate("window.submitCount") == 0


def test_a_company_address_that_lands_on_linkedin_is_never_filled(page, home):
    serve(page, {JOB: lever_form()})
    page.goto(JOB)
    result = build(home, LEVER_APPLY).run(page=page, navigate=False)
    assert result.reason == "linkedin_manual_apply"
    assert page.evaluate("window.submitCount") == 0


@pytest.mark.parametrize("queue, current, shown", [(JOB, LEVER_APPLY, LEVER_APPLY), (LEVER_APPLY, JOB, LEVER_APPLY),
                                                  (LEVER_APPLY, LEVER_APPLY, JOB)])
def test_the_last_wall_before_the_click_stands_on_its_own(home, queue, current, shown):
    class Page:
        url = shown

    class Recipe:
        def submit(self, _page):
            raise AssertionError("clicked")

    flow = build(home, current)
    flow._queue_url = queue
    with pytest.raises(BlockedHuman) as stop:
        flow._run_submit(FlowCheckpoint.new(71, queue), Page(), Recipe())
    assert stop.value.reason == "linkedin_manual_apply"


def test_there_is_no_linkedin_recipe_and_no_handoff_or_navigation_to_it(home):
    assert "linkedin" not in apply_flow.SUPPORTED_PLATFORMS
    assert apply_flow_recipes._recipe_class("linkedin") is None
    assert not (SKILLS / "linkedin_apply.py").exists()
    flow = build(home, LEVER_APPLY)
    saved = FlowCheckpoint.new(71, LEVER_APPLY)
    saved.platform = "generic"
    with pytest.raises(BlockedHuman) as stop:
        flow._follow_handoff(saved, None, PlatformHandoff(JOB), 1)
    assert stop.value.reason == "application_redirect_untrusted"
    flow.url = JOB
    with pytest.raises(BlockedHuman) as stop:
        flow._navigate(None)
    assert stop.value.reason == "linkedin_manual_apply"


def test_an_old_submit_on_linkedin_keeps_its_unknown_outcome_without_a_browser(home, monkeypatch):
    no_browser(monkeypatch)
    save(home, platform="linkedin", state="submit", submit_started=True)
    assert build(home).run().reason == "submit_outcome_unknown"


def test_an_old_question_of_the_linkedin_form_does_not_keep_the_position_in_the_queue(home, monkeypatch):
    import apply_gate

    no_browser(monkeypatch)
    request = {"source_id": "s", "asked": False, "message_id": "",
               "payload": {"key": "commute", "field_type": "text", "options": [], "label": "Commute?"}}
    save(home, platform="linkedin", state="blocked_human", blocked_reason="required_answer_missing", answer_request=request)
    assert build(home).run().reason == "linkedin_manual_apply"
    assert apply_gate._checkpoint_hold(71, None, home) == "checkpoint_blocked_human"


# ── what the person gets ─────────────────────────────────────────────────────────────────────────────────────────────


def test_the_answers_are_worked_out_before_the_material_is_called_ready(home, monkeypatch):
    no_browser(monkeypatch)
    result = build(home, essentials_checker=lambda **_kwargs: ["availability"]).run()
    assert (result.reason, result.missing) == ("essential_facts_missing", ("availability",))
    assert not (home / "cv" / "linkedin-71.txt").exists()


def test_a_cv_that_fails_its_check_is_not_handed_over(home, monkeypatch):
    no_browser(monkeypatch)
    result = build(home, cv_checker=lambda _path: {"ok": False, "reasons": ["narrow_column"]}).run()
    assert result.reason == "cv_pdf_layout_bad"
    assert not (home / "cv" / "linkedin-71.txt").exists()


@pytest.mark.parametrize("lang", LANGS)
def test_the_person_gets_link_files_answers_and_steps_in_their_language(home, monkeypatch, lang):
    monkeypatch.setenv("JHT_LANG", lang)
    no_browser(monkeypatch)
    assert build(home).run().reason == "linkedin_manual_apply"
    sheet = home / "cv" / "linkedin-71.txt"
    body = sheet.read_text(encoding="utf-8")
    catalog = json.loads((ROOT / "shared" / "locales" / f"{lang}.json").read_text(encoding="utf-8"))
    for expected in (JOB, "cv.pdf", "letter.pdf", "30 days", "40000 EUR", "+10000000000",
                     catalog["closer.by_hand.sheet.steps"], catalog["closer.by_hand.fact.notice_period"]):
        assert expected in body
    assert "{" not in body
    assert sheet.stat().st_mode & 0o077 == 0 or sys.platform == "win32"

    sent: list[str] = []
    closer_notices.flush(lambda **kwargs: sent.append(kwargs["message"]))
    assert len(sent) == 1
    for expected in (JOB, "linkedin-71.txt", catalog["closer.reason.linkedin_manual_apply.why"],
                     catalog["closer.reason.linkedin_manual_apply.action"]):
        assert expected in sent[0]


def test_without_the_file_the_position_still_stops_and_the_notice_names_no_file(home, monkeypatch):
    no_browser(monkeypatch)

    def broken(**_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(linkedin_manual, "write_sheet", broken)
    assert build(home).run().reason == "linkedin_manual_apply"
    sent: list[str] = []
    closer_notices.flush(lambda **kwargs: sent.append(kwargs["message"]))
    assert "linkedin-71.txt" not in sent[0] and "LinkedIn" in sent[0]


# ── another platform: only after the yes ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("authorised", (False, True))
def test_another_platform_sends_once_and_only_after_the_yes(page, home, authorised):
    serve(page, {LEVER_APPLY: lever_form(confirmation="none")})
    page.goto(LEVER_APPLY)
    gate = GateVerdict() if authorised else GateVerdict(False, "position_not_authorised")
    allowed = dict(cap_reserver=lambda **_kwargs: GateVerdict(True, "cap_reserved"),
                   authorisation_claimer=lambda **_kwargs: GateVerdict(True, "claimed"))
    result = build(home, LEVER_APPLY, gate_checker=lambda **_kwargs: gate, **(allowed if authorised else {})).run(
        page=page, navigate=False)
    assert page.evaluate("window.submitCount") == (1 if authorised else 0)
    assert result.reason == ("receipt_missing" if authorised else "position_not_authorised")


def test_the_yes_taken_back_before_the_click_sends_nothing(page, home):
    serve(page, {LEVER_APPLY: lever_form()})
    page.goto(LEVER_APPLY)
    answers = iter([GateVerdict(), GateVerdict(False, "position_not_authorised")])
    result = build(home, LEVER_APPLY, gate_checker=lambda **_kwargs: next(answers)).run(page=page, navigate=False)
    assert (result.status, result.reason) == ("denied", "position_not_authorised")
    assert page.evaluate("window.submitCount") == 0


# ── the handoff between company sites stays as it was ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("platform, target, count, said", [
    ("generic", "http://jobs.lever.co/example/0000-test-posting/apply", 1, "HTTPS"),
    ("generic", "https://other.example.invalid/form", 1, "known application platform"),
    ("lever", LEVER_APPLY, 2, "handoff_loop"),
])
def test_a_handoff_that_is_not_to_a_known_platform_over_https_is_refused(home, platform, target, count, said):
    saved = FlowCheckpoint.new(71, "https://careers.example.invalid/job")
    saved.platform = platform
    with pytest.raises(BlockedHuman) as stop:
        build(home, "https://careers.example.invalid/job")._follow_handoff(saved, None, PlatformHandoff(target), count)
    assert stop.value.reason == "application_redirect_untrusted" and said in stop.value.detail


def test_a_submit_of_before_on_the_company_site_is_still_read_there(page, home, monkeypatch):
    save(home, platform="lever", handoff_url=LEVER_APPLY, state="submit", submit_started=True)
    done = '<html><body><div class="application-confirmation"><h3>Application submitted!</h3></div></body></html>'
    serve(page, {LEVER_APPLY: done})
    monkeypatch.setattr(ApplicationFlow, "_navigate", lambda self, active: active.goto(self.url))
    recorded: list = []
    result = build(home, applied_recorder=lambda **kwargs: recorded.append(kwargs)).run(page=page, navigate=True)
    assert (result.status, len(recorded)) == ("applied", 1)


def test_an_old_email_stop_on_linkedin_gets_the_material_too(home, monkeypatch):
    no_browser(monkeypatch)
    save(home, state="email_channel", channel="email", mailto_href="mailto:jobs@example.invalid")
    assert build(home).run().reason == "linkedin_manual_apply"
    assert (home / "cv" / "linkedin-71.txt").is_file()
