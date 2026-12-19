"""Kaggle job: train a version, score it on held-out examples, convert it for llama.cpp."""

import hashlib
import json
import random
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from peft import get_peft_model_state_dict, set_peft_model_state_dict

from evaluation.generate import generate
from evaluation.judge import as_json_object, needs_judge, score_answers
from evaluation.prompts import task_messages
from kaggle_jobs.laptop_model import LLAMA_CPP, answer_all, laptop_command
from kaggle_jobs.models import JUDGE, STUDENT, free_memory, load, require_gpu
from trainer.data import Pair
from trainer.train import DriftLimitExceeded, RoundConfig, continue_with_dpo, run_round

# The recipe chosen in docs/results: SFT, then gentle DPO on mistakes the model still makes.
ROUND = RoundConfig(max_length=2048, dpo_epochs=1, dpo_lr=5e-6, beta=0.3)
# Teacher examples kept away from SFT, so the mistakes on them are real ones.
UNSEEN = 0.4
MIN_MISTAKES = 8


def train(model, tokenizer, data: dict, find_mistakes, config: RoundConfig, log):
    """Train on the approved examples and return the model with its adapter.

    `find_mistakes(rows, answers)` says for each answer whether it is wrong.
    """
    task = data["task"]
    shown = {example["input"] for example in task["examples"]}

    def pair(row: dict, rejected: str) -> Pair:
        prompt = task_messages(task, row["input"], with_rules=True)
        return Pair(prompt, row["chosen"], rejected, row["source"])

    teacher = [row for row in data["train"] if row["source"] == "teacher"]
    random.Random(config.seed).shuffle(teacher)
    cut = len(teacher) - round(UNSEEN * len(teacher))
    # A correction shown in the prompt would give its own answer away.
    own = [r for r in data["train"] if r["source"] != "teacher" and r["input"] not in shown]
    teaching = [pair(row, row["rejected"]) for row in own + teacher[:cut]]
    model = run_round(model, tokenizer, teaching, replace(config, dpo_epochs=0), log)

    unseen = teacher[cut:]
    if not unseen:
        return model
    answers = generate(model, tokenizer, [pair(row, "").messages for row in unseen], 512)
    wrong = find_mistakes(unseen, answers)
    mistakes = [
        pair(row, answer)
        for row, answer, is_wrong in zip(unseen, answers, wrong, strict=True)
        if is_wrong and answer and answer != row["chosen"]
    ]
    log({"phase": "mistakes", "unseen": len(unseen), "mistakes": len(mistakes)})
    if len(mistakes) >= MIN_MISTAKES:
        after_sft = {k: v.clone() for k, v in get_peft_model_state_dict(model).items()}
        try:
            continue_with_dpo(model, tokenizer, mistakes, config, log)
        except DriftLimitExceeded as error:
            log({"phase": "dpo", "undone": str(error)})
            set_peft_model_state_dict(model, after_sft)
    return model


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

    def find_mistakes(rows: list[dict], answers: list[str]) -> list[bool]:
        if judge is None:
            return [
                as_json_object(answer) != as_json_object(row["chosen"])
                for row, answer in zip(rows, answers, strict=True)
            ]
        scores = score_answers(judge, judge_tokenizer, data["task"], rows, answers)
        return [score <= 0.5 for score in scores]

    try:
        model = train(model, tokenizer, data, find_mistakes, ROUND, training_log.append)
    except ValueError as error:
        save({"stopped": str(error)})
        return
    model.save_pretrained("/tmp/adapter")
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
