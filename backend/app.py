"""The web API: teach a task by chatting and correcting."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, StringConstraints

from backend.rounds import BASE, Rounds, as_version
from backend.serving import LaunchError, Router
from backend.store import NotFound, Store

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NewTask(Body):
    title: ShortText
    instruction: Text


class ChatInput(Body):
    text: Text


class Correction(Body):
    answer: Text
    rule: ShortText | None = None


class Review(Body):
    status: Literal["approved", "rejected"]


class Rollback(Body):
    version_id: int | None  # null means the original model


def build_prompt(task: dict, text: str) -> list[dict[str, str]]:
    """Every message stands alone: a task turns one input into one answer."""
    system = task["instruction"]
    if task["rules"]:
        system += "\n\nRules:\n" + "\n".join(f"- {rule}" for rule in task["rules"])
    return [{"role": "system", "content": system}, {"role": "user", "content": text}]


async def stream_tokens(url: str, prompt: list[dict[str, str]]) -> AsyncIterator[str]:
    body = {"messages": prompt, "stream": True, "temperature": 0, "max_tokens": 512}
    timeout = httpx.Timeout(10, read=120)
    async with (
        httpx.AsyncClient(timeout=timeout) as client,
        client.stream("POST", f"{url}/v1/chat/completions", json=body) as response,
    ):
        response.raise_for_status()
        async for line in response.aiter_lines():
            data = line.removeprefix("data: ")
            if data == line or data == "[DONE]":
                continue
            choices = json.loads(data).get("choices")
            if choices and (token := choices[0]["delta"].get("content")):
                yield token


def event(name: str, data: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


def create_app(store: Store, router: Router, rounds: Rounds) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await router.switch(BASE)
        rounds.resume()
        yield
        await rounds.close()
        await router.close()

    app = FastAPI(title="TeachLoop", lifespan=lifespan)

    @app.middleware("http")
    async def same_site_only(request: Request, call_next):
        # The app has no login and listens on this computer only. This stops other
        # websites open in the browser from sending it commands.
        if request.headers.get("sec-fetch-site", "none") not in {"none", "same-origin"}:
            return JSONResponse({"detail": "cross-site requests are not allowed"}, 403)
        return await call_next(request)

    @app.exception_handler(NotFound)
    async def not_found(request: Request, error: NotFound):
        return JSONResponse({"detail": str(error)}, 404)

    @app.get("/api/status")
    def status() -> dict:
        live = router.live_version
        return {"live_version": live.id if live else None}

    @app.get("/api/tasks")
    def list_tasks() -> list[dict]:
        return store.tasks()

    @app.post("/api/tasks", status_code=201)
    def create_task(body: NewTask) -> dict:
        return store.create_task(body.title, body.instruction)

    @app.get("/api/tasks/{task_id}")
    def get_task(task_id: int) -> dict:
        return store.task(task_id)

    @app.get("/api/tasks/{task_id}/messages")
    def list_messages(task_id: int) -> list[dict]:
        store.task(task_id)
        return store.messages(task_id)

    @app.post("/api/tasks/{task_id}/messages")
    def chat(task_id: int, body: ChatInput) -> StreamingResponse:
        prompt = build_prompt(store.task(task_id), body.text)

        async def events() -> AsyncIterator[str]:
            answer = ""
            live = store.live_version(task_id)
            try:
                async with router.use(as_version(live)) as server:
                    async for token in stream_tokens(server.url, prompt):
                        answer += token
                        yield event("token", {"text": token})
            except (httpx.HTTPError, LaunchError) as error:
                # Incomplete answers are not saved, so they can never become training data.
                yield event("error", {"detail": f"the model stopped answering: {error}"})
                return
            message = store.add_message(task_id, live and live["id"], prompt, body.text, answer)
            yield event("done", {"message": message})

        return StreamingResponse(events(), media_type="text/event-stream")

    @app.post("/api/messages/{message_id}/correction")
    def correct(message_id: int, body: Correction) -> dict:
        try:
            return store.correct(message_id, body.answer, body.rule)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @app.get("/api/tasks/{task_id}/pairs")
    def list_pairs(
        task_id: int, status: Literal["pending", "approved", "rejected"] | None = None
    ) -> list[dict]:
        store.task(task_id)
        return store.pairs(task_id, status)

    @app.patch("/api/pairs/{pair_id}")
    def review(pair_id: int, body: Review) -> dict:
        return store.review_pair(pair_id, body.status)

    @app.get("/api/tasks/{task_id}/versions")
    def list_versions(task_id: int) -> list[dict]:
        store.task(task_id)
        return store.versions(task_id)

    @app.post("/api/tasks/{task_id}/rounds", status_code=202)
    async def start_round(task_id: int) -> dict:
        try:
            return rounds.start(task_id)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error

    @app.post("/api/tasks/{task_id}/rollback")
    async def rollback(task_id: int, body: Rollback) -> dict:
        try:
            await rounds.rollback(task_id, body.version_id)
        except (ValueError, LaunchError) as error:
            raise HTTPException(409, str(error)) from error
        return {"live": store.live_version(task_id)}

    @app.get("/api/audit")
    def audit() -> list[dict]:
        return store.audit_log()

    return app
