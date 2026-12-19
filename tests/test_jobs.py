"""The parts of the Kaggle jobs that can run without a GPU."""

import json
from dataclasses import replace

import pytest
import torch

from evaluation.judge import judge_answer, score_answers
from evaluation.prompts import task_messages
from kaggle_jobs import teach_round
from kaggle_jobs.ablation import run_ablation
from kaggle_jobs.laptop_model import answer_all
from tasks.email_json.scoring import score as email_score
from tests.test_serving import fake_command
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
    leaked = "new 3\n\nWrong answer:\nbad\n\nCorrected answer:\ngood"
    first = json.dumps(["old", "new 1", "new 1", leaked, "new 2"])
    replies = iter([[first], ["A", "B"], ["A", "wrong"]])
    prompts = []

    def fake_generate(model, tokenizer, conversations, **settings):
        prompts.append(conversations)
        return next(replies)

    monkeypatch.setattr(expand, "generate", fake_generate)
    examples = expand.write_examples(None, None, TASK, corrections, 5)
    assert [e["input"] for e in examples] == ["new 1", "new 2"]
    assert prompts[1][0][-1] == {"role": "user", "content": "new 1"}
    pairs = expand.add_student_mistakes(None, None, TASK, examples)
    assert pairs == [{"input": "new 2", "chosen": "B", "rejected": "wrong"}]


def test_round_trains_on_the_chat_prompt_but_not_on_corrections_shown_in_it(tmp_path, monkeypatch):
    trained = []
    run = teach_round.run_round

    def spy(model, tokenizer, pairs, config, log):
        trained.extend(pairs)
        return run(model, tokenizer, pairs, config, log)

    monkeypatch.setattr(teach_round, "run_round", spy)
    task = TASK | {"examples": [{"input": "shown", "chosen": "yes"}]}
    rows = [
        {"input": text, "chosen": "yes", "rejected": "no", "source": source}
        for text, source in (("shown", "human"), ("own", "human"), ("extra", "teacher"))
    ]
    log = []
    config = replace(teach_round.ROUND, lora_rank=2, batch_size=2, sft_epochs=1)
    data = {"task": task, "train": rows}
    teach_round.train(tiny_model(), ByteTokenizer(), data, config, tmp_path, log.append)
    assert [pair.messages for pair in trained] == [
        task_messages(task, text, with_rules=True) for text in ("own", "extra")
    ]
    assert {entry["phase"] for entry in log} == {"sft"}
    assert (tmp_path / "adapter_model.safetensors").is_file()


async def test_heldout_answers_come_from_the_served_model(tmp_path):
    # Runs inside an event loop, as it does on Kaggle.
    adapter = tmp_path / "adapter.gguf"
    adapter.write_bytes(b"weights")
    prompts = [task_messages(TASK, text, with_rules=False) for text in ("a", "b")]
    assert answer_all(fake_command(), adapter, prompts) == ["v1 rules=0 a", "v1 rules=0 b"]


def test_ablation_trains_every_combination_on_the_right_pairs(tmp_path):
    pair = {"input": "a", "chosen": '{"x": 1}', "rejected": "no", "source": "human"}
    data = {
        "task": TASK,
        "train": [pair] * 2 + [pair | {"source": "teacher"}] * 4,
        "seeds": [0],
    }
    config = RoundConfig(lora_rank=2, batch_size=2, sft_epochs=1, kl_limit=100)
    heldout = [{"input": "b", "expected": {"x": 1}}]
    results = run_ablation(
        tiny_model(), ByteTokenizer(), data, email_score, heldout, config, tmp_path
    )
    assert results["counts"] == {"corrections": 2, "with_teacher": 6}
    steps = {
        name: [entry["phase"] for entry in version["training_log"] if "kl" not in entry]
        for name, version in results["versions"].items()
        if "training_log" in version
    }
    assert steps == {
        "corrections_sft_seed0": ["sft"],
        "corrections_sft_dpo_seed0": ["sft", "dpo"],
        "with_teacher_sft_seed0": ["sft"] * 3,
        "with_teacher_sft_dpo_seed0": ["sft"] * 3 + ["dpo"] * 3,
    }
