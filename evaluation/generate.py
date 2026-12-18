"""Generate answers in batches."""

import torch


def task_messages(task: dict, text: str, with_rules: bool) -> list[dict[str, str]]:
    """The prompt for a task. With rules is the long prompt, without is the short one."""
    system = task["instruction"]
    if with_rules and task["rules"]:
        system += "\n\nRules:\n" + "\n".join(f"- {rule}" for rule in task["rules"])
    return [{"role": "system", "content": system}, {"role": "user", "content": text}]


@torch.no_grad()
def generate(
    model,
    tokenizer,
    conversations: list[list[dict[str, str]]],
    max_new_tokens: int = 160,
    batch_size: int = 16,
) -> list[str]:
    """Greedy answers, so the same model always gives the same result."""
    model.eval()
    pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else 0
    answers = []
    for start in range(0, len(conversations), batch_size):
        prompts = [
            tokenizer(
                tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True),
                add_special_tokens=False,
            )["input_ids"]
            for messages in conversations[start : start + batch_size]
        ]
        width = max(map(len, prompts))
        # Padding goes on the left so every answer starts right after its prompt.
        input_ids = torch.tensor(
            [[pad_id] * (width - len(p)) + p for p in prompts], device=model.device
        )
        mask = torch.tensor(
            [[0] * (width - len(p)) + [1] * len(p) for p in prompts], device=model.device
        )
        output = model.generate(
            input_ids=input_ids,
            attention_mask=mask,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            temperature=None,
            top_p=None,
            top_k=None,
            repetition_penalty=1.0,
            pad_token_id=pad_id,
            eos_token_id=tokenizer.eos_token_id,
        )
        answers += [
            tokenizer.decode(row, skip_special_tokens=True).strip() for row in output[:, width:]
        ]
    return answers
