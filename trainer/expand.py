"""Turn a few corrections into many similar examples with a larger teacher model."""

import json
import re

from evaluation.generate import generate
from evaluation.prompts import task_messages

INPUTS_PROMPT = """Here is a task, one input for it, a wrong answer and the corrected answer.

Task: {instruction}

Input:
{input}

Wrong answer:
{rejected}

Corrected answer:
{chosen}

Write {count} new inputs of the same kind that would test whether someone learned from this \
correction. Vary the names, details, length and tone. Do not copy the input above and do not \
answer the inputs. Reply with a JSON array of {count} strings and nothing else."""

# Sometimes the teacher copies the layout of the prompt, so its "input" holds an answer too.
COPIED_LAYOUT = re.compile(r"^(wrong|corrected) answer:", re.IGNORECASE | re.MULTILINE)


def parse_strings(text: str) -> list[str]:
    """Read a JSON array of strings, ignoring any text around it."""
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end < start:
        return []
    try:
        values = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return []
    return [value.strip() for value in values if isinstance(value, str) and value.strip()]


def write_examples(
    teacher, tokenizer, task: dict, corrections: list[dict], per_correction: int
) -> list[dict]:
    """New inputs, each with the teacher's answer."""
    prompts = [
        [
            {
                "role": "user",
                "content": INPUTS_PROMPT.format(
                    instruction=task["instruction"],
                    count=per_correction,
                    **{key: pair[key] for key in ("input", "chosen", "rejected")},
                ),
            }
        ]
        for pair in corrections
    ]
    replies = generate(teacher, tokenizer, prompts, max_new_tokens=2048, batch_size=4)

    seen = {pair["input"].strip() for pair in corrections}
    inputs, conversations = [], []
    for pair, reply in zip(corrections, replies, strict=True):
        for text in parse_strings(reply)[:per_correction]:
            if text in seen or COPIED_LAYOUT.search(text):
                continue
            seen.add(text)
            system, user = task_messages(task, text, with_rules=True)
            inputs.append(text)
            # The human correction is shown as an example of a good answer.
            conversations.append(
                [
                    system,
                    {"role": "user", "content": pair["input"]},
                    {"role": "assistant", "content": pair["chosen"]},
                    user,
                ]
            )
    if not inputs:
        return []
    answers = generate(teacher, tokenizer, conversations, max_new_tokens=512, batch_size=8)
    return [
        {"input": text, "chosen": answer}
        for text, answer in zip(inputs, answers, strict=True)
        if answer
    ]


def add_student_mistakes(student, tokenizer, task: dict, examples: list[dict]) -> list[dict]:
    """The rejected answer is what the student really says. Right answers are dropped."""
    prompts = [task_messages(task, e["input"], with_rules=True) for e in examples]
    answers = generate(student, tokenizer, prompts, max_new_tokens=512)
    return [
        example | {"rejected": answer}
        for example, answer in zip(examples, answers, strict=True)
        if answer and answer != example["chosen"]
    ]
