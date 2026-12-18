"""Kaggle job: the first real result, email to JSON. Runs inside the bundled project."""

import json
from pathlib import Path

from evaluation.experiment import run_experiment
from kaggle_jobs.models import STUDENT, load, require_gpu
from tasks.email_json.simulate import simulate
from trainer.train import RoundConfig

COUNTS = [10, 25, 50, 100, 200]


def main(project: Path, output: Path) -> None:
    require_gpu()
    model, tokenizer = load(STUDENT)
    folder = project / "tasks" / "email_json"
    run_experiment(
        model,
        tokenizer,
        task=json.loads((folder / "task.json").read_text(encoding="utf-8")),
        examples=simulate(400),
        heldout=[
            json.loads(line)
            for line in (folder / "heldout.jsonl").read_text(encoding="utf-8").splitlines()
        ],
        counts=COUNTS,
        config=RoundConfig(),
        output=output,
        log=lambda entry: print(json.dumps(entry), flush=True),
    )
