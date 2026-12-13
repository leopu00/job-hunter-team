"""`jht mail approve` shows every recipient and asks in a terminal; an email that may have left is never sent again.

Synthetic: the functions of the wrapper with a fake `broker_admin`, no container and no mail.
"""
from __future__ import annotations

import os

import pytest

from test_apply_host_wrapper import functions, in_terminal, script
from wrapper_texts import LANGUAGES, catalog

SHOWN = r"1\t2\t-\nto\tfirst@example.com\nto\tsecond@example.com\nsubject\tHello\nbody\tLine one\nbody\tLine two\n"


def command(shown=SHOWN, answer='{"ok": true, "status": "sent"}', code=0, lang="it"):
    return (
        functions("mail_approve", "mail_not_sent")
        + f"\nJHT_SAY_LANG={lang}\n"
        + "broker_admin() { printf '%s\\n' \"$*\" >> \"$FAKE_LOG\"; "
        + f"case \"$2\" in show) printf '{shown}' ;; approve) printf '%s\\n' '{answer}'; return {code} ;; esac; }}\n"
        + "mail_approve 0a1b2c"
    )


@pytest.fixture
def box(tmp_path):
    log = tmp_path / "calls.log"
    log.write_text("")
    return {**os.environ, "FAKE_LOG": str(log)}, log


@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_recipient_and_the_text_are_shown_before_the_question(box, lang):
    env, log = box
    code, out = in_terminal(command(lang=lang), env, "s")
    texts = catalog(lang)
    assert code == 0 and log.read_text().split("\n")[:2] == ["mail show 0a1b2c", "mail approve 0a1b2c"]
    question = out.index(texts["wrapper.line.mail.draft_ask"])
    for shown in ("first@example.com", "second@example.com", "Hello", "Line one", "Line two", texts["wrapper.line.mail.draft_note"],
                  texts["wrapper.line.mail.draft_to"].replace("%s", "2")):
        assert 0 <= out.index(shown) < question


def test_without_a_yes_nothing_is_sent(box):
    env, log = box
    assert in_terminal(command(), env, "n")[0] == 1
    assert log.read_text() == "mail show 0a1b2c\n"


def test_without_a_terminal_nothing_is_sent(box):
    import subprocess

    env, log = box
    done = subprocess.run(["bash", "-c", script(command())], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    assert done.returncode == 1 and "approve" not in log.read_text()


@pytest.mark.parametrize("lang", LANGUAGES)
def test_an_email_that_may_have_left_says_so_at_the_send_and_after(box, lang):
    env, log = box
    said = catalog(lang)["wrapper.line.mail.draft_unknown"].split("%s")[0]
    code, out = in_terminal(command(answer='{"ok": false, "reason": "send_outcome_unknown"}', code=1, lang=lang), env, "s")
    assert code == 1 and said in out and "0a1b2c" in out
    code, out = in_terminal(command(shown=r"0\tsend_outcome_unknown\t2026-12-14\n", lang=lang), env, None)
    assert code == 1 and said in out and "2026-12-14" in out


def test_a_broker_that_gives_no_answer_after_the_yes_is_an_unknown_outcome(box):
    env, _ = box
    code, out = in_terminal(command(answer="", code=137, lang="en"), env, "s")
    assert code == 1 and catalog("en")["wrapper.line.mail.draft_unknown"].split("%s")[0] in out
