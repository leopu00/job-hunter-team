"""For the day a yes of the website counts again (WEB_YES_OPEN; closed in this version: test_broker_web_yes_closed.py).
With the website sync paused no yes of the website reaches the check before a send, not even one fetched before the pause."""
import json

import pytest

from test_broker_web_sync_switch import ACCOUNT, Reply, admin, ask, broker  # noqa: F401

ROW = {"id": "22222222-2222-4222-8222-222222222222", "legacy_id": 7, "created_at": "2026-12-13T10:00:00.000Z",
       "action": "position.apply_authorize", "status": "done", "host": "jobs.example.com"}
REVOKE = {**ROW, "id": "33333333-3333-4333-8333-333333333333", "created_at": "2026-12-13T11:00:00.000Z",
          "action": "position.apply_revoke"}


def website(broker, monkeypatch, rows, during=None):  # noqa: F811
    class Answer(Reply):
        def read(self, *_):
            if during:
                during()
            return json.dumps({"ok": True, "account_id": ACCOUNT, "authorizations": rows, "cursor": None}).encode()

    monkeypatch.setattr(broker.webauth, "urlopen", lambda request, timeout=None: Answer())


def proven(broker):  # noqa: F811
    return ask(broker, "apply.check", position_id=7).get("proven", False)


def claimed(broker):  # noqa: F811
    return ask(broker, "apply.claim", position_id=7, destination="web:example.com").get("claimed", False)


@pytest.fixture(autouse=True)
def open_again(broker, monkeypatch):  # noqa: F811
    monkeypatch.setattr(broker.webauth, "WEB_YES_OPEN", True)


@pytest.fixture
def fetched(broker, monkeypatch):  # noqa: F811
    admin(broker, "apply", "web-sync", "on")
    website(broker, monkeypatch, [ROW])
    broker.webauth.sync()
    assert proven(broker) is True
    return broker


@pytest.mark.parametrize("pause", ["host", "box"])
def test_a_yes_fetched_before_the_pause_does_not_count_during_it(fetched, pause):
    admin(fetched, "apply", "web-sync", "off") if pause == "host" else ask(fetched, "web.pause")
    assert proven(fetched) is False and claimed(fetched) is False
    assert ask(fetched, "apply.check", position_id=7) == {"ok": False, "reason": "web_sync_paused"}


@pytest.mark.parametrize("content", ["", "{not json", "[]", "{}", '{"sync": true}', '{"sync": "ON"}'])
def test_a_state_of_the_pause_that_does_not_say_on_or_cannot_be_read_is_a_no(fetched, tmp_path, content):
    files = [path for path in (tmp_path / "state").glob("*.json") if '"sync"' in path.read_text()]
    assert len(files) == 1
    files[0].write_text(content)
    assert proven(fetched) is False and claimed(fetched) is False


def test_after_the_resume_it_waits_for_the_first_answer_of_the_website(fetched, monkeypatch):
    admin(fetched, "apply", "web-sync", "off")
    admin(fetched, "apply", "web-sync", "on")
    assert proven(fetched) is False and claimed(fetched) is False
    website(fetched, monkeypatch, [])
    fetched.webauth.sync()
    admin(fetched, "apply", "web-sync", "on")  # said again at every start: not a resume
    assert proven(fetched) is True and claimed(fetched) is True and claimed(fetched) is False


def test_a_withdrawal_made_on_the_website_during_the_pause_arrives_first(fetched, monkeypatch):
    admin(fetched, "apply", "web-sync", "off")
    admin(fetched, "apply", "web-sync", "on")
    website(fetched, monkeypatch, [REVOKE])
    fetched.webauth.sync()
    assert proven(fetched) is False


def test_an_answer_that_lands_after_the_pause_is_not_recorded(broker, monkeypatch):  # noqa: F811
    admin(broker, "apply", "web-sync", "on")
    website(broker, monkeypatch, [ROW], during=lambda: broker.webauth.pause_sync())
    with pytest.raises(broker.webauth.WebAuthRefusal) as refused:
        broker.webauth.sync()
    assert refused.value.code == "web_sync_paused"
    admin(broker, "apply", "web-sync", "on")
    website(broker, monkeypatch, [])
    broker.webauth.sync()
    assert proven(broker) is False


def test_a_yes_of_this_computer_does_not_depend_on_the_sync(broker):  # noqa: F811
    admin(broker, "apply", "record", "7", "2026-12-13T10:00:00.000Z", "web:example.com")
    assert proven(broker) is True and claimed(broker) is True
