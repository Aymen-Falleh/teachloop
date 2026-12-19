"""Run model versions as separate servers and switch between them safely."""

import asyncio
import hashlib
import os
import secrets
import socket
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

import httpx


class LaunchError(RuntimeError):
    """A version could not be started, so it must not go live."""


@dataclass(frozen=True)
class Version:
    """A model version. The base model has no adapter."""

    id: int
    adapter: Path | None = None
    sha256: str | None = None


def file_sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def verify(version: Version) -> None:
    """Refuse an adapter that is missing or differs from the one that was evaluated."""
    if version.adapter is None:
        return
    if not version.adapter.is_file():
        raise LaunchError(f"adapter file for version {version.id} is missing")
    if file_sha256(version.adapter) != version.sha256:
        raise LaunchError(f"adapter checksum for version {version.id} does not match")


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def llama_command(binary: Path, model: Path, threads: int, context: int) -> Callable:
    def command(version: Version, port: int) -> list[str]:
        arguments = [
            str(binary), "--model", str(model), "--host", "127.0.0.1", "--port", str(port),
            "--threads", str(threads), "--ctx-size", str(context), "--no-webui", "--no-slots",
        ]  # fmt: skip
        if version.adapter:
            arguments += ["--lora", str(version.adapter)]
        return arguments

    return command


class Server:
    """One running model server, and how many answers it is writing."""

    def __init__(self, version: Version, process: asyncio.subprocess.Process, url: str, key: str):
        self.version = version
        self.process = process
        self.url = url
        self.key = key
        self.active = 0
        self.idle = asyncio.Event()
        self.idle.set()

    async def stop(self) -> None:
        if self.process.returncode is not None:
            return
        self.process.terminate()
        try:
            await asyncio.wait_for(self.process.wait(), 10)
        except TimeoutError:
            self.process.kill()
            await self.process.wait()


class Router:
    """Sends each message to the live version.

    During a switch the old server keeps its answers in progress and is stopped
    only when they are finished.
    """

    def __init__(self, command: Callable[[Version, int], list[str]], start_timeout: float = 120):
        self._command = command
        self._start_timeout = start_timeout
        self._live: Server | None = None
        self._switching = asyncio.Lock()
        self._draining: set[asyncio.Task] = set()

    @property
    def live_version(self) -> Version | None:
        return self._live.version if self._live else None

    async def _launch(self, version: Version) -> Server:
        await asyncio.to_thread(verify, version)
        port = free_port()
        # llama-server answers any website by default. A new secret each time keeps them out.
        # It goes in the environment, because other users can read a command line.
        key = secrets.token_urlsafe(32)
        process = await asyncio.create_subprocess_exec(
            *self._command(version, port),
            env=os.environ | {"LLAMA_API_KEY": key},
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        server = Server(version, process, f"http://127.0.0.1:{port}", key)
        try:
            async with asyncio.timeout(self._start_timeout), httpx.AsyncClient() as client:
                while True:
                    if process.returncode is not None:
                        raise LaunchError(
                            f"version {version.id} exited with code {process.returncode}"
                        )
                    try:
                        response = await client.get(f"{server.url}/health", timeout=2)
                        if response.status_code == 200:
                            return server
                    except httpx.TransportError:
                        pass  # not listening yet
                    await asyncio.sleep(0.1)
        except BaseException as error:
            # Also covers cancellation, so a failed launch never leaves a process behind.
            await server.stop()
            if isinstance(error, TimeoutError):
                raise LaunchError(f"version {version.id} did not become healthy in time") from error
            raise

    async def switch(self, version: Version) -> None:
        """Make `version` live. If it cannot start, the current version stays live."""
        async with self._switching:
            await self._replace(version)

    async def _replace(self, version: Version) -> None:
        new = await self._launch(version)
        old, self._live = self._live, new
        if old:
            task = asyncio.create_task(self._drain(old))
            self._draining.add(task)
            task.add_done_callback(self._draining.discard)

    @staticmethod
    async def _drain(server: Server) -> None:
        await server.idle.wait()
        await server.stop()

    @asynccontextmanager
    async def use(self, version: Version) -> AsyncIterator[Server]:
        """Hold a server for one answer, even if a switch happens meanwhile.

        Each task has its own version, so moving to another task loads that one first.
        """
        if self.live_version == version:
            server = self._hold()
        else:
            async with self._switching:
                if self.live_version != version:
                    await self._replace(version)
                server = self._hold()
        try:
            yield server
        finally:
            server.active -= 1
            if server.active == 0:
                server.idle.set()

    def _hold(self) -> Server:
        server = self._live
        server.active += 1
        server.idle.clear()
        return server

    async def close(self) -> None:
        async with self._switching:
            server, self._live = self._live, None
            if server:
                await server.stop()
            if self._draining:
                await asyncio.gather(*self._draining)
