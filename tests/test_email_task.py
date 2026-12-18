import json
import re
from pathlib import Path

import pytest

from evaluation.score import gate, score_json
from tasks.email_json.simulate import NAMES, simulate

TASK = Path(__file__).parent.parent / "tasks" / "email_json"
HELDOUT = [json.loads(line) for line in (TASK / "heldout.jsonl").read_text().splitlines()]
KEYS = {"name", "order_id", "request", "date", "urgent"}
REQUESTS = {"refund", "delivery", "cancel", "change", "question"}


def check_answer(email: str, answer: dict) -> None:
    assert answer.keys() == KEYS
    assert answer["request"] in REQUESTS
    assert isinstance(answer["urgent"], bool)
    assert answer["name"] is None or answer["name"] in email
    assert answer["order_id"] is None or answer["order_id"].lower() in email.lower()
    assert answer["date"] is None or re.fullmatch(r"\d{4}-\d\d-\d\d", answer["date"])


def test_heldout_examples_are_consistent():
    assert len(HELDOUT) == 40
    for example in HELDOUT:
        check_answer(example["input"], example["expected"])
        if re.search(r"\b[a-z]{2}-\d{4}\b", example["input"], re.IGNORECASE):
            assert example["expected"]["order_id"]


def test_simulated_examples_are_consistent_and_repeatable():
    examples = simulate(300)
    assert len({e["input"] for e in examples}) == 300
    assert examples == simulate(300)
    for example in examples:
        check_answer(example["input"], json.loads(example["answer"]))


def test_heldout_never_appears_in_training():
    examples = simulate(2000)
    train_orders = {json.loads(e["answer"])["order_id"] for e in examples} - {None}
    heldout_orders = {e["expected"]["order_id"] for e in HELDOUT} - {None}
    assert not train_orders & heldout_orders
    assert not set(NAMES) & {e["expected"]["name"] for e in HELDOUT}
    assert not {e["input"] for e in examples} & {e["input"] for e in HELDOUT}


def test_score_json():
    expected = {"name": "Ana", "urgent": True}
    assert score_json('{"name": "Ana", "urgent": true}', expected)["exact_match"] == 1
    assert score_json('{"name": "Ana", "urgent": 1}', expected)["field_accuracy"] == 0.5
    assert score_json('{"name": "Ana", "urgent": true, "x": 1}', expected)["exact_match"] == 0
    assert score_json('```json\n{"name": "Ana"}\n```', expected)["valid_json"] == 0
    assert score_json("[]", expected)["valid_json"] == 0


def test_missing_key_is_not_the_same_as_null():
    assert score_json("{}", {"name": None})["field_accuracy"] == 0


def test_gate_accepts_only_a_clear_gain():
    assert gate([0.0] * 40, [1.0] * 30 + [0.0] * 10).passed
    assert not gate([0.5] * 40, [0.5] * 40).passed
    assert gate([1.0] * 40, [0.0] * 40).reason.startswith("worse")
    one_lucky_example = [1.0] + [0.0] * 39
    assert not gate([0.0] * 40, one_lucky_example).passed
    with pytest.raises(ValueError):
        gate([1.0], [1.0, 1.0])
