"""Turn preference pairs into padded token batches."""

import json
from dataclasses import dataclass
from pathlib import Path

import torch

from trainer.losses import IGNORE_INDEX


@dataclass(frozen=True)
class Pair:
    """One piece of feedback: for this conversation, `chosen` beats `rejected`."""

    messages: list[dict[str, str]]
    chosen: str
    rejected: str
    source: str  # "human", "simulated" or "teacher"


def load_pairs(path: Path) -> list[Pair]:
    with path.open(encoding="utf-8") as file:
        return [Pair(**json.loads(line)) for line in file if line.strip()]


def encode(tokenizer, messages: list[dict[str, str]], answer: str, max_length: int) -> dict:
    """Tokenize prompt + answer. Labels hide the prompt so only the answer is trained."""
    prompt_text = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    prompt_ids = tokenizer(prompt_text, add_special_tokens=False)["input_ids"]
    # The end token teaches the model when to stop.
    answer_ids = tokenizer(answer, add_special_tokens=False)["input_ids"]
    answer_ids = answer_ids + [tokenizer.eos_token_id]
    if len(prompt_ids) + len(answer_ids) > max_length:
        # Cutting an answer short would teach the model to write incomplete answers.
        raise ValueError(
            f"example has {len(prompt_ids) + len(answer_ids)} tokens, limit is {max_length}"
        )
    return {
        "input_ids": prompt_ids + answer_ids,
        "labels": [IGNORE_INDEX] * len(prompt_ids) + answer_ids,
    }


def collate(examples: list[dict], pad_id: int, device: str | torch.device) -> dict:
    """Pad on the right so every row has the same length."""
    width = max(len(example["input_ids"]) for example in examples)

    def pad(key: str, value: int) -> torch.Tensor:
        rows = [e[key] + [value] * (width - len(e[key])) for e in examples]
        return torch.tensor(rows, device=device)

    lengths = torch.tensor([len(e["input_ids"]) for e in examples], device=device)
    positions = torch.arange(width, device=device).unsqueeze(0)
    return {
        "input_ids": pad("input_ids", pad_id),
        "labels": pad("labels", IGNORE_INDEX),
        "attention_mask": (positions < lengths.unsqueeze(1)).long(),
    }
