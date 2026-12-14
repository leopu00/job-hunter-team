"""«I do not know» on the card of the plan, or no answer at all, does not stop the search (JHT-T393).

The person answered «I do not know»: the Assistente had been told that the team cannot start without a plan, so it never
wrote `ready.flag`, the tools were never switched, the Capitano never started, and no further card came. Nothing said so.
The run already knows how to open on the smallest plan (`begin-burst`); what was missing is everything before it."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from test_agent_questions import ROOT, box  # noqa: F401  (box is a fixture)
from test_first_run_start_after_the_card import age, sender  # noqa: F401  (sender is a fixture)
from test_plan_question_is_always_a_card import LANGS, LOCALES, SUFFIX, ago, answer, configure, import_profile, questions, run, run_is_open

APPLY = ROOT / "shared" / "skills" / "profile_apply.py"
SKILLS = ROOT / "agents" / "_skills"


def ready(box) -> Path:
    return box.home / "profile" / "ready.flag"


def told(box, agent: str = "assistente") -> list[str]:
    chat = box.home / "agents" / agent / "chat.jsonl"
    return [json.loads(line)["text"] for line in chat.read_text(encoding="utf-8").splitlines()] if chat.exists() else []


def card(box, choice: str | None, minutes: float) -> str:
    """A profile fit to start, and the card of the plan in the Assistente's chat, answered (or left) `minutes` ago."""
    configure(box)
    import_profile(box, minutes_ago=600)
    asked = run(box, "ask-plan", "--agent", "assistente")
    assert asked["asked"], asked
    if choice:
        answer(box, asked["question_id"], choice, when=ago(minutes))
    else:
        path = box.home / "state" / "first-run.json"
        state = json.loads(path.read_text(encoding="utf-8"))
        state["plan_question"]["asked_at"] = ago(minutes).isoformat(timespec="seconds")
        path.write_text(json.dumps(state), encoding="utf-8")
    return asked["question_id"]


# ── what the Assistente reads and says ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("lang", LANGS)
def test_after_i_do_not_know_the_answer_names_the_smallest_plan_in_the_language_of_the_person(box, lang):
    card(box, "unknown", 0)

    out = run(box, "ask-plan", "--agent", "assistente", lang=lang)

    catalog = json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))
    assert not out["asked"] and out["start_without_plan"] is True and out["assumed_plan"] == "plus", out
    assert out["tell_user"] == catalog["plan.assumed_tell"] % "Plus"


@pytest.mark.parametrize("lang", LANGS)
def test_the_card_says_what_happens_when_the_person_does_not_know(lang):
    catalog = json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))
    assert catalog["plan.question_unknown"] in catalog["plan.question_text"], "the card names its own last option"


# ── the next cards ───────────────────────────────────────────────────────────────────────────────

def next_card(box) -> dict:
    env = dict(box.env, PYTHONPATH=str(Path(yaml.__file__).resolve().parent.parent))
    done = subprocess.run([sys.executable, str(APPLY)], input='{"next_card": true}', capture_output=True, text=True,
                          env=env, timeout=120)
    return json.loads(done.stdout)["next_card"]


def test_the_questionnaire_goes_on_after_i_do_not_know(box):
    card(box, "unknown", 0)
    out = next_card(box)
    assert out.get("asked") is True, out
    assert len(questions(box)) == 2


def test_the_questionnaire_waits_while_the_card_of_the_plan_is_open(box):
    card(box, None, 0)
    assert next_card(box) == {"asked": False, "plan_declared": False}


# ── the net: the Assistente did not start the team ───────────────────────────────────────────────

@pytest.mark.parametrize("choice,minutes", [("unknown", 6), (None, 11)])
def test_the_net_starts_the_team_and_says_so(sender, choice, minutes):
    box = sender
    card(box, choice, minutes)
    assert not ready(box).exists()

    out = run(box, "plan-question-check", lang="en")

    assert out["action"] == "start" and out["ready_flag"] is True and out["plan"] == "plus", out
    assert ready(box).is_file()
    (line,) = told(box)
    assert "Plus" in line
    # the next tick does not say it again; the run then opens on the smallest plan and declares it
    run(box, "plan-question-check", lang="en")
    assert len(told(box)) == 1
    burst = run(box, "begin-burst")
    assert burst["phase"] == "burst" and burst["plan"]["plan"] == "plus" and burst["plan_assumed"], burst
    config = json.loads((box.home / "jht.config.json").read_text(encoding="utf-8"))
    assert "providers" not in config, "a plan the person did not choose is never written as theirs"


@pytest.mark.parametrize("choice,minutes", [("unknown", 2), (None, 5)])
def test_the_net_leaves_the_assistente_and_the_person_their_time(sender, choice, minutes):
    box = sender
    card(box, choice, minutes)
    assert run(box, "plan-question-check")["action"] != "start"
    assert not ready(box).exists() and told(box) == []


def test_the_net_writes_the_flag_once_so_a_flag_taken_away_stays_away(sender):
    box = sender
    card(box, "unknown", 6)
    run(box, "plan-question-check")
    ready(box).unlink()   # the Assistente takes it back: a field was wrong
    run(box, "plan-question-check")
    assert not ready(box).exists()


def test_a_capitano_already_awake_is_told_to_open_the_run(sender):
    box = sender
    card(box, "unknown", 6)
    ready(box).write_text("2026-01-01T00:00:00Z\n", encoding="utf-8")
    os.utime(ready(box), (1767225600, 1767225600))
    age(box, 120)   # the configuration was written two minutes ago

    out = run(box, "plan-question-check")

    assert out["action"] == "start" and out["count"] == 1, out
    (call,) = box.calls()
    assert call["session"] == "CAPITANO" and "begin-burst" in call["message"]
    assert "plan is declared" not in call["message"] and "smallest plan" in call["message"]


@pytest.mark.parametrize("flag", [True, False])
def test_a_capitano_that_opens_the_run_is_not_told_to_open_it(sender, flag):
    """`begin-burst` runs the same net to write a pick not written yet: it must not type a reminder to the one who runs it."""
    box = sender
    card(box, "unknown", 6)
    age(box, 120)
    if flag:
        ready(box).write_text("2026-01-01T00:00:00Z\n", encoding="utf-8")
        os.utime(ready(box), (1767225600, 1767225600))
    assert run(box, "begin-burst")["phase"] == "burst"
    assert box.calls() == [] and told(box) == []


def test_a_named_plan_is_never_replaced_by_the_smallest(sender):
    box = sender
    card(box, "pro_max", 6)
    out = run(box, "plan-question-check")
    assert out["action"] == "declared" and out["plan"] == "pro-max", out
    assert told(box) == []


def test_the_card_still_comes_back_after_an_hour_once_the_run_is_open(sender):
    box = sender
    card(box, "unknown", 61)
    run_is_open(box)
    assert run(box, "plan-question-check")["action"] == "asked"


# ── the prompts ──────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("lang", LANGS)
def test_the_assistente_starts_the_team_without_waiting_for_the_plan(lang):
    text = (SKILLS / "onboarding-flow" / f"SKILL{SUFFIX[lang]}.md").read_text(encoding="utf-8")
    start = next(line for line in text.splitlines() if "`ready.flag`" in line and "`profile-yaml`" in line and "**" in line
                 and "profile_apply" not in line)
    assert "`PLAN_MISSING`" in start, "the line that says when the team starts says a missing plan does not hold it"
    step = next(line for line in text.splitlines() if line.startswith("4. **") and "ready.flag" in line)
    assert "ask-plan" in step and "`tell_user`" in step and "`ready.flag`" in step


@pytest.mark.parametrize("lang", LANGS)
def test_the_capitano_opens_the_run_when_the_person_does_not_know(lang):
    text = (SKILLS / "first-run-burst" / f"SKILL{SUFFIX[lang]}.md").read_text(encoding="utf-8")
    assert text.count("`plan_assumed`") >= 1, "the skill says the run opens on the smallest plan"
