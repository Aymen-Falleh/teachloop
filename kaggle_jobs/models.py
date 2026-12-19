"""The models used on Kaggle, fixed to exact revisions."""

import gc

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from trainer.data import Pair, encode
from trainer.train import RoundConfig, run_round

STUDENT = ("Qwen/Qwen2.5-1.5B-Instruct", "989aa7980e4cf806f80c7fef2b1adb7bc71aa306")
TEACHER = ("Qwen/Qwen2.5-7B-Instruct", "a09a35458c702b33eeacc393d103063234e8bc28")
# From a different family than the teacher, so it does not favour the teacher's style.
JUDGE = ("microsoft/Phi-4-mini-instruct", "cfbefacb99257ffa30c83adab238a50856ac3083")


def require_gpu() -> None:
    if not torch.cuda.is_available():
        raise RuntimeError("no GPU: check the accelerator and your Kaggle verification")
    print("GPUs:", torch.cuda.device_count(), torch.cuda.get_device_name(0), flush=True)


def load(model: tuple[str, str], device: int | None = None):
    """Return (model, tokenizer).

    The student trains in full precision, which avoids half-precision problems.
    The larger models only read and write, so half precision is enough.
    """
    name, revision = model
    student = model == STUDENT
    loaded = AutoModelForCausalLM.from_pretrained(
        name,
        revision=revision,
        dtype=torch.float32 if student else torch.float16,
        device_map={"": 0 if student else device} if student or device is not None else "auto",
    )
    return loaded, AutoTokenizer.from_pretrained(name, revision=revision)


def free_memory() -> None:
    """Call after dropping the last reference to a model."""
    gc.collect()
    torch.cuda.empty_cache()


def check_memory(model, tokenizer, config: RoundConfig):
    """Train briefly on the longest examples allowed, so a lack of memory shows at once."""
    messages = [{"role": "user", "content": " hello" * (config.max_length // 2)}]
    used = len(encode(tokenizer, messages, "", config.max_length)["input_ids"])
    answer = " hello" * (config.max_length - used)
    pairs = [Pair(messages, answer, answer.replace("hello", "world"), "simulated")]
    torch.cuda.reset_peak_memory_stats()
    trained = run_round(model, tokenizer, pairs * config.batch_size, config, log=lambda entry: None)
    peak = torch.cuda.max_memory_allocated() / 2**30
    print(f"worst case uses {peak:.1f} GB of GPU memory", flush=True)
    model = trained.unload()
    free_memory()
    torch.cuda.reset_peak_memory_stats()
    return model
