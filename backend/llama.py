"""Talk to a llama.cpp server."""

import json
from collections.abc import AsyncIterator

import httpx

MAX_TOKENS = 512


async def stream_tokens(url: str, key: str, prompt: list[dict[str, str]]) -> AsyncIterator[str]:
    body = {"messages": prompt, "stream": True, "temperature": 0, "max_tokens": MAX_TOKENS}
    headers = {"Authorization": f"Bearer {key}"}
    timeout = httpx.Timeout(10, read=120)
    async with (
        httpx.AsyncClient(timeout=timeout) as client,
        client.stream("POST", f"{url}/v1/chat/completions", json=body, headers=headers) as response,
    ):
        response.raise_for_status()
        async for line in response.aiter_lines():
            data = line.removeprefix("data: ")
            if data == line or data == "[DONE]":
                continue
            choices = json.loads(data).get("choices")
            if choices and (token := choices[0]["delta"].get("content")):
                yield token
