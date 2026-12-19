"""Training rounds: send a job, wait in the background, test the result, switch."""

import asyncio
import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Literal, Protocol

import httpx

from backend.llama import stream_tokens
from backend.serving import LaunchError, Router, Version, file_sha256
from backend.store import MIN_REVIEWED, Store
from evaluation.prompts import task_messages
from evaluation.score import gate

logger = logging.getLogger(__name__)

BASE = Version(id=0)
MIN_TRAIN = 16
MIN_HELDOUT = 4
HELDOUT_EVERY = 5
EXAMPLES_PER_CORRECTION = 10
# Corrections shown in the prompt. Long ones are limited so the prompt always fits.
MAX_SHOWN = 5
MAX_SHOWN_CHARACTERS = 4000
PAIR_KEYS = ("input", "chosen", "rejected", "source")


class JobError(RuntimeError):
    """The training service refused a request or could not be reached."""


class Jobs(Protocol):
    """Where training runs. Kaggle in real use, a stand-in in the tests."""

    async def submit(self, kind: str, name: str, data: dict, folder: Path) -> str: ...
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

    def prompt_task(self, task_id: int, version: dict | None) -> dict:
        """What the prompt must contain for a version: only what it has not learned yet."""
        task = self._store.task(task_id)
        rules_upto = version["rules_upto"] if version else 0
        pairs_upto = version["pairs_upto"] if version else 0
        # Test examples are never shown, or the comparison with a new version would be unfair.
        train, _ = split_pairs(self._store.pairs(task_id, "approved"))
        new = [p for p in train if p["source"] != "teacher" and p["id"] > pairs_upto]
        examples, size = [], 0
        for pair in reversed(new[-MAX_SHOWN:]):
            size += len(pair["input"]) + len(pair["chosen"])
            if size > MAX_SHOWN_CHARACTERS:
                break
            examples.insert(0, {"input": pair["input"], "chosen": pair["chosen"]})
        return {
            "instruction": task["instruction"],
            "rules": [r["text"] for r in self._store.rules(task_id) if r["id"] > rules_upto],
            "examples": examples,
        }

    def describe(self, task: dict) -> dict:
        """A task with what its current prompt contains, for the web app."""
        prompt = self.prompt_task(task["id"], self._store.live_version(task["id"]))
        return task | {
            "learned_rules": [rule for rule in task["rules"] if rule not in prompt["rules"]],
            "examples_shown": len(prompt["examples"]),
        }

    def readiness(self, task_id: int) -> dict:
        """How close a task is to its next round, for the web app."""
        self._store.task(task_id)
        pairs = self._store.pairs(task_id)
        train, heldout = split_pairs([p for p in pairs if p["status"] == "approved"])
        teacher = [p["status"] for p in pairs if p["source"] == "teacher"]
        return {
            "corrections": sum(p["source"] == "human" for p in pairs),
            "train": len(train),
            "min_train": MIN_TRAIN,
            "heldout": len(heldout),
            "min_heldout": MIN_HELDOUT,
            "pending": teacher.count("pending"),
            "reviewed": len(teacher) - teacher.count("pending"),
            "min_reviewed": MIN_REVIEWED,
        }

    def start(self, task_id: int) -> dict:
        task = self._store.task(task_id)
        train, heldout = split_pairs(self._store.pairs(task_id, "approved"))
        if len(train) < MIN_TRAIN or len(heldout) < MIN_HELDOUT:
            raise ValueError(
                f"not enough feedback yet: {len(train)} of {MIN_TRAIN} training examples"
                f" and {len(heldout)} of {MIN_HELDOUT} test examples"
            )
        data = {
            "task": {key: task[key] for key in ("title", "instruction", "rules")},
            "train": [{key: pair[key] for key in PAIR_KEYS} for pair in train],
            "heldout": [{key: pair[key] for key in PAIR_KEYS} for pair in heldout],
        }
        version = self._store.start_version(task_id)
        self._run(self._round(version["id"], data))
        return version

    def expand(self, task_id: int) -> dict:
        """Ask the teacher for examples like the corrections. It never sees test examples."""
        task = self._store.task(task_id)
        train, _ = split_pairs(self._store.pairs(task_id, "approved"))
        corrections = [pair for pair in train if pair["source"] != "teacher"]
        if not corrections:
            raise ValueError("correct at least one answer first")
        data = {
            "task": {key: task[key] for key in ("title", "instruction", "rules")},
            "corrections": [{key: pair[key] for key in PAIR_KEYS} for pair in corrections],
            "per_correction": EXAMPLES_PER_CORRECTION,
        }
        expansion = self._store.start_expansion(task_id)
        self._run(self._expansion(expansion["id"], data))
        return expansion

    def resume(self) -> None:
        """Continue after a restart. The job kept running without us."""
        for version in self._store.versions(state="training"):
            if version["job"]:
                self._run(self._round(version["id"]))
            else:
                self._store.finish_version(
                    version["id"], "failed", "the app stopped before the job was sent"
                )
        for expansion in self._store.expansions(state="running"):
            if expansion["job"]:
                self._run(self._expansion(expansion["id"]))
            else:
                self._store.fail_expansion(
                    expansion["id"], "the app stopped before the job was sent"
                )

    def _run(self, coroutine) -> None:
        task = asyncio.create_task(coroutine)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    @staticmethod
    async def _guard(work, fail: Callable[[str], None]) -> None:
        """Never leave a job looking as if it is still running."""
        try:
            await work
        except (JobError, LaunchError) as error:
            fail(str(error))
        except Exception:
            logger.exception("job failed")
            fail("unexpected error, see the app log")

    async def _round(self, id: int, data: dict | None = None) -> None:
        await self._guard(
            self._train_and_switch(id, data),
            lambda reason: self._store.finish_version(id, "failed", reason),
        )

    async def _expansion(self, id: int, data: dict | None = None) -> None:
        async def work() -> None:
            if data is not None:
                await self._submit("expansion", id, data)
            job = self._store.expansion(id)["job"]
            result = await self._result(job, self._folder / f"expansion-{id}")
            self._store.finish_expansion(id, result["pairs"])

        await self._guard(work(), lambda reason: self._store.fail_expansion(id, reason))

    async def _submit(self, table: Literal["version", "expansion"], id: int, data: dict) -> None:
        kind, name = {
            "version": ("teach_round", f"round-{id}"),
            "expansion": ("expand_examples", f"expansion-{id}"),
        }[table]
        job = await self._jobs.submit(kind, name, data, self._folder / name / "job")
        self._store.set_job(table, id, job)

    async def _result(self, job: str, folder: Path) -> dict:
        """Wait for a job and return what it wrote to result.json."""
        while (status := await self._jobs.status(job)) == "running":
            await asyncio.sleep(self._poll_seconds)
        if status == "error":
            raise JobError("the job failed on Kaggle")
        await self._jobs.download(job, folder / "output")
        try:
            return json.loads((folder / "output" / "result.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise JobError("the job finished without a readable result") from error

    async def _answer_heldout(self, task_id: int, data: dict) -> None:
        """Record what the user gets today, so the new version has to beat exactly that."""
        live = self._store.live_version(task_id)
        version, task = as_version(live), self.prompt_task(task_id, live)
        for example in data["heldout"]:
            prompt = task_messages(task, example["input"], with_rules=True)
            try:
                async with self._router.use(version) as server:
                    tokens = [token async for token in stream_tokens(server.url, prompt)]
            except httpx.HTTPError as error:
                raise JobError(f"the current version stopped answering: {error}") from error
            example["current"] = "".join(tokens).strip()

    async def _train_and_switch(self, id: int, data: dict | None) -> None:
        row = self._store.version(id)
        if data is not None:
            await self._answer_heldout(row["task_id"], data)
            # Kept so the app can show what changed, also after a restart.
            folder = self._folder / f"round-{id}"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "heldout.json").write_text(
                json.dumps(data["heldout"], ensure_ascii=False), encoding="utf-8"
            )
            await self._submit("version", id, data)
            row = self._store.version(id)
        folder = self._folder / f"round-{id}"
        result = await self._result(row["job"], folder)
        if result.get("stopped"):
            raise JobError(result["stopped"])

        decision = gate(result["current"], result["candidate"])
        scores = {"gain": decision.gain, "low": decision.low, "high": decision.high} | {
            key: result[key] for key in ("current", "candidate")
        }
        scores["examples"] = self._compare_answers(folder, result.get("answers"))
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

    @staticmethod
    def _compare_answers(folder: Path, answers: list[str] | None) -> list[dict]:
        """Every test example with the answer before and after training."""
        path = folder / "heldout.json"
        if answers is None or not path.is_file():
            return []
        heldout = json.loads(path.read_text(encoding="utf-8"))
        return [
            {
                "input": example["input"],
                "wanted": example["chosen"],
                "before": example["current"],
                "after": answer,
            }
            for example, answer in zip(heldout, answers, strict=True)
        ]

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
