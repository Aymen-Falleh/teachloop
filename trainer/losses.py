"""The DPO loss and the KL drift measure, written out by hand.

Shapes: B = batch, T = tokens, V = vocabulary size.
`docs/learn/dpo.md` explains the maths in plain words.
"""

import torch
import torch.nn.functional as F

IGNORE_INDEX = -100


def sequence_logprobs(logits: torch.Tensor, labels: torch.Tensor) -> torch.Tensor:
    """Log-probability of each answer: the sum over its tokens. Returns (B,).

    `labels` equals the input ids, with prompt and padding set to IGNORE_INDEX,
    so only answer tokens count.
    """
    # The logits at position t predict token t + 1.
    logits, targets = logits[:, :-1], labels[:, 1:]
    mask = targets != IGNORE_INDEX
    safe_targets = targets.masked_fill(~mask, 0)
    logprobs = F.log_softmax(logits.float(), dim=-1)
    token_logprobs = logprobs.gather(-1, safe_targets.unsqueeze(-1)).squeeze(-1)
    return (token_logprobs * mask).sum(-1)


def dpo_loss(
    policy_chosen: torch.Tensor,
    policy_rejected: torch.Tensor,
    reference_chosen: torch.Tensor,
    reference_rejected: torch.Tensor,
    beta: float = 0.1,
) -> tuple[torch.Tensor, dict[str, float]]:
    """DPO loss from four (B,) tensors of answer log-probabilities.

    The margin is how much more the policy prefers the chosen answer than the
    frozen reference model does. The loss is low when that margin is large.
    """
    policy_gap = policy_chosen - policy_rejected
    reference_gap = reference_chosen - reference_rejected
    margin = policy_gap - reference_gap
    loss = -F.logsigmoid(beta * margin).mean()
    metrics = {
        "dpo_loss": loss.item(),
        "margin": margin.mean().item(),
        "preference_accuracy": (margin > 0).float().mean().item(),
    }
    return loss, metrics


def mean_token_kl(
    policy_logits: torch.Tensor, reference_logits: torch.Tensor, labels: torch.Tensor
) -> torch.Tensor:
    """Average KL(policy || reference) per answer token, as a scalar.

    Zero means the policy still behaves exactly like the reference model.
    """
    mask = labels[:, 1:] != IGNORE_INDEX
    policy = F.log_softmax(policy_logits[:, :-1].float(), dim=-1)
    reference = F.log_softmax(reference_logits[:, :-1].float(), dim=-1)
    kl = (policy.exp() * (policy - reference)).sum(-1)
    return (kl * mask).sum() / mask.sum().clamp(min=1)
