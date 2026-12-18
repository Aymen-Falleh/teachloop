"""Training rounds: send a job, wait in the background, test the result, switch."""

import asyncio
import json
import logging
from pathlib import Path
from typing import Literal, Protocol

from backend.serving import LaunchError, Router, Version, file_sha256
from backend.store import Store
from evaluation.score import gate

logger = logging.getLogger(__name__)

BASE = Version(id=0)
MIN_TRAIN = 16
MIN_HELDOUT = 4
HELDOUT_EVERY = 5


class JobError(RuntimeError):
    """The training service refused a request or could not be reached."""


class Jobs(Protocol):
    """Where training runs. Kaggle in real use, a stand-in in the tests."""

    async def submit(self, name: str, data: dict, folder: Path) -> str: ...
    async def status(self, job: str) -> Literal["running", "complete", "error"]: ...
    async def download(self, job: str, folder: Path) -> None: ...


def as_version(row: dict | None) -> Version:
    """The model to run for a task. Without a trained version it is the original model."""
    if row is None:
        return BASE
    return Version(row["id"], Path(row["adapter_path"]), row["sha256"])


def split_pairs(pairs: list[dict]) -> tuple[list[dict], list[dict]]:
    """Keep every fifth human pair for testing.

    The split depends only on the pair's id, so a test example stays a test
    example in every later round. Teacher examples are only used for training.
    """
    heldout = [p for p in pairs if p["source"] != "teacher" and p["id"] % HELDOUT_EVERY == 0]
    ids = {p["id"] for p in heldout}
    inputs = {p["input"] for p in heldout}
    # The same input may have been sent twice. It must not be on both sides.
    train = [p for p in pairs if p["id"] not in ids and p["input"] not in inputs]
    return train, heldout


class Rounds:
    def __init__(
        self, store: Store, router: Router, jobs: Jobs, folder: Path, poll_seconds: float = 30
    ):
        self._store = store
        self._router = router
        self._jobs = jobs
        self._folder = folder
        self._poll_seconds = poll_seconds
        self._tasks: set[asyncio.Task] = set()

    def start(self, task_id: int) -> dict:
        task = self._store.task(task_id)
        train, heldout = split_pairs(self._store.pairs(task_id, "approved"))
        if len(train) < MIN_TRAIN or len(heldout) < MIN_HELDOUT:
            raise ValueError(
                f"not enough feedback yet: {len(train)} of {MIN_TRAIN} training examples"
                f" and {len(heldout)} of {MIN_HELDOUT} test examples"
            )
        keys = ("input", "chosen", "rejected", "source")
        data = {
            "task": {key: task[key] for key in ("title", "instruction", "rules")},
            "train": [{key: pair[key] for key in keys} for pair in train],
            "heldout": [{key: pair[key] for key in keys} for pair in heldout],
        }
        version = self._store.start_version(task_id)
        self._run(self._round(version["id"], data))
        return version

    def resume(self) -> None:
        """Continue after a restart. The job kept running without us."""
        for version in self._store.versions(state="training"):
            if version["job"]:
                self._run(self._round(version["id"]))
            else:
                self._store.finish_version(
                    version["id"], "failed", "the app stopped before the job was sent"
                )

    def _run(self, coroutine) -> None:
        task = asyncio.create_task(coroutine)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _round(self, id: int, data: dict | None = None) -> None:
        try:
            await self._train_and_switch(id, data)
        except (JobError, LaunchError) as error:
            self._store.finish_version(id, "failed", str(error))
        except Exception:
            # Never leave a round looking as if it is still training.
            logger.exception("round %s failed", id)
            self._store.finish_version(id, "failed", "unexpected error, see the app log")

    async def _train_and_switch(self, id: int, data: dict | None) -> None:
        folder = self._folder / str(id)
        if data is not None:
            job = await self._jobs.submit(f"round-{id}", data, folder / "job")
            self._store.set_job(id, job)
        job = self._store.version(id)["job"]
        while (status := await self._jobs.status(job)) == "running":
            await asyncio.sleep(self._poll_seconds)
        if status == "error":
            raise JobError("the training job failed on Kaggle")

        await self._jobs.download(job, folder / "output")
        try:
            result = json.loads((folder / "output" / "result.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise JobError("the job finished without a readable result") from error
        if result.get("stopped"):
            raise JobError(result["stopped"])

        decision = gate(result["current"], result["candidate"])
        scores = {"gain": decision.gain, "low": decision.low, "high": decision.high} | {
            key: result[key] for key in ("current", "candidate")
        }
        if not decision.passed:
            self._store.finish_version(id, "rejected", decision.reason, scores)
            return
        adapter = folder / "output" / "adapter.gguf"
        if not adapter.is_file():
            raise JobError("the job finished without an adapter")
        checksum = await asyncio.to_thread(file_sha256, adapter)
        if checksum != result["sha256"]:
            raise JobError("the downloaded adapter is damaged: its checksum does not match")
        self._store.finish_version(id, "ready", decision.reason, scores, str(adapter), checksum)
        await self._activate(self._store.version(id), decision.reason)

    async def _activate(self, row: dict, reason: str) -> None:
        # The router starts and checks it first. The record changes only if that worked.
        await self._router.switch(as_version(row))
        self._store.make_live(row["task_id"], row["id"], reason)

    async def rollback(self, task_id: int, version_id: int | None) -> None:
        if version_id is None:
            self._store.task(task_id)
            await self._router.switch(BASE)
            self._store.make_live(task_id, None, "rollback")
            return
        row = self._store.version(version_id)
        if row["task_id"] != task_id or row["state"] != "retired":
            raise ValueError("only a version that was live before can be restored")
        await self._activate(row, "rollback")

    async def close(self) -> None:
        """Stop waiting. Jobs on Kaggle keep running and are picked up by `resume`."""
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
