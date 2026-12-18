"""The parts of the Kaggle jobs that can run without a GPU."""

import json

import pytest
import torch

from evaluation.judge import judge_answer, score_answers
from kaggle_jobs.teach_round import train_and_answer
from tests.tiny import ByteTokenizer, tiny_model
from trainer import expand
from trainer.train import RoundConfig

TASK = {"title": "Emails", "instruction": "Extract.", "rules": ["Be brief."]}


class FixedJudge:
    """Always gives the same score to each token."""

    device = "cpu"

    def __init__(self, yes: float, no: float):
        self.logits = torch.zeros(1, 1, 258)
        self.logits[0, 0, ord("Y")] = yes
        self.logits[0, 0, ord("N")] = no

    def __call__(self, input_ids):
        return type("Output", (), {"logits": self.logits})


def test_judge_score_is_the_probability_of_yes():
    def score(yes, no):
        return judge_answer(FixedJudge(yes, no), ByteTokenizer(), TASK, "in", "good", "other")

    assert score(5, 0) > 0.99
    assert score(0, 5) < 0.01
    assert score(1, 1) == pytest.approx(0.5)


def test_json_tasks_are_scored_exactly_without_a_judge():
    heldout = [{"input": "a", "chosen": '{"x": 1, "y": 2}'}]
    assert score_answers(None, None, TASK, heldout, ['{"x": 1, "y": 3}']) == [0.5]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('["a", "b"]', ["a", "b"]),
        ('Sure!\n```json\n["a", " ", 3]\n```', ["a"]),
        ("no list here", []),
        ('["cut off', []),
        ("] [", []),
    ],
)
def test_teacher_lists_are_read_safely(text, expected):
    assert expand.parse_strings(text) == expected


def test_teacher_examples_are_new_and_use_student_mistakes(monkeypatch):
    corrections = [{"input": "old", "chosen": "good", "rejected": "bad"}]
    replies = iter([['["old", "new 1", "new 1", "new 2"]'], ["A", "B"], ["A", "wrong"]])
    prompts = []

    def fake_generate(model, tokenizer, conversations, **settings):
        prompts.append(conversations)
        return next(replies)

    monkeypatch.setattr(expand, "generate", fake_generate)
    examples = expand.write_examples(None, None, TASK, corrections, 4)
    assert [e["input"] for e in examples] == ["new 1", "new 2"]
    assert prompts[1][0][-1] == {"role": "user", "content": "new 1"}
    pairs = expand.add_student_mistakes(None, None, TASK, examples)
    assert pairs == [{"input": "new 2", "chosen": "B", "rejected": "wrong"}]


def test_round_trains_saves_and_answers_every_heldout_input(tmp_path):
    pair = {"input": "a", "chosen": "yes", "rejected": "no", "source": "human"}
    data = {"task": TASK, "train": [pair] * 4, "heldout": [pair, pair | {"input": "b"}]}
    log = []
    config = RoundConfig(lora_rank=2, batch_size=2, kl_limit=100)
    answers = train_and_answer(
        tiny_model(), ByteTokenizer(), data, config, tmp_path / "adapter", log.append
    )
    assert len(answers) == 2
    assert {entry["phase"] for entry in log} == {"sft", "dpo"}
    assert json.loads((tmp_path / "adapter" / "adapter_config.json").read_text())["r"] == 2
