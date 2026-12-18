"""The models used on Kaggle, fixed to exact revisions."""

import gc

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

STUDENT = ("Qwen/Qwen2.5-1.5B-Instruct", "989aa7980e4cf806f80c7fef2b1adb7bc71aa306")
TEACHER = ("Qwen/Qwen2.5-7B-Instruct", "a09a35458c702b33eeacc393d103063234e8bc28")
# From a different family than the teacher, so it does not favour the teacher's style.
JUDGE = ("microsoft/Phi-4-mini-instruct", "cfbefacb99257ffa30c83adab238a50856ac3083")


def require_gpu() -> None:
    if not torch.cuda.is_available():
        raise RuntimeError("no GPU: check the accelerator and your Kaggle verification")
    print("GPUs:", torch.cuda.device_count(), torch.cuda.get_device_name(0), flush=True)


def load(model: tuple[str, str]):
    """Return (model, tokenizer).

    The student trains in full precision, which avoids half-precision problems.
    The larger models only read and write, so half precision is enough.
    """
    name, revision = model
    student = model == STUDENT
    loaded = AutoModelForCausalLM.from_pretrained(
        name,
        revision=revision,
        torch_dtype=torch.float32 if student else torch.float16,
        device_map={"": 0} if student else "auto",
    )
    return loaded, AutoTokenizer.from_pretrained(name, revision=revision)


def free_memory() -> None:
    """Call after dropping the last reference to a model."""
    gc.collect()
    torch.cuda.empty_cache()
