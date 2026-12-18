import json
from pathlib import Path

import pytest
import torch

from evaluation.experiment import collect_corrections, run_experiment
from evaluation.generate import generate
from evaluation.prompts import task_messages
from tasks.email_json.scoring import score
from tasks.email_json.simulate import simulate
from tests.tiny import ByteTokenizer, tiny_model
from trainer.train import DriftLimitExceeded, RoundConfig

TASK_DIR = Path(__file__).parent.parent / "tasks" / "email_json"
TASK = json.loads((TASK_DIR / "task.json").read_text())
HELDOUT = [json.loads(line) for line in (TASK_DIR / "heldout.jsonl").read_text().splitlines()]


def test_rules_are_only_in_the_long_prompt():
    short = task_messages(TASK, "hi", with_rules=False)[0]["content"]
    long = task_messages(TASK, "hi", with_rules=True)[0]["content"]
    assert short == TASK["instruction"]
    assert all(rule in long for rule in TASK["rules"])


def test_batching_does_not_change_answers():
    model, tokenizer = tiny_model(), ByteTokenizer()
    prompts = [[{"role": "user", "content": text}] for text in ("a", "a much longer message")]
    together = generate(model, tokenizer, prompts, max_new_tokens=8)
    alone = [generate(model, tokenizer, [p], max_new_tokens=8)[0] for p in prompts]
    assert together == alone


def test_corrections_use_the_models_own_mistakes():
    model, tokenizer = tiny_model(), ByteTokenizer()
    examples = simulate(4)
    pairs, read = collect_corrections(model, tokenizer, TASK, score, examples, limit=3)
    assert len(pairs) == read == 3
    expected = generate(model, tokenizer, [pairs[0].messages], max_new_tokens=256)[0]
    assert pairs[0].rejected == expected
    assert pairs[0].chosen == examples[0]["answer"]
    assert {pair.source for pair in pairs} == {"simulated"}


def run(tmp_path, model, **settings):
    config = RoundConfig(lora_rank=2, batch_size=2, kl_limit=100).__dict__ | settings
    return run_experiment(
        model, ByteTokenizer(), TASK, score, simulate(6), HELDOUT[:3], [2, 4],
        RoundConfig(**config), tmp_path, lambda entry: None,
    )  # fmt: skip


def test_experiment_compares_every_version_and_saves_it(tmp_path):
    model = tiny_model()
    before = {name: p.detach().clone() for name, p in model.named_parameters()}
    results = run(tmp_path, model)
    assert set(results["versions"]) == {
        "base", "base_with_rules", "base_with_examples", "sft_2", "sft_dpo_2", "sft_4", "sft_dpo_4",
    }  # fmt: skip
    assert json.loads((tmp_path / "results.json").read_text()) == results
    assert len((tmp_path / "pairs.jsonl").read_text().splitlines()) == 4
    for name in ("sft_2", "sft_dpo_4"):
        assert (tmp_path / "adapters" / name / "adapter_model.safetensors").exists()
    # Each version must start from the same untouched base model.
    after = dict(model.named_parameters())
    assert all(torch.equal(after[name], p) for name, p in before.items())


def test_experiment_records_a_drift_stop(tmp_path):
    with pytest.raises(DriftLimitExceeded):
        run(tmp_path, tiny_model(), kl_limit=1e-9, kl_every=1, dpo_lr=1e-2)
    saved = json.loads((tmp_path / "results.json").read_text())
    assert "above the limit" in saved["versions"]["sft_dpo_2"]["stopped"]
