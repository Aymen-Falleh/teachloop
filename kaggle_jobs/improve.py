"""Kaggle job: look for a training recipe that beats the five-example prompt."""

import importlib
import json
import random
from pathlib import Path

from evaluation.experiment import collect_corrections
from evaluation.improve import run_improvement
from evaluation.judge import as_json_object, needs_judge, score_answers
from evaluation.simulated_user import write_answers
from kaggle_jobs.models import (
    JUDGE,
    STUDENT,
    TEACHER,
    check_memory,
    free_memory,
    load,
    require_gpu,
)
from trainer.expand import write_examples
from trainer.train import RoundConfig

CORRECTIONS = 50
PER_CORRECTION = 10
CONFIG = RoundConfig(max_length=2048)


def main(project: Path, output: Path) -> None:
    require_gpu()
    settings = json.loads((project / "data.json").read_text())
    name, seed = settings["task"], settings["seed"]
    folder = project / "tasks" / name
    task = json.loads((folder / "task.json").read_text(encoding="utf-8"))
    score = importlib.import_module(f"tasks.{name}.scoring").score
    sets = {
        set_name: [
            json.loads(line)
            for line in (folder / f"{file}.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        for set_name, file in (("practice", "heldout"), ("final", "final"))
    }

    examples = importlib.import_module(f"tasks.{name}.simulate").simulate(400, seed)
    if "answer" not in examples[0]:
        teacher, tokenizer = load(TEACHER)
        examples = write_answers(teacher, tokenizer, task, score, examples)
        del teacher
        free_memory()
    model, tokenizer = load(STUDENT)
    corrections, _ = collect_corrections(model, tokenizer, task, score, examples, CORRECTIONS)
    del model
    free_memory()

    teacher, teacher_tokenizer = load(TEACHER)
    as_rows = [
        {"input": p.messages[-1]["content"], "chosen": p.chosen, "rejected": p.rejected}
        for p in corrections
    ]
    expanded = write_examples(teacher, teacher_tokenizer, task, as_rows, PER_CORRECTION)
    del teacher
    free_memory()
    tests = {example["input"].strip() for test in sets.values() for example in test}
    expanded = [example for example in expanded if example["input"] not in tests]
    if not needs_judge(as_rows):
        # JSON tasks are scored without a judge, so every answer has to be JSON.
        expanded = [example for example in expanded if as_json_object(example["chosen"])]
    random.Random(seed).shuffle(expanded)
    (output / "expanded.json").write_text(json.dumps(expanded, ensure_ascii=False))
    print(len(corrections), "corrections,", len(expanded), "teacher examples", flush=True)

    model, tokenizer = load(STUDENT)
    config = RoundConfig(**{**CONFIG.__dict__, "seed": seed})
    model = check_memory(model, tokenizer, config)
    judge = judge_tokenizer = None
    if needs_judge(as_rows):
        judge, judge_tokenizer = load(JUDGE, device=1)

    def is_right(rows: list[dict], answers: list[str]) -> list[bool]:
        scores = score_answers(judge, judge_tokenizer, task, rows, answers)
        return [value > (0.5 if judge else 0.999) for value in scores]

    run_improvement(
        model, tokenizer, task, score, corrections, expanded, sets, is_right, config, output
    )
