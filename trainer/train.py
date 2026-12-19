"""One training round: SFT on the chosen answers, then DPO on the pairs.

Only the LoRA adapter is trained. The base model stays frozen.
"""

import math
import random
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import torch
from peft import LoraConfig, get_peft_model

from trainer.data import Pair, collate, encode
from trainer.losses import IGNORE_INDEX, dpo_loss, mean_token_kl, sequence_logprobs


class DriftLimitExceeded(RuntimeError):
    """The policy moved too far from its reference, so the round was stopped."""


@dataclass(frozen=True)
class RoundConfig:
    lora_rank: int = 16
    lora_alpha: int = 32
    sft_epochs: int = 2
    sft_lr: float = 1e-4
    dpo_epochs: int = 1
    dpo_lr: float = 2e-5
    beta: float = 0.1
    batch_size: int = 4
    max_length: int = 1024
    max_grad_norm: float = 1.0
    kl_limit: float = 0.5
    kl_every: int = 10
    kl_probe_size: int = 8
    seed: int = 0


def add_lora(model, config: RoundConfig):
    return get_peft_model(
        model,
        LoraConfig(
            r=config.lora_rank,
            lora_alpha=config.lora_alpha,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
            task_type="CAUSAL_LM",
        ),
    )


def batches(items: list, size: int, rng: random.Random) -> Iterator[list]:
    order = rng.sample(items, len(items))
    for start in range(0, len(order), size):
        yield order[start : start + size]


def answer_logits(model, batch: dict) -> tuple[torch.Tensor, torch.Tensor]:
    """Logits and labels from just before the first answer token to the end.

    Each position has one number per vocabulary word, so keeping the prompt's
    logits as well would waste several gigabytes of GPU memory.
    """
    labels = batch["labels"]
    first_answer = (labels != IGNORE_INDEX).any(0).int().argmax().item()
    keep = labels.shape[1] - first_answer + 1
    logits = model(
        input_ids=batch["input_ids"], attention_mask=batch["attention_mask"], logits_to_keep=keep
    ).logits
    return logits, labels[:, -keep:]


def optimizer_step(model, optimizer, loss: float, max_grad_norm: float) -> None:
    """Apply the gradients that the backward functions below have added up."""
    if not math.isfinite(loss):
        raise RuntimeError(f"loss is {loss}, stopping the round")
    torch.nn.utils.clip_grad_norm_(
        [p for p in model.parameters() if p.requires_grad], max_grad_norm
    )
    optimizer.step()
    optimizer.zero_grad(set_to_none=True)


def new_optimizer(model, lr: float) -> torch.optim.Optimizer:
    return torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=lr)


def answer_logprob(model, example: dict, pad_id: int) -> torch.Tensor:
    batch = collate([example], pad_id, model.device)
    return sequence_logprobs(*answer_logits(model, batch))


# The two functions below work through a group one example or pair at a time and add
# up the gradients. The result is the same as one large batch, but the GPU only has
# to hold one example or pair in memory.


def sft_backward(model, group: list[dict], pad_id: int) -> float:
    """Average loss per answer token."""
    answer_tokens = sum(label != IGNORE_INDEX for e in group for label in e["labels"])
    total = 0.0
    for example in group:
        loss = -answer_logprob(model, example, pad_id).sum() / answer_tokens
        loss.backward()
        total += loss.item()
    return total


def dpo_backward(model, group: list[tuple], pad_id: int, beta: float) -> dict[str, float]:
    """Average loss per pair. Each item is (chosen, rejected, two reference scores)."""
    totals: dict[str, float] = {}
    for chosen, rejected, reference_chosen, reference_rejected in group:
        # One row each way, padded together, so the pair shares a forward pass.
        batch = collate([chosen, rejected], pad_id, model.device)
        logprobs = sequence_logprobs(*answer_logits(model, batch))
        loss, metrics = dpo_loss(
            logprobs[:1], logprobs[1:], reference_chosen, reference_rejected, beta
        )
        (loss / len(group)).backward()
        for name, value in metrics.items():
            totals[name] = totals.get(name, 0.0) + value / len(group)
    return totals


def run_sft(model, examples: list[dict], pad_id: int, config: RoundConfig, log: Callable) -> None:
    """Teach the task by imitating the chosen answers."""
    optimizer, rng, step = new_optimizer(model, config.sft_lr), random.Random(config.seed), 0
    for _ in range(config.sft_epochs):
        for group in batches(examples, config.batch_size, rng):
            loss = sft_backward(model, group, pad_id)
            optimizer_step(model, optimizer, loss, config.max_grad_norm)
            step += 1
            log({"phase": "sft", "step": step, "sft_loss": loss})


def run_dpo(
    model, pairs: list[tuple[dict, dict]], pad_id: int, config: RoundConfig, log: Callable
) -> None:
    """Teach the preference. The reference is the model as SFT left it."""
    # The reference never changes, so compute it once instead of keeping a second model.
    with torch.no_grad():
        items = [
            (
                chosen,
                rejected,
                answer_logprob(model, chosen, pad_id),
                answer_logprob(model, rejected, pad_id),
            )
            for chosen, rejected in pairs
        ]
        probes = [collate([c], pad_id, model.device) for c, _ in pairs[: config.kl_probe_size]]
        probe_references = [answer_logits(model, probe)[0].half().cpu() for probe in probes]

    def drift() -> float:
        with torch.no_grad():
            values = []
            for probe, reference in zip(probes, probe_references, strict=True):
                logits, labels = answer_logits(model, probe)
                values.append(mean_token_kl(logits, reference.to(model.device), labels))
        return torch.stack(values).mean().item()

    def check_drift(step: int) -> None:
        kl = drift()
        log({"phase": "dpo", "step": step, "kl": kl})
        if kl > config.kl_limit:
            raise DriftLimitExceeded(f"KL {kl:.3f} is above the limit {config.kl_limit}")

    optimizer, rng, step = new_optimizer(model, config.dpo_lr), random.Random(config.seed), 0
    for _ in range(config.dpo_epochs):
        for group in batches(items, config.batch_size, rng):
            metrics = dpo_backward(model, group, pad_id, config.beta)
            optimizer_step(model, optimizer, metrics["dpo_loss"], config.max_grad_norm)
            step += 1
            log({"phase": "dpo", "step": step, **metrics})
            if step % config.kl_every == 0:
                check_drift(step)
    check_drift(step)


def encode_pairs(tokenizer, pairs: list[Pair], config: RoundConfig) -> list[tuple[dict, dict]]:
    return [
        (
            encode(tokenizer, pair.messages, pair.chosen, config.max_length),
            encode(tokenizer, pair.messages, pair.rejected, config.max_length),
        )
        for pair in pairs
    ]


def continue_with_dpo(
    model, tokenizer, pairs: list[Pair], config: RoundConfig, log: Callable = print
) -> None:
    """Run DPO on an adapter that is already trained, with new pairs."""
    pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else 0
    model.gradient_checkpointing_enable({"use_reentrant": False})
    model.train()
    try:
        run_dpo(model, encode_pairs(tokenizer, pairs, config), pad_id, config, log)
    finally:
        model.gradient_checkpointing_disable()
        model.eval()


def run_round(model, tokenizer, pairs: list[Pair], config: RoundConfig, log: Callable = print):
    """Train a new adapter on `pairs` and return the model with the adapter attached."""
    if not pairs:
        raise ValueError("a round needs at least one pair")
    random.seed(config.seed)
    torch.manual_seed(config.seed)
    pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else 0
    encoded = encode_pairs(tokenizer, pairs, config)
    model = add_lora(model, config)
    # Recompute inner values during the backward pass instead of storing them all. This
    # only happens in training mode, which changes nothing else: there is no dropout.
    model.gradient_checkpointing_enable({"use_reentrant": False})
    model.train()
    run_sft(model, [chosen for chosen, _ in encoded], pad_id, config, log)
    if config.dpo_epochs:
        run_dpo(model, encoded, pad_id, config, log)
    model.gradient_checkpointing_disable()
    model.eval()
    return model
