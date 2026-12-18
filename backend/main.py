"""Start the app: uv run uvicorn --factory backend.main:app --host 127.0.0.1"""

import os
from pathlib import Path

from fastapi import FastAPI

from backend.app import create_app
from backend.kaggle import KaggleJobs
from backend.rounds import Rounds
from backend.serving import Router, llama_command
from backend.store import Store


def required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"set {name}, see .env.example")
    return value


def app() -> FastAPI:
    data = Path(os.environ.get("TEACHLOOP_DATA", ".local/data")).resolve()
    command = llama_command(
        binary=Path(required("TEACHLOOP_LLAMA_SERVER")).resolve(),
        model=Path(required("TEACHLOOP_MODEL")).resolve(),
        threads=int(os.environ.get("TEACHLOOP_THREADS", "4")),
        context=int(os.environ.get("TEACHLOOP_CONTEXT", "4096")),
    )
    store = Store(data / "teachloop.db")
    router = Router(command)
    jobs = KaggleJobs(required("TEACHLOOP_KAGGLE_USER"))
    return create_app(store, router, Rounds(store, router, jobs, data / "rounds"))
