"""Kaggle job: train a version, score it on held-out examples, convert it for llama.cpp."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from evaluation.judge import needs_judge, score_answers
from evaluation.prompts import task_messages
from kaggle_jobs.laptop_model import LLAMA_CPP, answer_all, laptop_command
from kaggle_jobs.models import JUDGE, STUDENT, free_memory, load, require_gpu
from trainer.data import Pair
from trainer.train import RoundConfig, run_round

# The recipe chosen in docs/results: plain SFT, with the prompt the chat also uses.
ROUND = RoundConfig(max_length=2048, dpo_epochs=0)


def train(model, tokenizer, data: dict, config: RoundConfig, adapter: Path, log) -> None:
    """Train on the approved pairs and save the adapter."""
    task = data["task"]
    # A correction shown in the prompt would give its own answer away.
    shown = {example["input"] for example in task["examples"]}
    pairs = [
        Pair(
            task_messages(task, row["input"], with_rules=True),
            row["chosen"],
            row["rejected"],
            row["source"],
        )
        for row in data["train"]
        if row["input"] not in shown
    ]
    run_round(model, tokenizer, pairs, config, log).save_pretrained(adapter)


def convert(adapter: Path, target: Path) -> None:
    source = Path("/tmp/llama.cpp")
    repository = "https://github.com/ggml-org/llama.cpp"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", "--branch", LLAMA_CPP, repository, str(source)],
        check=True,
    )
    subprocess.run(
        [
            sys.executable, str(source / "convert_lora_to_gguf.py"), str(adapter),
            "--base-model-id", STUDENT[0], "--outfile", str(target), "--outtype", "f16",
        ],
        check=True,
    )  # fmt: skip


def main(project: Path, output: Path) -> None:
    require_gpu()
    data = json.loads((project / "data.json").read_text(encoding="utf-8"))
    training_log: list[dict] = []

    def save(result: dict) -> None:
        (output / "result.json").write_text(
            json.dumps(result | {"training_log": training_log}, ensure_ascii=False),
            encoding="utf-8",
        )

    heldout = data["heldout"]
    model, tokenizer = load(STUDENT)
    judge = judge_tokenizer = None
    if needs_judge(heldout):
        judge, judge_tokenizer = load(JUDGE, device=1)

    try:
        train(model, tokenizer, data, ROUND, Path("/tmp/adapter"), training_log.append)
    except ValueError as error:
        save({"stopped": str(error)})
        return
    del model
    free_memory()

    target = output / "adapter.gguf"
    convert(Path("/tmp/adapter"), target)
    prompts = [task_messages(data["task"], e["input"], with_rules=True) for e in heldout]
    answers = answer_all(laptop_command(Path("/tmp/laptop")), target, prompts)

    scores = {
        name: score_answers(judge, judge_tokenizer, data["task"], heldout, version_answers)
        for name, version_answers in (
            ("current", [example["current"] for example in heldout]),
            ("candidate", answers),
        )
    }
    checksum = hashlib.sha256(target.read_bytes()).hexdigest()
    save(scores | {"answers": answers, "sha256": checksum})
