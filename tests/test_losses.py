import math

import pytest
import torch
import torch.nn.functional as F

from trainer.losses import IGNORE_INDEX, dpo_loss, mean_token_kl, sequence_logprobs


def test_sequence_logprobs_counts_only_answer_tokens():
    torch.manual_seed(0)
    logits = torch.randn(1, 4, 5)
    labels = torch.tensor([[IGNORE_INDEX, IGNORE_INDEX, 3, 1]])
    logprobs = F.log_softmax(logits, dim=-1)
    expected = logprobs[0, 1, 3] + logprobs[0, 2, 1]
    assert sequence_logprobs(logits, labels).item() == pytest.approx(expected.item(), abs=1e-5)


def test_dpo_loss_is_log_two_when_policy_equals_reference():
    chosen, rejected = torch.tensor([-3.0, -8.0]), torch.tensor([-5.0, -2.0])
    loss, metrics = dpo_loss(chosen, rejected, chosen, rejected)
    assert loss.item() == pytest.approx(math.log(2))
    assert metrics["margin"] == 0


def test_dpo_loss_falls_when_policy_learns_the_preference():
    reference = torch.tensor([-5.0])
    better, _ = dpo_loss(torch.tensor([-3.0]), torch.tensor([-7.0]), reference, reference)
    worse, _ = dpo_loss(torch.tensor([-7.0]), torch.tensor([-3.0]), reference, reference)
    assert better < math.log(2) < worse


def test_dpo_gradient_raises_chosen_and_lowers_rejected():
    chosen = torch.tensor([-4.0], requires_grad=True)
    rejected = torch.tensor([-4.0], requires_grad=True)
    reference = torch.tensor([-4.0])
    loss, _ = dpo_loss(chosen, rejected, reference, reference)
    loss.backward()
    # Gradient descent moves against the gradient.
    assert chosen.grad.item() < 0 < rejected.grad.item()


def test_kl_is_zero_for_identical_models_and_positive_otherwise():
    torch.manual_seed(0)
    policy, reference = torch.randn(2, 4, 6), torch.randn(2, 4, 6)
    labels = torch.tensor([[IGNORE_INDEX, 1, 2, 3], [IGNORE_INDEX, IGNORE_INDEX, 4, 5]])
    assert mean_token_kl(policy, policy, labels).item() == pytest.approx(0, abs=1e-6)
    assert mean_token_kl(policy, reference, labels).item() > 0


def test_kl_matches_pytorch():
    torch.manual_seed(1)
    policy, reference = torch.randn(1, 3, 6), torch.randn(1, 3, 6)
    labels = torch.tensor([[IGNORE_INDEX, 1, 2]])
    expected = F.kl_div(
        F.log_softmax(reference[:, :-1], -1),
        F.log_softmax(policy[:, :-1], -1),
        log_target=True,
        reduction="sum",
    )
    assert mean_token_kl(policy, reference, labels).item() == pytest.approx(
        expected.item() / 2, abs=1e-5
    )
