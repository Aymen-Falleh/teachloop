"""Round tests on a tiny random model, so they need no download."""

import pytest
import torch
from transformers import Qwen2Config, Qwen2ForCausalLM

from trainer.data import Pair, collate, encode
from trainer.losses import IGNORE_INDEX
from trainer.train import DriftLimitExceeded, RoundConfig, run_round


class ByteTokenizer:
    """One token per byte, with the few methods the trainer uses."""

    pad_token_id = 256
    eos_token_id = 257

    def apply_chat_template(self, messages, tokenize, add_generation_prompt):
        return "".join(f"{m['role']}:{m['content']}\n" for m in messages) + "assistant:"

    def __call__(self, text, add_special_tokens):
        return {"input_ids": list(text.encode())}


def tiny_model():
    torch.manual_seed(0)
    return Qwen2ForCausalLM(
        Qwen2Config(
            vocab_size=258,
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=2,
            num_attention_heads=4,
            num_key_value_heads=2,
        )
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
