"""Kaggle job: the teacher writes examples similar to the user's corrections."""

import json
from pathlib import Path

from kaggle_jobs.models import STUDENT, TEACHER, free_memory, load, require_gpu
from trainer.expand import add_student_mistakes, write_examples


def main(project: Path, output: Path) -> None:
    require_gpu()
    data = json.loads((project / "data.json").read_text(encoding="utf-8"))
    teacher, tokenizer = load(TEACHER)
    examples = write_examples(
        teacher, tokenizer, data["task"], data["corrections"], data["per_correction"]
    )
    del teacher
    free_memory()
    student, tokenizer = load(STUDENT)
    pairs = add_student_mistakes(student, tokenizer, data["task"], examples) if examples else []
    print(f"{len(examples)} examples written, {len(pairs)} show a student mistake", flush=True)
    (output / "result.json").write_text(
        json.dumps({"pairs": pairs}, ensure_ascii=False), encoding="utf-8"
    )
