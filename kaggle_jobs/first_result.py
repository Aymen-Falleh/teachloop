"""Kaggle job: the first real result, email to JSON. Runs inside the bundled project."""

import json
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from evaluation.experiment import run_experiment
from tasks.email_json.simulate import simulate
from trainer.train import RoundConfig

MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
REVISION = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
COUNTS = [10, 25, 50, 100, 200]


def main(project: Path, output: Path) -> None:
    if not torch.cuda.is_available():
        raise RuntimeError("no GPU: check the accelerator and your Kaggle verification")
    print("GPU:", torch.cuda.get_device_name(0), "| torch", torch.__version__)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION)
    # Full precision fits on a T4 at this size and avoids half-precision training problems.
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, revision=REVISION, torch_dtype=torch.float32
    ).to("cuda")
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
