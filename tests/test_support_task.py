import json
import re
from pathlib import Path

import pytest

from tasks.support_replies.scoring import score
from tasks.support_replies.simulate import NAMES, simulate

TASK = Path(__file__).parent.parent / "tasks" / "support_replies"
HELDOUT = [json.loads(line) for line in (TASK / "heldout.jsonl").read_text().splitlines()]
GOOD = "Hi Ana,\n\nThe team will check. What is your order number?\n\nThe Alder & Pine team"
EXPECTED = {"name": "Ana", "ask_order": True}


def test_every_simulated_reply_follows_the_rules():
    examples = simulate(400)
    assert len(examples) == 400
    for example in examples:
        result = score(example["answer"], example["expected"])
        assert result["correct"] == 1, (example, result)


def test_heldout_messages_are_consistent_and_separate():
    assert len(HELDOUT) == 30
    for example in HELDOUT:
        name = example["expected"]["name"]
        assert name is None or name in example["input"]
        if re.search(r"\d{5}", example["input"]):
            assert not example["expected"]["ask_order"]
    assert not {e["expected"]["name"] for e in HELDOUT} - {None} & set(NAMES)
    assert not {e["input"] for e in HELDOUT} & {e["input"] for e in simulate(1000)}


@pytest.mark.parametrize(
    ("check", "answer"),
    [
        ("greeting", GOOD.replace("Hi Ana", "Dear Ana")),
        ("greeting", GOOD.replace("Hi Ana", "Hi Anabel")),
        ("length", GOOD.replace("check.", "check " + "very " * 60)),
        ("no_exclamation", GOOD.replace("check.", "check!")),
        ("apology", GOOD.replace("The team", "Sorry. We apologise. The team")),
        ("apology", GOOD.replace("The team", "We are sorry for the inconvenience. The team")),
        ("no_promise", GOOD.replace("The team will check", "We'll refund you")),
        ("no_promise", GOOD.replace("The team will check", "It will arrive by Friday")),
        ("order_number", GOOD.replace("What is your order number?", "")),
        ("sign_off", GOOD.replace("The Alder & Pine team", "Best regards")),
    ],
)
def test_each_rule_is_checked_on_its_own(check, answer):
    assert score(GOOD, EXPECTED)["correct"] == 1
    result = score(answer, EXPECTED)
    failed = [k for k, v in result.items() if v == 0 and k != "correct"]
    assert failed == [check]


def test_asking_for_a_number_the_customer_gave_is_wrong():
    assert score(GOOD, EXPECTED | {"ask_order": False})["order_number"] == 0


def test_empty_reply_scores_zero():
    assert score("", EXPECTED)["main"] == 0
