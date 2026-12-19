import json

import torch

from evaluation.improve import DPO_SETTINGS, run_improvement
from tasks.email_json.scoring import score
from tests.tiny import ByteTokenizer, tiny_model
from trainer.data import Pair
from trainer.train import RoundConfig

TASK = {"name": "t", "instruction": "Do it.", "rules": ["Be brief."]}


def test_every_recipe_starts_from_the_same_model_and_uses_the_right_data(tmp_path):
    model = tiny_model()
    before = {name: p.detach().clone() for name, p in model.named_parameters()}
    corrections = [
        Pair([{"role": "user", "content": f"c{i}"}], f"yes {i}", "no", "simulated")
        for i in range(8)
    ]
    expanded = [{"input": f"e{i}", "chosen": f"good {i}"} for i in range(30)]
    asked = []

    def is_right(rows, answers):
        asked.append([row["input"] for row in rows])
        return [i < 2 for i in range(len(rows))]

    sets = {name: [{"input": name, "expected": {"x": 1}}] for name in ("practice", "final")}
    config = RoundConfig(lora_rank=2, batch_size=4, sft_epochs=1, kl_limit=100)
    results = run_improvement(
        model, ByteTokenizer(), TASK, score, corrections, expanded, sets, is_right, config, tmp_path
    )
    names = {f"{m}_{r}" for m in ("short", "long") for r in ("sft", *DPO_SETTINGS)}
    assert results["practice"].keys() == results["final"].keys() == names | {"prompt"}
    assert json.loads((tmp_path / "final.json").read_text()).keys() == results["final"].keys()
    # DPO only sees examples that SFT was not trained on.
    assert asked == [[f"e{i}" for i in range(18, 30)]] * 2
    log = results["practice"]["long_dpo_gentle"]["training_log"]
    assert log[0] == {"mistakes": 10}
    assert next(entry for entry in log if "margin" in entry)["margin"] == 0
    after = dict(model.named_parameters())
    assert all(torch.equal(after[name], p) for name, p in before.items())
