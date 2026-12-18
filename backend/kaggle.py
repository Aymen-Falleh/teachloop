"""Run training jobs on Kaggle through its command-line tool."""

import asyncio
import re
from pathlib import Path
from typing import Literal

from backend.rounds import JobError
from kaggle_jobs.bundle import build

ACCELERATOR = "NvidiaTeslaT4"
RUNNING = {"QUEUED", "RUNNING", "NEW_SCRIPT"}


class KaggleJobs:
    def __init__(self, username: str, job: str = "teach_round", binary: str = "kaggle"):
        self._username = username
        self._job = job
        self._binary = binary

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

    async def submit(self, name: str, data: dict, folder: Path) -> str:
        job = await asyncio.to_thread(build, self._job, self._username, folder, name, data)
        output = await self._run("kernels", "push", "-p", str(folder), "--accelerator", ACCELERATOR)
        # The tool can report a refused push and still exit normally.
        if "successfully pushed" not in output:
            raise JobError(f"Kaggle: {output.strip()[-300:]}")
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
