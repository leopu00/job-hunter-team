"""In this version a yes given on the website sends nothing: not with the sync on, not on another computer, not after a restore."""
import json

import pytest

from test_broker_web_sync_switch import ACCOUNT, TOKEN, admin, ask, broker  # noqa: F401
from test_broker_web_yes_paused import REVOKE, ROW, claimed, proven, website  # noqa: F401

CLOSED = {"ok": False, "reason": "web_yes_closed"}


def register(tmp_path):
    return tmp_path / "state" / "authorisations.json"


def fetch(broker, monkeypatch, rows):  # noqa: F811
    admin(broker, "apply", "web-sync", "on")
    website(broker, monkeypatch, rows)
    return broker.webauth.sync()


def test_a_yes_of_the_website_is_not_recorded_with_the_sync_on_and_the_cursor_goes_on(broker, monkeypatch):  # noqa: F811
    result = fetch(broker, monkeypatch, [ROW])
    assert result["processed"] == 0 and result["skipped"] == {"web_yes_closed": 1}
    assert proven(broker) is False and claimed(broker) is False
    assert fetch(broker, monkeypatch, [ROW])["skipped"] == {}, "seen once"


@pytest.mark.parametrize("lost", ["another computer", "a copied folder", "a restored register"])
def test_an_empty_register_gives_no_second_send(broker, monkeypatch, tmp_path, lost):  # noqa: F811
    fetch(broker, monkeypatch, [ROW])
    first = claimed(broker)
    files = {path: path.read_bytes() for path in (tmp_path / "state").glob("*.json")}
    for path in files:
        if lost != "a restored register" or path == register(tmp_path):
            path.unlink()
    broker.webauth.set_account(ACCOUNT)  # what the host tells the broker at every start; it forgets the rows already seen
    broker.webauth.set_token(TOKEN)
    fetch(broker, monkeypatch, [ROW])
    assert [first, claimed(broker)] == [False, False]


@pytest.mark.parametrize("sync", ["on", "off"])
def test_a_yes_recorded_by_an_earlier_version_does_not_go_out_after_the_update(broker, tmp_path, sync):  # noqa: F811
    from broker import notary

    notary.record(7, ROW["created_at"], "user_web", "web:example.com")
    assert json.loads(register(tmp_path).read_text())["positions"]["7"]["state"] == "valid"
    admin(broker, "apply", "web-sync", sync)
    assert ask(broker, "apply.check", position_id=7) == CLOSED
    assert ask(broker, "apply.claim", position_id=7, destination="web:example.com") == CLOSED
    assert json.loads(register(tmp_path).read_text())["positions"]["7"]["state"] == "valid", "refused, not spent"


def test_a_withdrawal_of_the_website_still_takes_back_an_older_yes_of_this_computer(broker, monkeypatch):  # noqa: F811
    admin(broker, "apply", "record", "7", "2026-12-13T09:00:00.000Z", "web:example.com")
    result = fetch(broker, monkeypatch, [ROW, REVOKE])
    assert (result["processed"], result["skipped"]) == (1, {"web_yes_closed": 1})
    assert proven(broker) is False and claimed(broker) is False


def test_a_yes_of_this_computer_goes_out_also_when_the_website_says_yes_too(broker, monkeypatch):  # noqa: F811
    admin(broker, "apply", "record", "7", "2026-12-13T09:00:00.000Z", "web:example.com")
    fetch(broker, monkeypatch, [ROW])
    assert proven(broker) is True and claimed(broker) is True and claimed(broker) is False


def test_a_yes_given_again_from_the_terminal_replaces_the_one_of_the_website(broker):  # noqa: F811
    from broker import notary

    notary.record(7, ROW["created_at"], "user_web", "web:example.com")
    admin(broker, "apply", "record", "7", "2026-12-13T12:00:00.000Z", "web:example.com")
    assert proven(broker) is True and claimed(broker) is True
