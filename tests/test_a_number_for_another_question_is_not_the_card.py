"""A bare number typed in a terminal answers the open card only while the card is what was asked last (JHT-T363).

A card of the questionnaire is optional and stays open while the Assistente goes on in words. «How many years of experience?»,
«3»: the 3 was recorded as the third option of the card, in the person's name, and the Assistente never read the years.
"""

from __future__ import annotations

import json
import subprocess
import time

import pytest

from test_agent_questions import ROOT, aq, box  # noqa: F401  (box is a fixture)
from test_profile_confirm_card import ask, stage
from test_terminal_reply_answers_the_card import reply, stored_answers


def card(box, seconds_ago: int = 60) -> str:
    done = subprocess.run([str(ROOT / "agents" / "_tools" / "jht-notify-user"), "--agent", "assistente", "--oggetto", "Mode",
                           "--option", "remote=Remote", "--option", "hybrid=Hybrid", "--option", "onsite=On site", "Which way of working?"],
                          capture_output=True, text=True, env=box.env)
    assert done.returncode == 0, done.stderr
    age_cards(box, seconds_ago)
    return aq.answer_code(done.stdout.split("id=")[1].strip())


def age_cards(box, seconds_ago: int) -> None:
    import sqlite3
    with sqlite3.connect(box.db, timeout=10) as conn:
        conn.execute("UPDATE pending_user_messages SET created_at = datetime('now', ?) WHERE source_action = 'agent_question'",
                     (f"-{seconds_ago} seconds",))


def says(box, text: str, seconds_ago: float = 5, role: str = "assistant") -> None:
    chat = box.home / "agents" / "assistente" / "chat.jsonl"
    chat.parent.mkdir(parents=True, exist_ok=True)
    with chat.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"role": role, "text": text, "ts": time.time() - seconds_ago, "done": True}) + "\n")


def test_a_number_after_another_question_goes_to_the_agent_and_says_how_to_answer_the_card(box):
    code = card(box)
    says(box, "How many years of experience do you have?")
    assert reply(box, "assistente", "3") == {"result": "chat", "openCard": code}
    assert stored_answers(box) == []
    # the card is still there for who means it
    assert reply(box, "assistente", f"{code} 3")["result"] == "answered"
    assert stored_answers(box)[0]["scelte"] == ["onsite"]


@pytest.mark.parametrize("text", ["The card is in this chat, above: pick one there.", "Saved. Let us go on."])
def test_a_line_that_asks_nothing_leaves_the_number_to_the_card(box, text):
    card(box)
    says(box, text)
    assert reply(box, "assistente", "3")["result"] == "answered"


def test_a_question_that_names_the_card_is_about_the_card(box):
    code = card(box)
    says(box, f"Can you answer the card {code}?")
    assert reply(box, "assistente", "3")["result"] == "answered"


def test_a_question_about_the_list_of_cards_is_about_the_card(box):
    card(box)
    says(box, "Can you type /cards and pick one?")
    assert reply(box, "assistente", "3")["result"] == "answered"


def test_a_question_asked_before_the_card_or_settled_since_does_not_count(box):
    card(box)
    says(box, "How many years?", seconds_ago=90)
    assert reply(box, "assistente", "3")["result"] == "answered"
    card(box)
    says(box, "And which salary?", seconds_ago=20)
    says(box, "Noted.", seconds_ago=10)
    assert reply(box, "assistente", "2")["result"] == "answered"


def test_the_question_of_the_person_does_not_count(box):
    card(box)
    says(box, "what is this?", role="user")
    assert reply(box, "assistente", "1")["result"] == "answered"


def test_the_label_still_answers_the_card(box):
    card(box)
    says(box, "How many years of experience do you have?")
    assert reply(box, "assistente", "hybrid")["result"] == "answered"


def test_the_card_that_saves_the_profile_keeps_its_1(box):
    stage(box)
    ask(box)
    age_cards(box, 60)
    says(box, "Is it all right?")
    assert reply(box, "assistente", "1")["result"] == "answered"


def test_a_number_the_card_does_not_have_is_plain_chat(box):
    card(box)
    says(box, "How many years of experience do you have?")
    assert reply(box, "assistente", "12") == {"result": "chat"}
