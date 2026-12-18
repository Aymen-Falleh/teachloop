"""A tiny random model and byte tokenizer, so tests need no download."""

import torch
from transformers import Qwen2Config, Qwen2ForCausalLM


class ByteTokenizer:
    """One token per byte, with the few methods the project uses."""

    pad_token_id = 256
    eos_token_id = 257

    def apply_chat_template(self, messages, tokenize, add_generation_prompt):
        return "".join(f"{m['role']}:{m['content']}\n" for m in messages) + "assistant:"

    def __call__(self, text, add_special_tokens):
        return {"input_ids": list(text.encode())}

    def decode(self, ids, skip_special_tokens):
        return bytes(i for i in ids.tolist() if i < 256).decode(errors="replace")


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
