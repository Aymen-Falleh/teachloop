"""Kaggle job: what do the teacher's examples and DPO each add, on one app round's data?"""

import importlib
import json
from dataclasses import asdict, replace
from pathlib import Path

from evaluation.experiment import evaluate
from evaluation.prompts import task_messages
from kaggle_jobs.models import STUDENT, load, require_gpu
from trainer.data import Pair
from trainer.train import DriftLimitExceeded, RoundConfig, run_round

SHOTS = 5


def run_ablation(
    model, tokenizer, data: dict, score, heldout: list[dict], config: RoundConfig, output: Path
) -> dict:
    """Train every combination on the same pairs and score it on the same test examples."""
    task = data["task"]
    pairs = [
        Pair(
            task_messages(task, p["input"], with_rules=False),
            p["chosen"],
            p["rejected"],
            p["source"],
        )
        for p in data["train"]
    ]
    corrections = [pair for pair in pairs if pair.source != "teacher"]
    shots = corrections[-SHOTS:]
    results = {
        "counts": {"corrections": len(corrections), "with_teacher": len(pairs)},
        "config": asdict(config),
        "versions": {
            "prompt_rules_and_examples": evaluate(
                model, tokenizer, task, score, heldout, with_rules=True, shots=shots
            )
        },
    }
    for seed in data["seeds"]:
        for source, chosen_pairs in (("corrections", corrections), ("with_teacher", pairs)):
            for method, epochs in (("sft", 0), ("sft_dpo", config.dpo_epochs)):
                name = f"{source}_{method}_seed{seed}"
                log: list[dict] = []
                settings = replace(config, seed=seed, dpo_epochs=epochs)
                try:
                    trained = run_round(model, tokenizer, chosen_pairs, settings, log.append)
                except DriftLimitExceeded as error:
                    results["versions"][name] = {"stopped": str(error), "training_log": log}
                    (output / "results.json").write_text(json.dumps(results, indent=2))
                    raise
                entry = evaluate(trained, tokenizer, task, score, heldout, with_rules=False)
                model = trained.unload()
                results["versions"][name] = entry | {"training_log": log}
                (output / "results.json").write_text(
                    json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
                )
                print(json.dumps({"version": name, **entry["summary"]["main"]}), flush=True)
    return results


def main(project: Path, output: Path) -> None:
    require_gpu()
    data = json.loads((project / "data.json").read_text(encoding="utf-8"))
    folder = project / "tasks" / data["name"]
    lines = (folder / "heldout.jsonl").read_text(encoding="utf-8").splitlines()
    score = importlib.import_module(f"tasks.{data['name']}.scoring").score
    model, tokenizer = load(STUDENT)
    heldout = [json.loads(line) for line in lines]
    run_ablation(model, tokenizer, data, score, heldout, RoundConfig(), output)
