"""Kaggle job: train a version, score it on held-out examples, convert it for llama.cpp."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from evaluation.generate import generate
from evaluation.judge import needs_judge, score_answers
from evaluation.prompts import task_messages
from kaggle_jobs.models import JUDGE, STUDENT, free_memory, load, require_gpu
from trainer.data import Pair
from trainer.train import DriftLimitExceeded, RoundConfig, run_round

# The same build that serves the model on the laptop.
LLAMA_CPP = "b13465"


def train_and_answer(model, tokenizer, data: dict, config: RoundConfig, adapter: Path, log) -> list:
    """Train on the approved pairs, save the adapter, and answer the held-out inputs.

    Prompts are short: the chat leaves out the rules and examples a version has learned.
    """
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
    trained = run_round(model, tokenizer, pairs, config, log)
    trained.save_pretrained(adapter)
    prompts = [task_messages(task, e["input"], with_rules=False) for e in data["heldout"]]
    return generate(trained, tokenizer, prompts, max_new_tokens=512)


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

    model, tokenizer = load(STUDENT)
    try:
        answers = train_and_answer(
            model, tokenizer, data, RoundConfig(), Path("/tmp/adapter"), training_log.append
        )
    except (DriftLimitExceeded, ValueError) as error:
        save({"stopped": str(error)})
        return
    del model
    free_memory()

    heldout = data["heldout"]
    judge, judge_tokenizer = load(JUDGE) if needs_judge(heldout) else (None, None)
    scores = {
        name: score_answers(judge, judge_tokenizer, data["task"], heldout, version_answers)
        for name, version_answers in (
            ("current", [example["current"] for example in heldout]),
            ("candidate", answers),
        )
    }
    target = output / "adapter.gguf"
    convert(Path("/tmp/adapter"), target)
    checksum = hashlib.sha256(target.read_bytes()).hexdigest()
    save(scores | {"answers": answers, "sha256": checksum})
