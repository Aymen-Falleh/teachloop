"""Round tests on a tiny random model."""

import pytest
import torch

from tests.tiny import ByteTokenizer, tiny_model
from trainer.data import Pair, collate, encode
from trainer.losses import IGNORE_INDEX, dpo_loss, mean_token_kl, sequence_logprobs
from trainer.train import (
    DriftLimitExceeded,
    RoundConfig,
    add_lora,
    answer_logits,
    dpo_backward,
    run_round,
    sft_backward,
)

PAIRS = [
    Pair([{"role": "user", "content": f"say {i}"}], chosen="yes", rejected="no", source="simulated")
    for i in range(8)
]
FAST = RoundConfig(
    lora_rank=4, sft_epochs=1, sft_lr=1e-3, dpo_epochs=10, dpo_lr=1e-2, kl_limit=100, kl_every=5
)


def test_encode_hides_the_prompt_and_ends_with_eos():
    example = encode(ByteTokenizer(), PAIRS[0].messages, "yes", 100)
    answer = [label for label in example["labels"] if label != IGNORE_INDEX]
    assert answer == [*b"yes", ByteTokenizer.eos_token_id]


def test_encode_refuses_to_cut_an_answer():
    with pytest.raises(ValueError, match="limit is 10"):
        encode(ByteTokenizer(), PAIRS[0].messages, "yes", 10)


def test_collate_masks_padding():
    batch = collate(
        [{"input_ids": [1, 2, 3], "labels": [-100, 2, 3]}, {"input_ids": [4], "labels": [4]}],
        pad_id=0,
        device="cpu",
    )
    assert batch["attention_mask"].tolist() == [[1, 1, 1], [1, 0, 0]]
    assert batch["labels"][1].tolist() == [4, IGNORE_INDEX, IGNORE_INDEX]


def test_leaving_out_prompt_logits_changes_no_result():
    tokenizer, model = ByteTokenizer(), tiny_model().eval()
    texts = [("a", "short"), ("a much longer message", "a longer answer")]
    rows = [encode(tokenizer, [{"role": "user", "content": t}], a, 200) for t, a in texts]
    batch = collate(rows, tokenizer.pad_token_id, "cpu")
    with torch.no_grad():
        full = model(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"]).logits
        logits, labels = answer_logits(model, batch)
    assert logits.shape[1] < full.shape[1]
    torch.testing.assert_close(
        sequence_logprobs(logits, labels), sequence_logprobs(full, batch["labels"])
    )
    other, other_full = logits.flip(-1), full.flip(-1)
    torch.testing.assert_close(
        mean_token_kl(logits, other, labels), mean_token_kl(full, other_full, batch["labels"])
    )


def test_one_at_a_time_gives_the_same_gradients_as_one_batch():
    tokenizer = ByteTokenizer()
    torch.manual_seed(0)
    model = add_lora(tiny_model(), FAST)
    for name, parameter in model.named_parameters():
        if "lora_B" in name:  # zero at the start, which would hide differences
            torch.nn.init.normal_(parameter, std=0.02)
    model.gradient_checkpointing_enable({"use_reentrant": False})
    model.train()
    prompt = [{"role": "user", "content": "hi"}]
    chosen, rejected = (
        [encode(tokenizer, prompt, text, 100) for text in texts]
        for texts in (["yes", "a longer answer"], ["certainly not", "no"])
    )
    pad_id = tokenizer.pad_token_id

    def gradients():
        found = {n: p.grad.clone() for n, p in model.named_parameters() if p.requires_grad}
        model.zero_grad()
        return found

    def batch_logprobs(rows):
        batch = collate(rows, pad_id, "cpu")
        output = model(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"])
        return sequence_logprobs(output.logits, batch["labels"])

    tokens = sum(label != IGNORE_INDEX for row in chosen for label in row["labels"])
    expected = -batch_logprobs(chosen).sum() / tokens
    expected.backward()
    expected_gradients = gradients()
    assert sft_backward(model, chosen, pad_id) == pytest.approx(expected.item(), abs=1e-5)
    torch.testing.assert_close(gradients(), expected_gradients, atol=1e-5, rtol=1e-3)

    references = [torch.tensor([-9.0]), torch.tensor([-20.0])]
    expected, metrics = dpo_loss(
        batch_logprobs(chosen),
        batch_logprobs(rejected),
        torch.cat(references),
        torch.cat(references),
    )
    expected.backward()
    expected_gradients = gradients()
    group = list(zip(chosen, rejected, references, references, strict=True))
    assert dpo_backward(model, group, pad_id, beta=0.1) == pytest.approx(metrics, abs=1e-5)
    torch.testing.assert_close(gradients(), expected_gradients, atol=1e-5, rtol=1e-3)


def test_round_learns_the_preference_and_only_trains_lora():
    logs = []
    model = tiny_model()
    base_before = {name: p.detach().clone() for name, p in model.named_parameters()}
    trained = run_round(model, ByteTokenizer(), PAIRS, FAST, logs.append)

    dpo = [entry for entry in logs if "dpo_loss" in entry]
    assert dpo[-1]["dpo_loss"] < dpo[0]["dpo_loss"]
    assert dpo[-1]["preference_accuracy"] == 1
    assert dpo[0]["margin"] == pytest.approx(0, abs=1e-3)

    trainable = [name for name, p in trained.named_parameters() if p.requires_grad]
    assert trainable and all("lora_" in name for name in trainable)
    after = {
        name.removeprefix("base_model.model.").replace(".base_layer", ""): p
        for name, p in trained.named_parameters()
        if "lora_" not in name
    }
    assert after.keys() == base_before.keys()
    assert all(torch.equal(after[name], before) for name, before in base_before.items())


def test_round_stops_when_drift_passes_the_limit():
    config = RoundConfig(**{**FAST.__dict__, "kl_limit": 1e-6, "kl_every": 1})
    with pytest.raises(DriftLimitExceeded):
        run_round(tiny_model(), ByteTokenizer(), PAIRS, config, lambda entry: None)


def test_round_needs_pairs():
    with pytest.raises(ValueError, match="at least one pair"):
        run_round(tiny_model(), ByteTokenizer(), [], FAST)
