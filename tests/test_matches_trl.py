"""Our hand-written DPO loss must equal the one in TRL, the standard library."""

import pytest
import torch

pytest.importorskip("trl", reason="TRL is installed in CI, optional on the laptop")

from datasets import Dataset  # noqa: E402
from tokenizers import Tokenizer, models, pre_tokenizers  # noqa: E402
from transformers import PreTrainedTokenizerFast  # noqa: E402
from trl import DPOConfig, DPOTrainer  # noqa: E402

from tests.tiny import tiny_model  # noqa: E402
from trainer.losses import IGNORE_INDEX, dpo_loss, sequence_logprobs  # noqa: E402

WORDS = "say hello goodbye please yes no thanks maybe later now".split()


def word_tokenizer():
    vocabulary = {word: i for i, word in enumerate(["<pad>", "<eos>", "<unk>", *WORDS])}
    tokenizer = Tokenizer(models.WordLevel(vocabulary, unk_token="<unk>"))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    return PreTrainedTokenizerFast(
        tokenizer_object=tokenizer, pad_token="<pad>", eos_token="<eos>", unk_token="<unk>"
    )


def test_dpo_loss_matches_trl(tmp_path):
    reference = tiny_model().eval()
    policy = tiny_model().eval()
    with torch.no_grad():
        torch.manual_seed(1)
        for parameter in policy.parameters():
            parameter.add_(0.05 * torch.randn_like(parameter))

    # Different lengths, so padding is tested too.
    data = Dataset.from_dict(
        {
            "prompt": ["say hello", "please say goodbye now", "say"],
            "chosen": [" yes thanks", " no", " maybe later please now"],
            "rejected": [" no", " maybe later thanks", " yes"],
        }
    )
    trainer = DPOTrainer(
        model=policy,
        ref_model=reference,
        args=DPOConfig(
            output_dir=str(tmp_path),
            beta=0.3,
            per_device_train_batch_size=3,
            report_to=[],
            use_cpu=True,
            bf16=False,
            fp16=False,
        ),
        train_dataset=data,
        processing_class=word_tokenizer(),
    )
    batch = next(iter(trainer.get_train_dataloader()))
    policy.eval()
    with torch.no_grad():
        expected = trainer.compute_loss(policy, dict(batch))

        labels = batch["input_ids"].masked_fill(batch["completion_mask"] == 0, IGNORE_INDEX)
        inputs = {key: batch[key] for key in ("input_ids", "attention_mask")}
        ours = [
            sequence_logprobs(model(**inputs).logits, labels).chunk(2)
            for model in (policy, reference)
        ]
        (chosen, rejected), (reference_chosen, reference_rejected) = ours
        loss, metrics = dpo_loss(chosen, rejected, reference_chosen, reference_rejected, beta=0.3)

    assert metrics["margin"] != 0
    assert loss.item() == pytest.approx(expected.item(), abs=1e-5)
