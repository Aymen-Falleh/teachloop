"""Run training jobs on Kaggle through its command-line tool."""

import asyncio
import re
from pathlib import Path
from typing import Literal

from backend.rounds import JobError
from kaggle_jobs.bundle import build

ACCELERATOR = "NvidiaTeslaT4"
NO_FREE_GPU = "maximum batch gpu session count"
RUNNING = {"QUEUED", "RUNNING", "NEW_SCRIPT"}


class KaggleJobs:
    def __init__(self, username: str, binary: str = "kaggle", retry_seconds: float = 60):
        self._username = username
        self._binary = binary
        self._retry_seconds = retry_seconds

    async def _run(self, *arguments: str) -> str:
        try:
            process = await asyncio.create_subprocess_exec(
                self._binary,
                *arguments,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
        except FileNotFoundError as error:
            raise JobError("the Kaggle command-line tool is not installed") from error
        output = (await process.communicate())[0].decode(errors="replace")
        if process.returncode != 0:
            raise JobError(f"Kaggle: {output.strip()[-300:]}")
        return output

    async def _push(self, folder: Path) -> str:
        arguments = ("kernels", "push", "-p", str(folder), "--accelerator", ACCELERATOR)
        try:
            return await self._run(*arguments)
        except JobError as error:
            if NO_FREE_GPU in str(error).lower():
                return str(error)
            raise

    async def submit(self, kind: str, name: str, data: dict, folder: Path) -> str:
        job = await asyncio.to_thread(build, kind, self._username, folder, name, data)
        while True:
            output = await self._push(folder)
            # The tool can report a refused push and still exit normally.
            if "successfully pushed" in output:
                break
            if NO_FREE_GPU not in output.lower():
                raise JobError(f"Kaggle: {output.strip()[-300:]}")
            # Kaggle runs two GPU jobs at a time. Wait for a free place instead of failing.
            await asyncio.sleep(self._retry_seconds)
        return job

    async def status(self, job: str) -> Literal["running", "complete", "error"]:
        for attempt in range(5):
            try:
                output = await self._run("kernels", "status", job)
                break
            except JobError:
                # A short network problem must not throw away a running job.
                if attempt == 4:
                    raise
                await asyncio.sleep(2**attempt)
        match = re.search(r'has status "(?:KernelWorkerStatus\.)?(\w+)"', output)
        if not match:
            raise JobError(f"Kaggle: {output.strip()[-300:]}")
        status = match.group(1).upper()
        if status in RUNNING:
            return "running"
        return "complete" if status == "COMPLETE" else "error"

    async def download(self, job: str, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        await self._run("kernels", "output", job, "-p", str(folder), "-o", "-q")
