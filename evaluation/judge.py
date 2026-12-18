"""Score free-text answers with a judge model, and JSON answers exactly."""

import json

import torch

from evaluation.score import score_json

JUDGE_PROMPT = """You check whether an assistant did a task the way its user wants.

Task: {instruction}
{rules}
Input:
{input}

Answer the user approved:
{reference}

Answer to check:
{answer}

Is the answer to check as good as the approved one? It may be worded differently, but it must \
follow every rule, have the same meaning and use the same format. Reply with Yes or No only."""


def as_json_object(text: str) -> dict | None:
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) and value else None


@torch.no_grad()
def judge_answer(judge, tokenizer, task: dict, input: str, reference: str, answer: str) -> float:
    """How likely the judge is to say Yes, from 0 to 1.

    Reading the probability is steadier than asking for a grade: the same
    answer always gets the same score.
    """
    if answer.strip() == reference.strip():
        return 1.0
    rules = "".join(f"- {rule}\n" for rule in task["rules"])
    content = JUDGE_PROMPT.format(
        instruction=task["instruction"],
        rules=f"Rules:\n{rules}" if rules else "",
        input=input,
        reference=reference,
        answer=answer,
    )
    text = tokenizer.apply_chat_template(
        [{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True
    )
    ids = tokenizer(text, add_special_tokens=False)["input_ids"]
    logits = judge(input_ids=torch.tensor([ids], device=judge.device)).logits[0, -1].float()
    yes, no = (tokenizer(word, add_special_tokens=False)["input_ids"][0] for word in ("Yes", "No"))
    return torch.softmax(logits[[yes, no]], dim=0)[0].item()


def needs_judge(heldout: list[dict]) -> bool:
    return not all(as_json_object(example["chosen"]) for example in heldout)


def score_answers(judge, tokenizer, task: dict, heldout: list[dict], answers: list[str]) -> list:
    """One score from 0 to 1 per held-out example."""
    if not needs_judge(heldout):
        return [
            score_json(answer, as_json_object(example["chosen"]))["field_accuracy"]
            for example, answer in zip(heldout, answers, strict=True)
        ]
    return [
        judge_answer(judge, tokenizer, task, example["input"], example["chosen"], answer)
        for example, answer in zip(heldout, answers, strict=True)
    ]
