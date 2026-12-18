"""Kaggle job: does teaching by correction beat the baselines? One run per task."""

import importlib
import json
from pathlib import Path

from evaluation.experiment import run_experiment
from kaggle_jobs.models import STUDENT, check_memory, load, require_gpu
from trainer.train import RoundConfig

COUNTS = [10, 25, 50, 100, 200]


def main(project: Path, output: Path) -> None:
    require_gpu()
    data = project / "data.json"
    settings = json.loads(data.read_text()) if data.exists() else {}
    name, seed = settings.get("task", "email_json"), settings.get("seed", 0)
    folder = project / "tasks" / name
    model, tokenizer = load(STUDENT)
    model = check_memory(model, tokenizer, RoundConfig(kl_limit=float("inf")))
    run_experiment(
        model,
        tokenizer,
        task=json.loads((folder / "task.json").read_text(encoding="utf-8")),
        score=importlib.import_module(f"tasks.{name}.scoring").score,
        examples=importlib.import_module(f"tasks.{name}.simulate").simulate(400, seed),
        heldout=[
            json.loads(line)
            for line in (folder / "heldout.jsonl").read_text(encoding="utf-8").splitlines()
        ],
        counts=COUNTS,
        config=RoundConfig(seed=seed),
        output=output,
        log=lambda entry: print(json.dumps(entry), flush=True),
    )
