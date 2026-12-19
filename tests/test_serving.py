import asyncio
import sys
from pathlib import Path

import httpx
import pytest

from backend.serving import LaunchError, Router, Version, file_sha256, llama_command

FAKE = Path(__file__).parent / "fake_llama.py"


def fake_command(delay: float = 0.0):
    return lambda version, port: [
        sys.executable, str(FAKE), str(port), str(version.id), str(delay),
    ]  # fmt: skip


async def ask(router: Router, version: Version | None = None) -> str:
    async with (
        router.use(version or router.live_version) as server,
        httpx.AsyncClient() as client,
    ):
        response = await client.get(
            f"{server.url}/answer", headers={"Authorization": f"Bearer {server.key}"}, timeout=10
        )
        response.raise_for_status()
        return response.text


async def test_answer_in_progress_finishes_on_the_old_version():
    router = Router(fake_command(delay=1.5))
    try:
        await router.switch(Version(1))
        old = router._live
        in_progress = asyncio.create_task(ask(router))
        while old.active == 0:
            await asyncio.sleep(0.01)
        await router.switch(Version(2))
        assert router.live_version.id == 2
        assert old.process.returncode is None, "old server stopped during an answer"
        assert await ask(router) == "2"
        assert await in_progress == "1"
        await asyncio.wait_for(old.process.wait(), 10)
    finally:
        await router.close()


async def test_the_model_server_refuses_requests_without_its_secret():
    router = Router(fake_command())
    try:
        await router.switch(Version(1))
        server = router._live
        async with httpx.AsyncClient() as client:
            assert (await client.get(f"{server.url}/answer")).status_code == 401
        first = server.key
        await router.switch(Version(2))
        assert router._live.key != first
        assert first not in " ".join(llama_command(Path("a"), Path("b"), 1, 1)(Version(1), 1))
    finally:
        await router.close()


async def test_no_request_fails_during_repeated_switches():
    router = Router(fake_command(delay=0.02))
    answers, stop = [], asyncio.Event()

    async def user():
        while not stop.is_set():
            answers.append(await ask(router))

    try:
        await router.switch(Version(1))
        users = [asyncio.create_task(user()) for _ in range(4)]
        for number in (2, 3, 1):  # the last one is a rollback
            await router.switch(Version(number))
            seen = len(answers)
            while len(answers) < seen + 8:
                await asyncio.sleep(0.01)
        stop.set()
        await asyncio.gather(*users)  # raises if any request failed
        assert {"1", "2", "3"} == set(answers)
        assert answers[-1] == "1"
    finally:
        stop.set()
        await router.close()


async def test_version_that_crashes_never_goes_live():
    good = fake_command()

    def command(version, port):
        return good(version, port) if version.id == 1 else [sys.executable, "-c", "exit(3)"]

    router = Router(command)
    try:
        await router.switch(Version(1))
        with pytest.raises(LaunchError, match="exited with code 3"):
            await router.switch(Version(2))
        assert await ask(router) == "1"
    finally:
        await router.close()


async def test_version_that_never_becomes_healthy_is_stopped():
    router = Router(
        lambda version, port: [sys.executable, "-c", "import time; time.sleep(60)"],
        start_timeout=0.5,
    )
    with pytest.raises(LaunchError, match="healthy in time"):
        await router.switch(Version(1))
    assert router.live_version is None


async def test_changed_or_missing_adapter_is_refused(tmp_path):
    adapter = tmp_path / "adapter.gguf"
    adapter.write_bytes(b"trained weights")
    version = Version(2, adapter, file_sha256(adapter))
    router = Router(fake_command())
    try:
        await router.switch(version)
        assert await ask(router) == "2"
        adapter.write_bytes(b"tampered weights")
        with pytest.raises(LaunchError, match="checksum"):
            await router.switch(version)
        adapter.unlink()
        with pytest.raises(LaunchError, match="missing"):
            await router.switch(version)
        assert await ask(router) == "2"
    finally:
        await router.close()


async def test_using_another_tasks_version_loads_it():
    router = Router(fake_command())
    try:
        await router.switch(Version(1))
        answers = await asyncio.gather(*[ask(router, Version(2)) for _ in range(5)])
        assert answers == ["2"] * 5
        assert await ask(router, Version(1)) == "1"
    finally:
        await router.close()


async def test_close_stops_every_server():
    router = Router(fake_command())
    await router.switch(Version(1))
    first = router._live
    await router.switch(Version(2))
    second = router._live
    await router.close()
    assert first.process.returncode is not None
    assert second.process.returncode is not None
