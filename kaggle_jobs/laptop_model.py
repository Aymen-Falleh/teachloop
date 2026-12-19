"""Answer with the model exactly as the laptop runs it: compressed, through llama.cpp.

Testing the full-precision model instead would judge a slightly different model from
the one the user gets.
"""

import asyncio
import hashlib
import subprocess
import tarfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from backend.llama import stream_tokens
from backend.serving import Router, Version, file_sha256, llama_command

# The same build and model file as in .env.example.
LLAMA_CPP = "b13465"
BUILD = (
    f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_CPP}"
    f"/llama-{LLAMA_CPP}-bin-ubuntu-x64.tar.gz"
)
MODEL = (
    "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main"
    "/qwen2.5-1.5b-instruct-q4_k_m.gguf"
)
MODEL_SHA256 = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"


def download(url: str, target: Path) -> Path:
    subprocess.run(["curl", "-fsSL", "--retry", "5", "-o", str(target), url], check=True)
    return target


def laptop_command(folder: Path) -> Callable:
    folder.mkdir(parents=True, exist_ok=True)
    with tarfile.open(download(BUILD, folder / "llama.tar.gz")) as archive:
        archive.extractall(folder, filter="data")
    model = download(MODEL, folder / "model.gguf")
    if file_sha256(model) != MODEL_SHA256:
        raise RuntimeError("the model file differs from the laptop's")
    binary = next(folder.rglob("llama-server"))
    return llama_command(binary, model, threads=4, context=4096)


def answer_all(command: Callable, adapter: Path, conversations: list[list[dict]]) -> list[str]:
    version = Version(1, adapter, hashlib.sha256(adapter.read_bytes()).hexdigest())

    async def run() -> list[str]:
        router = Router(command)
        answers = []
        try:
            for conversation in conversations:
                async with router.use(version) as server:
                    stream = stream_tokens(server.url, server.key, conversation)
                    tokens = [token async for token in stream]
                answers.append("".join(tokens).strip())
        finally:
            await router.close()
        return answers

    # Kaggle runs scripts inside a notebook, which already has an event loop in this thread.
    with ThreadPoolExecutor(1) as pool:
        return pool.submit(asyncio.run, run()).result()
