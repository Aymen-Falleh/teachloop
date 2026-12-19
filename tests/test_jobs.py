"""The parts of the Kaggle jobs that can run without a GPU."""

import math
from dataclasses import replace

import pytest
import torch
from peft import get_peft_model_state_dict

from evaluation.judge import judge_answer, score_answers
from evaluation.prompts import task_messages
from kaggle_jobs.ablation import run_ablation
from kaggle_jobs.laptop_model import answer_all
from kaggle_jobs.teach_round import ROUND, train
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


def round_data(teacher: int) -> dict:
    own = [
        {"input": f"c{i}", "chosen": "yes", "rejected": "no", "source": "human"} for i in range(6)
    ]
    extra = [
        {"input": f"t{i}", "chosen": "yes", "rejected": "no", "source": "teacher"}
        for i in range(teacher)
    ]
    shown = [{"input": "c5", "chosen": "yes"}]
    return {"task": TASK | {"examples": shown}, "train": own + extra}


@pytest.mark.parametrize(
    ("teacher", "wrong", "phases"),
    [
        (0, 0, ["sft"]),
        (30, 12, ["sft", "mistakes", "dpo"]),
        (30, 3, ["sft", "mistakes"]),  # too few mistakes to learn from
    ],
)
def test_round_runs_dpo_only_on_mistakes_it_still_makes(teacher, wrong, phases):
    log, asked = [], []

    def find_mistakes(rows, answers):
        asked.extend(row["input"] for row in rows)
        return [i < wrong for i in range(len(rows))]

    config = replace(ROUND, lora_rank=2, batch_size=2, sft_epochs=1, kl_limit=100)
    train(tiny_model(), ByteTokenizer(), round_data(teacher), find_mistakes, config, log.append)
    assert list(dict.fromkeys(entry["phase"] for entry in log)) == phases
    assert len(asked) == round(0.4 * teacher)
    # Five corrections and 60% of the teacher's examples. The sixth is in the prompt.
    steps = sum(entry["phase"] == "sft" for entry in log)
    assert steps == math.ceil((5 + teacher - len(asked)) / 2)


def test_dpo_that_drifts_too_far_is_undone():
    log = []
    config = replace(ROUND, lora_rank=2, batch_size=2, sft_epochs=1, dpo_lr=1e-2, kl_limit=0)
    model = train(
        tiny_model(),
        ByteTokenizer(),
        round_data(30),
        lambda r, a: [True] * len(r),
        config,
        log.append,
    )
    only_sft = train(
        tiny_model(), ByteTokenizer(), round_data(30), lambda r, a: [False] * len(r), config, print
    )
    assert "above the limit" in log[-1]["undone"]
    for name, weights in get_peft_model_state_dict(model).items():
        assert torch.equal(weights, get_peft_model_state_dict(only_sft)[name])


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
