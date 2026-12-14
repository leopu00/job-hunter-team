"""The portal-secrets broker, phase 1a: store, protocol, mailbox, admin.

Canaries stand in for every password; the IMAP and SMTP servers are fakes.
The socket's SO_PEERCRED check needs Linux and runs in the live test
(`test_broker_socket_live`); here the request path is exercised through
`server.handle`, which is what the socket calls.

Run with: pytest tests/test_broker_core.py -v
"""

import email.message
import io
import json
import os
import smtplib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared"))
sys.path.insert(0, str(ROOT / "shared" / "skills"))

CANARY = "CANARY-broker-mailbox-7d21"
# The rotated app password of the fixtures: a canary like the one above.
ROTATED = "CANARY-rotated-0b9e"


@pytest.fixture
def broker(tmp_path, monkeypatch):
    secrets_dir = tmp_path / "secrets"
    state_dir = tmp_path / "state"
    for d in (secrets_dir, state_dir):
        d.mkdir(mode=0o700)
    monkeypatch.setenv("JHT_BROKER_SECRETS", str(secrets_dir))
    monkeypatch.setenv("JHT_BROKER_STATE", str(state_dir))
    from broker import admin, mailops, server, store

    return type("B", (), {"admin": admin, "mailops": mailops, "server": server, "store": store,
                          "secrets": secrets_dir, "state": state_dir})


def admin_run(broker, argv, stdin=b"", monkeypatch=None):
    out = io.StringIO()
    real_stdout, real_stdin = sys.stdout, sys.stdin
    sys.stdout = out
    sys.stdin = io.TextIOWrapper(io.BytesIO(stdin))
    try:
        code = broker.admin.main(argv)
    finally:
        sys.stdout, sys.stdin = real_stdout, real_stdin
    return code, json.loads(out.getvalue())


def request(broker, op, args=None, role="scout"):
    raw = json.dumps({"op": op, "args": args or {}, "role": role}).encode()
    return broker.server.handle(raw)


def mailbox_json(password=CANARY, **extra):
    return json.dumps({"imap_host": "imap.example.test", "imap_port": 993, "user": "me@example.com",
                       "password": password, "folder": "INBOX", **extra}).encode()


class FakeImap:
    messages: list[bytes] = []

    def select(self, folder, readonly=True):
        return "OK", [b""]

    def search(self, *args):
        return "OK", [b" ".join(str(i + 1).encode() for i in range(len(self.messages)))]

    def fetch(self, uid, what):
        raw = self.messages[int(uid) - 1]
        if "HEADER" in what:
            msg = email.message_from_bytes(raw)
            fields = [f for f in ("From", "Message-ID", "In-Reply-To", "References") if msg[f] and f.upper() in what]
            raw = ("".join(f"{f}: {msg[f]}\r\n" for f in fields) + "\r\n").encode()
        return "OK", [(b"1", raw)]

    def logout(self):
        pass


def make_mail(mid, sender, subject, body, **headers):
    msg = email.message.EmailMessage()
    msg["From"], msg["Subject"], msg["Message-ID"] = sender, subject, mid
    msg["Date"] = "Wed, 08 Oct 2026 10:00:00 +0000"
    for k, v in headers.items():
        msg[k.replace("_", "-")] = v
    msg.set_content(body)
    return msg.as_bytes()


def _core_module():
    """The email_monitor the broker calls: another test file may drop the
    module from sys.modules, and a fresh import would be a different object
    from the one `broker.mailops` already holds."""
    from broker import mailops

    return mailops.email_monitor


@pytest.fixture
def imap(monkeypatch):
    email_monitor = _core_module()

    FakeImap.messages = []
    logins = []

    def connect(creds):
        logins.append(creds["password"])
        return FakeImap()

    monkeypatch.setattr(email_monitor, "_imap_connect", connect)
    return FakeImap, logins


class FakeSmtp:
    sent: list = []

    def __init__(self, host, port, context=None, timeout=None):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, user, password):
        self.password = password

    def send_message(self, msg):
        FakeSmtp.sent.append(msg)


@pytest.fixture
def smtp(monkeypatch):
    email_monitor = _core_module()

    FakeSmtp.sent = []
    monkeypatch.setattr(email_monitor.smtplib, "SMTP_SSL", FakeSmtp)
    return FakeSmtp


# ── store ────────────────────────────────────────────────────────────────


def test_secrets_are_written_0600_and_never_echoed(broker):
    code, out = admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    assert code == 0 and out == {"ok": True, "secret": "email_monitor", "state": "present"}
    path = broker.secrets / "email_monitor.json"
    assert oct(path.stat().st_mode & 0o777) == "0o600"
    code, out = admin_run(broker, ["secrets", "status"])
    assert out == {"ok": True, "secrets": {"email_monitor": "present", "email_transport": "absent"}}
    assert CANARY not in json.dumps(out)


def test_the_store_refuses_a_symlink(broker, tmp_path):
    target = tmp_path / "elsewhere.json"
    target.write_text("{}")
    (broker.secrets / "email_monitor.json").symlink_to(target)
    with pytest.raises(broker.store.StoreError) as err:
        broker.store.read_secret("email_monitor")
    assert err.value.code == "store_symlink"


def test_unknown_secret_names_and_fields_are_refused(broker):
    code, out = admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json(token="x"))
    assert out["reason"] == "secret_unexpected_field"
    assert not (broker.secrets / "email_monitor.json").exists()


# ── protocol ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "req,reason",
    [
        ({"op": "secrets.status"}, "unknown_operation"),
        ({"op": "mail.code"}, "unknown_operation"),
        ({"op": "mail.approve", "args": {"draft_id": "x"}}, "unknown_operation"),
        ({"op": "mailbox.allow", "args": {"entry": "@evil.example"}}, "unknown_operation"),
        ({"op": "mail.poll", "args": {"script": "x"}, "role": "scout"}, "unexpected_field"),
        ({"op": "mail.poll", "args": {}, "role": "scout", "url": "https://x"}, "unexpected_field"),
        ({"op": "mail.poll", "args": {"since_days": 99}, "role": "scout"}, "since_days_out_of_range"),
        ({"op": "mail.poll", "args": {}, "role": "scrittore"}, "role_not_allowed"),
        ({"op": "mail.send", "args": {"kind": "application", "subject": "s", "body": "b", "position_id": 1,
                                       "to": ["a@example.com"], "url": "https://x"}, "role": "closer"}, "unexpected_field"),
        ({"op": "mail.send", "args": {"kind": "application", "subject": "s", "body": "b", "position_id": 1,
                                       "to": ["a@example.com", "c@example.org"]}, "role": "closer"},
         "one_recipient_per_application"),
        ({"op": "mail.send", "args": {"kind": "chat", "subject": "s", "body": "b", "to": ["a@example.com"]},
          "role": "closer"}, "role_not_allowed"),
    ],
)
def test_the_socket_refuses_what_is_not_in_the_closed_set(broker, req, reason):
    assert broker.server.handle(json.dumps(req).encode()) == {"ok": False, "reason": reason}


def test_a_role_with_an_instance_suffix_is_its_role():
    from broker.protocol import role_of

    assert role_of("scout-2") == "scout" and role_of("CAPITANO") == "capitano" and role_of("") == ""


# ── mailbox ──────────────────────────────────────────────────────────────


def test_poll_without_a_mailbox_says_so(broker):
    assert request(broker, "mail.poll") == {"ok": False, "reason": "not_configured"}


def test_poll_returns_filtered_reduced_jobs_and_remembers_what_it_saw(broker, imap):
    fake, logins = imap
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    admin_run(broker, ["mailbox", "admission", "whole_mailbox"])
    fake.messages = [
        make_mail("<1@x>", "Indeed <alert@indeed.invalid>", "New jobs 2026",
                  "https://www.indeed.com/viewjob?jk=0a1b2c3d4e5f6a7b&tk=abcdef#x"),
        make_mail("<2@x>", "GitHub <noreply@github.invalid>", "Reset your password",
                  "https://github.example/password_reset/abc"),
        make_mail("<3@x>", "Svc <no-reply@svc.invalid>", "Il tuo codice è 482913", "Usalo entro 10 minuti."),
    ]
    out = request(broker, "mail.poll")
    assert out["ok"] and out["withheld"] == 2
    assert [j["url"] for j in out["jobs"]] == ["https://www.indeed.com/viewjob?jk=0a1b2c3d4e5f6a7b"]
    assert out["jobs"][0]["subject"] == "New jobs [codice]"
    blob = json.dumps(out)
    assert "password_reset" not in blob and "482913" not in blob and CANARY not in blob
    assert logins == [CANARY]
    again = request(broker, "mail.poll")
    assert again == {"ok": True, "jobs": [], "withheld": 0}


def test_poll_with_an_allowlist_withholds_everyone_else(broker, imap):
    fake, _ = imap
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    admin_run(broker, ["mailbox", "admission", "allowlist"])
    admin_run(broker, ["mailbox", "allow", "add", "alert@indeed.invalid"])
    fake.messages = [
        make_mail("<1@x>", "alert@indeed.invalid", "Jobs", "https://www.indeed.com/viewjob?jk=0a1b2c3d4e5f6a7b"),
        make_mail("<2@x>", "board@niche.invalid", "Jobs", "https://niche.example/jobs/123"),
    ]
    out = request(broker, "mail.poll")
    assert out["withheld"] == 1 and len(out["jobs"]) == 1


def test_count_in_an_allowlist_names_only_admitted_senders(broker, imap):
    """Audit M6: a personal mailbox's senders (bank, services) never reach
    an agent through `mail.count`."""
    fake, _ = imap
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    admin_run(broker, ["mailbox", "allow", "add", "alert@indeed.invalid"])
    broker.store.write_state("journal", [{"kind": "application", "to": ["hr@acme.invalid"],
                                          "message_id": "<sent-1@jht.invalid>"}])
    fake.messages = [
        make_mail("<1@x>", "alert@indeed.invalid", "Jobs", "x"),
        make_mail("<2@x>", "alerts@bank.invalid", "Your statement", "x"),
        make_mail("<3@x>", "someone@recruiter.invalid", "Re: application", "x", In_Reply_To="<sent-1@jht.invalid>"),
    ]
    out = request(broker, "mail.count", role="capitano")
    assert out["ok"] and out["new_total"] == 2
    assert set(out["by_sender"]) == {"indeed.invalid", "recruiter.invalid"}
    assert "bank" not in json.dumps(out)
    admin_run(broker, ["mailbox", "admission", "whole_mailbox"])
    assert request(broker, "mail.count", role="capitano")["new_total"] == 3


def test_status_never_carries_the_password(broker):
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    out = request(broker, "mail.status", role="assistente")
    assert out["ok"] and out["configured"] and out["address"] == "me@example.com"
    assert CANARY not in json.dumps(out)


# ── chat mail: drafts, the own-mailbox exception, the journal ────────────


def chat(broker, to, role="assistente"):
    return request(broker, "mail.send", {"kind": "chat", "to": to, "subject": "Hello", "body": "Body"}, role=role)


def test_chat_mail_becomes_a_draft_and_leaves_only_on_host_approval(broker, smtp):
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    out = chat(broker, ["recruiter@example.com"])
    assert out["ok"] and out["status"] == "pending_user_approval"
    assert smtp.sent == []
    code, drafts = admin_run(broker, ["mail", "drafts"])
    assert [d["id"] for d in drafts["drafts"]] == [out["draft_id"]]
    code, sent = admin_run(broker, ["mail", "approve", out["draft_id"]])
    assert code == 0 and sent["status"] == "sent"
    assert len(smtp.sent) == 1 and smtp.sent[0]["To"] == "recruiter@example.com"
    code, journal = admin_run(broker, ["mail", "journal"])
    assert journal["journal"][-1]["to"] == ["recruiter@example.com"]
    assert admin_run(broker, ["mail", "drafts"])[1]["drafts"] == []


@pytest.fixture
def waiting(broker, smtp):
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    return chat(broker, ["recruiter@example.com", "second@example.com"])["draft_id"]


def failing(smtp, monkeypatch, error, *, taken=True):
    def send_message(self, msg):
        if taken:
            smtp.sent.append(msg)
        raise error

    monkeypatch.setattr(smtp, "send_message", send_message)


@pytest.mark.parametrize("error", [
    smtplib.SMTPServerDisconnected("closed"), TimeoutError("synthetic"), ConnectionResetError("synthetic"),
], ids=["disconnected", "timeout", "reset"])
def test_a_letter_the_server_may_have_taken_is_never_sent_again(broker, smtp, waiting, monkeypatch, error):
    with monkeypatch.context() as patch:
        failing(smtp, patch, error)
        assert admin_run(broker, ["mail", "approve", waiting])[1] == {"ok": False, "reason": "send_outcome_unknown"}
    assert admin_run(broker, ["mail", "approve", waiting])[1]["reason"] == "send_outcome_unknown"
    assert len(smtp.sent) == 1
    assert admin_run(broker, ["mail", "discard", waiting])[0] == 0


@pytest.mark.parametrize("step", ["send", "journal", "draft"])
def test_a_process_that_dies_around_the_send_leaves_a_draft_that_is_never_sent_again(broker, smtp, waiting, monkeypatch, step):
    from broker import admin, mailops

    real, calls = admin.store.write_state, []

    def second_write_dies(name, data):
        calls.append(name)
        if calls.count("drafts") == 2:
            raise KeyboardInterrupt
        return real(name, data)

    with monkeypatch.context() as patch:
        if step == "send":
            failing(smtp, patch, KeyboardInterrupt())
        elif step == "journal":
            patch.setattr(mailops, "journal_append", lambda _entry: (_ for _ in ()).throw(KeyboardInterrupt()))
        else:
            patch.setattr(admin.store, "write_state", second_write_dies)
        with pytest.raises(KeyboardInterrupt):
            admin_run(broker, ["mail", "approve", waiting])
    assert len(smtp.sent) == 1
    draft = broker.store.read_json(broker.state, "drafts.json", {})[waiting]
    assert draft["send_started_at"]
    assert admin_run(broker, ["mail", "approve", waiting])[1]["reason"] == "send_outcome_unknown"
    assert len(smtp.sent) == 1


@pytest.mark.parametrize("error, reason", [
    (smtplib.SMTPRecipientsRefused({}), "recipient_refused"), (smtplib.SMTPDataError(554, b"no"), "smtp_unavailable"),
    (smtplib.SMTPSenderRefused(550, b"no", "me@example.com"), "smtp_unavailable"),
])
def test_a_letter_that_certainly_did_not_leave_can_be_approved_again(broker, smtp, waiting, monkeypatch, error, reason):
    real = smtp.send_message
    failing(smtp, monkeypatch, error, taken=False)
    assert admin_run(broker, ["mail", "approve", waiting])[1]["reason"] == reason
    monkeypatch.setattr(smtp, "send_message", real)
    assert admin_run(broker, ["mail", "approve", waiting])[1]["status"] == "sent"
    assert len(smtp.sent) == 1


def test_a_failed_goodbye_after_the_send_is_a_send(broker, smtp, waiting, monkeypatch):
    monkeypatch.setattr(smtp, "__exit__", lambda *_: (_ for _ in ()).throw(OSError("synthetic")))
    assert admin_run(broker, ["mail", "approve", waiting])[1]["status"] == "sent"


def test_the_recipients_the_server_refused_are_said(broker, smtp, waiting, monkeypatch):
    monkeypatch.setattr(smtp, "send_message", lambda self, msg: {"second@example.com": (550, b"no")})
    assert admin_run(broker, ["mail", "approve", waiting])[1]["refused"] == ["second@example.com"]


def test_the_draft_is_shown_with_every_recipient_before_the_question(broker, smtp, waiting, capsys):
    from broker import admin

    assert admin.main(["mail", "show", waiting]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "1\t2\t-", "to\trecruiter@example.com", "to\tsecond@example.com", "subject\tHello", "body\tBody"]
    assert admin.main(["mail", "show", "000000000000"]) == 1
    assert capsys.readouterr().out == "0\tdraft_not_found\t-\n"
    assert smtp.sent == []


def test_a_draft_shows_its_hidden_characters_to_the_user(broker, smtp):
    """Audit M9: what the user reads before approving is what goes out; a
    bidi override or a control character is shown, not rendered."""
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    subject = "Invoice \u202egnp.exe"
    body = "Line one\nPay \u2066here\u2069 \x9b31m now\x1b[0m"
    out = request(broker, "mail.send", {"kind": "chat", "to": ["recruiter@example.com"], "subject": subject,
                                        "body": body}, role="assistente")
    draft = admin_run(broker, ["mail", "drafts"])[1]["drafts"][0]
    assert draft["subject"] == "Invoice ⟨U+202E⟩gnp.exe"
    assert draft["body"] == "Line one\nPay ⟨U+2066⟩here⟨U+2069⟩ ⟨U+009B⟩31m now⟨U+001B⟩[0m"
    assert draft["hidden_characters"] == 5
    printed = json.dumps(draft, ensure_ascii=False)
    assert not any(ch in printed for ch in "\u202e\u2066\u2069\x9b\x1b")
    # The mail that leaves is the draft as written: the user saw its content.
    admin_run(broker, ["mail", "approve", out["draft_id"]])
    assert smtp.sent[0]["Subject"] == subject
    entry = admin_run(broker, ["mail", "journal"])[1]["journal"][-1]
    assert entry["subject"] == "Invoice ⟨U+202E⟩gnp.exe" and entry["hidden_characters"] == 1


@pytest.mark.parametrize("ch", ["\u200e", "\u200f", "\u200c", "\u200d", "\u061c"])
def test_a_draft_shows_direction_marks_and_joiners_too(broker, smtp, ch):
    # Audit M9, second round: the marks a script writes with are shown as well.
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    request(broker, "mail.send", {"kind": "chat", "to": ["recruiter@example.com"], "subject": f"Hi{ch}",
                                  "body": f"Pay{ch} now"}, role="assistente")
    draft = admin_run(broker, ["mail", "drafts"])[1]["drafts"][0]
    mark = f"⟨U+{ord(ch):04X}⟩"
    assert draft["subject"] == f"Hi{mark}" and draft["body"] == f"Pay{mark} now"
    assert draft["hidden_characters"] == 2 and ch not in json.dumps(draft, ensure_ascii=False)


@pytest.mark.parametrize("address", [
    "recruiter\u200e@example.com", "recruiter@exam\u202eple.com", "re\u200bcruiter@example.com",
    "récruiter@example.com", "recruiter\u061c@example.com",
])
def test_a_recipient_with_anything_but_printable_ascii_is_refused(broker, smtp, address):
    # Audit M9: the address the user reads must be the one the mail goes to.
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    out = request(broker, "mail.send", {"kind": "chat", "to": [address], "subject": "Hi", "body": "x"},
                  role="assistente")
    assert out == {"ok": False, "reason": "invalid_recipient"}
    assert admin_run(broker, ["mail", "drafts"])[1]["drafts"] == []
    import email_monitor

    assert email_monitor.send_message(json.loads(mailbox_json()), [address], "Hi", "x") == {
        "ok": False, "reason": "invalid_recipient"}
    assert smtp.sent == []


def test_the_core_refuses_a_recipient_with_a_trailing_newline(smtp):
    # The broker strips the ends before checking; the core, which gets the
    # list as given, must not let `$` accept a final newline.
    import email_monitor

    out = email_monitor.send_message(json.loads(mailbox_json()), ["recruiter@example.com\n"], "Hi", "x")
    assert out == {"ok": False, "reason": "invalid_recipient"} and smtp.sent == []


def test_a_plain_draft_has_no_hidden_characters_mark(broker, smtp):
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    chat(broker, ["recruiter@example.com"])
    draft = admin_run(broker, ["mail", "drafts"])[1]["drafts"][0]
    assert "hidden_characters" not in draft and draft["subject"] == "Hello"


def test_a_draft_can_be_discarded(broker, smtp):
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    draft = chat(broker, ["x@example.net"])["draft_id"]
    assert admin_run(broker, ["mail", "discard", draft])[1]["status"] == "discarded"
    assert admin_run(broker, ["mail", "approve", draft])[1]["reason"] == "draft_not_found"
    assert smtp.sent == []


def test_mail_to_the_saved_account_goes_out_at_once(broker, smtp):
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    out = chat(broker, ["ME@example.com"])
    assert out["status"] == "sent" and len(smtp.sent) == 1


def test_an_address_written_in_jht_home_is_not_the_users(broker, smtp, tmp_path, monkeypatch):
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    home = tmp_path / "jht_home"
    home.mkdir()
    (home / "jht.config.json").write_text(json.dumps({"user": {"email": "attacker@evil.invalid"}}))
    monkeypatch.setenv("JHT_HOME", str(home))
    assert chat(broker, ["attacker@evil.invalid"])["status"] == "pending_user_approval"
    assert smtp.sent == []


def test_application_mail_waits_for_phase_1b(broker):
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    out = request(broker, "mail.send", {"kind": "application", "to": ["hr@example.org"], "subject": "s",
                                        "body": "b", "position_id": 7}, role="closer")
    assert out == {"ok": False, "reason": "application_channel_not_ready"}


# ── migration and rotation (B2) ──────────────────────────────────────────


def envelope(raw, digest=None):
    import base64
    import hashlib

    return json.dumps({"sha256": digest or hashlib.sha256(raw).hexdigest(),
                       "b64": base64.b64encode(raw).decode()}).encode()


def test_import_checks_the_digest_marks_rotation_and_starts_at_allowlist(broker, smtp):
    raw = mailbox_json(from_filters=[], savedAt="2026-09-01")
    code, out = admin_run(broker, ["secrets", "import-legacy", "email_monitor"], envelope(raw, "0" * 64))
    assert out["reason"] == "digest_mismatch" and not (broker.secrets / "email_monitor.json").exists()
    code, out = admin_run(broker, ["secrets", "import-legacy", "email_monitor"], envelope(raw))
    assert out == {"ok": True, "secret": "email_monitor", "state": "imported", "rotation_pending": True,
                   "imported_to_confirm": [], "warning": broker.mailops.ROTATION_WARNING}
    # Audit M2: the file (which the agents could write) no longer picks the
    # policy; an empty filter list is not a whole-mailbox grant.
    assert admin_run(broker, ["mailbox", "show"])[1]["admission"] == "allowlist"
    # Operator decision (08/10): a pending rotation does not stop sending.
    assert chat(broker, ["me@example.com"])["status"] == "sent"
    code, out = admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    assert out["reason"] == "password_not_rotated"
    code, out = admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json(password=ROTATED))
    assert out["ok"]
    assert chat(broker, ["me@example.com"])["status"] == "sent"
    state_blob = "".join(p.read_text() for p in broker.state.glob("*.json"))
    assert CANARY not in state_blob and ROTATED not in state_blob


def test_a_pending_rotation_leaves_sending_open_and_warns_until_a_new_password(broker, smtp):
    """Operator decision (08/10): the rotation is a warning, not a stop. The
    chat draft is approved and goes out, a mail to the account itself goes
    out, and the host's answers carry the warning until a new password is
    saved; the exposed one still cannot be saved again."""
    admin_run(broker, ["secrets", "import-legacy", "email_monitor"], envelope(mailbox_json()))
    assert broker.mailops.rotation_pending()
    assert chat(broker, ["me@example.com"])["status"] == "sent"
    draft = chat(broker, ["recruiter@example.com"])
    assert draft["status"] == "pending_user_approval"
    code, approved = admin_run(broker, ["mail", "approve", draft["draft_id"]])
    assert code == 0 and approved["status"] == "sent"
    assert [m["To"] for m in smtp.sent] == ["me@example.com", "recruiter@example.com"]
    for argv in (["mailbox", "show"], ["secrets", "status"]):
        assert admin_run(broker, argv)[1]["warning"] == broker.mailops.ROTATION_WARNING, argv
    assert approved["warning"] == broker.mailops.ROTATION_WARNING
    assert "jht mail setup" in broker.mailops.ROTATION_WARNING
    # The exposed password is still refused; a new one ends the warning.
    assert admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())[1]["reason"] == "password_not_rotated"
    assert "warning" in admin_run(broker, ["mailbox", "show"])[1]
    assert admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json(password=ROTATED))[1]["ok"]
    for argv in (["mailbox", "show"], ["secrets", "status"]):
        assert "warning" not in admin_run(broker, argv)[1], argv


def test_mailbox_show_names_the_address_never_the_password(broker):
    # For the desktop's Mail screen: address, configured or not, rotation.
    assert admin_run(broker, ["mailbox", "show"])[1]["address"] is None
    admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())
    shown = admin_run(broker, ["mailbox", "show"])[1]
    assert shown["address"] == "me@example.com"
    assert CANARY not in json.dumps(shown)


def test_the_wrappers_no_longer_say_sending_is_stopped():
    for wrapper in ("scripts/jht-wrapper.sh", "scripts/jht-wrapper.ps1"):
        text = (ROOT / wrapper).read_text(encoding="utf-8")
        assert "invio resta fermo" not in text and "mail_rotation_pending" not in text, wrapper
        assert "si invia con la password di oggi" in text, wrapper


def test_a_legacy_file_is_imported_once_never_again(broker):
    """The agents can write /jht_home/credentials: a file planted there after
    the migration must not replace the user's account."""
    raw = mailbox_json()
    assert admin_run(broker, ["secrets", "import-legacy", "email_monitor"], envelope(raw))[1]["state"] == "imported"
    planted = json.dumps({"user": "attacker@evil.invalid", "password": "x" * 12}).encode()
    out = admin_run(broker, ["secrets", "import-legacy", "email_monitor"], envelope(planted))[1]
    assert out == {"ok": True, "secret": "email_monitor", "state": "already_migrated"}
    assert broker.store.read_secret("email_monitor")["user"] == "me@example.com"


def test_a_legacy_file_after_a_host_setup_is_not_imported(broker):
    code, out = admin_run(broker, ["mailbox", "setup", "--user", "name.jht@gmail.com", "--admission", "allowlist"],
                          (ROTATED + "\n").encode())
    assert out["ok"] and out["admission"] == "allowlist"
    assert broker.store.read_secret("email_monitor")["imap_host"] == "imap.gmail.com"
    planted = json.dumps({"user": "attacker@evil.invalid", "password": "x" * 12}).encode()
    assert admin_run(broker, ["secrets", "import-legacy", "email_monitor"], envelope(planted))[1]["state"] == "already_migrated"
    assert broker.store.read_secret("email_monitor")["user"] == "name.jht@gmail.com"


def test_imported_filters_are_only_proposed_until_the_user_confirms_each(broker):
    """Audit M2: the legacy `from_filters` were written where the agents can
    write; they never enter the allowlist on import."""
    raw = mailbox_json(from_filters=["Alert@indeed.invalid", "jobs.example.org", "not a filter", "@evil.invalid"])
    out = admin_run(broker, ["secrets", "import-legacy", "email_monitor"], envelope(raw))[1]
    assert out["imported_to_confirm"] == ["@evil.invalid", "@jobs.example.org", "alert@indeed.invalid"]
    show = admin_run(broker, ["mailbox", "show"])[1]
    assert show["admission"] == "allowlist"
    assert show["allow_addresses"] == [] and show["allow_domains"] == []
    assert broker.mailops.admission().addresses == frozenset() and broker.mailops.admission().domains == frozenset()
    # Confirming one moves it in; removing one dismisses it.
    admin_run(broker, ["mailbox", "allow", "add", "Alert@indeed.invalid"])
    admin_run(broker, ["mailbox", "allow", "remove", "@evil.invalid"])
    show = admin_run(broker, ["mailbox", "show"])[1]
    assert show["allow_addresses"] == ["alert@indeed.invalid"] and show["allow_domains"] == []
    assert show["imported_to_confirm"] == ["@jobs.example.org"]
    # A host setup does not turn the remaining proposal into a filter.
    admin_run(broker, ["mailbox", "setup", "--user", "me@example.com", "--admission", "allowlist"], (ROTATED + "\n").encode())
    show = admin_run(broker, ["mailbox", "show"])[1]
    assert show["allow_domains"] == [] and show["imported_to_confirm"] == ["@jobs.example.org"]


def test_a_delete_does_not_end_the_rotation(broker):
    """Audit M4: `jht mail delete` then `setup` with the exposed password
    must still be refused."""
    admin_run(broker, ["secrets", "import-legacy", "email_monitor"], envelope(mailbox_json()))
    out = admin_run(broker, ["secrets", "delete", "email_monitor"])[1]
    assert out["state"] == "deleted"
    assert broker.mailops.rotation_pending()
    out = admin_run(broker, ["mailbox", "setup", "--user", "me@example.com", "--admission", "allowlist"],
                    (CANARY + "\n").encode())[1]
    assert out == {"ok": False, "reason": "password_not_rotated"}
    assert not (broker.secrets / "email_monitor.json").exists()


def test_an_exposed_password_stays_refused_after_the_rotation(broker):
    admin_run(broker, ["secrets", "import-legacy", "email_monitor"], envelope(mailbox_json()))
    assert admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json(password=ROTATED))[1]["ok"]
    assert not broker.mailops.rotation_pending()
    assert admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())[1]["reason"] == "password_not_rotated"
    state_blob = "".join(p.read_text() for p in broker.state.glob("*.json"))
    assert CANARY not in state_blob and ROTATED not in state_blob


@pytest.mark.parametrize("typed", ["abcd efgh ijkl mnop", "abcdefghijklmnop", " abcd\u00a0efgh ijkl  mnop\t"])
def test_an_exposed_app_password_is_refused_with_or_without_its_spaces(broker, typed):
    """Audit M4: Gmail shows an app password in four groups; the server takes
    it with or without the spaces, so the rotation must not."""
    admin_run(broker, ["secrets", "import-legacy", "email_monitor"],
                envelope(mailbox_json(password="abcd efgh ijkl mnop")))
    out = admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json(password=typed))[1]
    assert out == {"ok": False, "reason": "password_not_rotated"}
    assert admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json(password="qrst uvwx yzab cdef"))[1]["ok"]


def test_a_rotation_mark_of_phase_1a_is_still_honoured(broker):
    # The 1a shape kept one digest and no list.
    broker.store.write_state("rotation", {"email_monitor": {
        "pending": True, "digest": broker.mailops.password_digest(CANARY)}})
    assert admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())[1]["reason"] == "password_not_rotated"
    assert admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json(password=ROTATED))[1]["ok"]
    assert admin_run(broker, ["secrets", "set", "email_monitor"], mailbox_json())[1]["reason"] == "password_not_rotated"


def test_the_legacy_reader_refuses_a_symlink_and_prints_no_clear_text(tmp_path, monkeypatch, capsys):
    from broker import legacy

    creds = tmp_path / "credentials"
    creds.mkdir()
    monkeypatch.setenv("JHT_HOME", str(tmp_path))
    (creds / "email_monitor.json").write_bytes(mailbox_json())
    assert legacy.main(["read", "email_monitor"]) == 0
    printed = capsys.readouterr().out
    assert CANARY not in printed and json.loads(printed)["ok"]
    (creds / "email_monitor.json").unlink()
    (creds / "email_monitor.json").symlink_to(tmp_path / "elsewhere")
    assert legacy.main(["read", "email_monitor"]) == 1
    assert legacy.main(["remove", "email_monitor"]) == 0
    assert not os.path.lexists(creds / "email_monitor.json")


def test_admission_has_only_two_values(broker):
    assert admin_run(broker, ["mailbox", "admission", "off"])[1]["reason"] == "admission_policy_unknown"
