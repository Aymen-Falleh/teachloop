"""A larger model plays the user for tasks whose answers templates cannot write."""

from collections.abc import Callable

from evaluation.generate import generate
from evaluation.prompts import task_messages


def write_answers(
    teacher, tokenizer, task: dict, score: Callable[[str, dict], dict], examples: list[dict]
) -> list[dict]:
    """Keep only the answers that pass every check, as a careful user would."""
    prompts = [task_messages(task, e["input"], with_rules=True) for e in examples]
    answers = generate(teacher, tokenizer, prompts, max_new_tokens=256, batch_size=8)
    return [
        example | {"answer": answer}
        for example, answer in zip(examples, answers, strict=True)
        if score(answer, example["expected"])["correct"]
    ]
