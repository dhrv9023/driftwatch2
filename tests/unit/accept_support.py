"""Helpers for the accept-path tests: an in-memory queue and a way to call the app."""

import asyncio
import json
from collections.abc import Callable, Coroutine, Sequence
from pathlib import Path
from typing import Any, Self

import httpx
import pytest
from driftwatch_api.app import create_app
from driftwatch_core.settings import Settings, load_settings
from driftwatch_ingest.codec import QueuedEvent
from driftwatch_ingest.queue import QueueFull, QueueUnavailable

BASE = json.loads(
    (Path(__file__).parents[1] / "contract" / "fixtures" / "base_event.json").read_text("utf-8")
)
TOKEN = "t" * 32


class FakeQueue:
    """The same promises as RedisAcceptQueue: all or none, and a depth that counts the unacked."""

    def __init__(self) -> None:
        self.entries: list[QueuedEvent] = []
        self.down = False
        self.write_down = False  # Only the stream write fails: every check before it passes.
        self.full = False
        self.depth_value: int | None = None
        self.rate_used: dict[tuple[str, int], int] = {}
        self.enqueue_calls = 0

    async def enqueue(self, events: Sequence[QueuedEvent]) -> None:
        self.enqueue_calls += 1
        if self.down or self.write_down:
            raise QueueUnavailable
        if self.full:
            raise QueueFull
        self.entries.extend(events)

    async def depth(self) -> int:
        if self.down:
            raise QueueUnavailable
        return len(self.entries) if self.depth_value is None else self.depth_value

    async def take_rate(self, project: str, count: int, limit: int, second: int) -> bool:
        if self.down:
            raise QueueUnavailable
        used = self.rate_used.get((project, second), 0) + count
        if used > limit:
            return False
        self.rate_used[(project, second)] = used
        return True

    async def ping(self) -> None:
        if self.down:
            raise QueueUnavailable


def make_settings(monkeypatch: pytest.MonkeyPatch, **env: str) -> Settings:
    from driftwatch_api.auth import hash_token

    monkeypatch.setenv(
        "DRIFTWATCH_PROJECT_TOKEN_HASHES", json.dumps({BASE["project_id"]: hash_token(TOKEN)})
    )
    for name, value in env.items():
        monkeypatch.setenv(f"DRIFTWATCH_{name}".upper(), value)
    return load_settings(env_file=None)


def event(**changes: Any) -> dict[str, Any]:
    return {**BASE, **changes}


def line(**changes: Any) -> bytes:
    return json.dumps(event(**changes)).encode()


class Client:
    """Calls the ASGI app in process, with its start-up and shut-down."""

    def __init__(
        self,
        settings: Settings,
        queue: FakeQueue,
        *,
        postgres_up: bool = True,
        reader: Any = None,
        monitored: Any = None,
        heartbeat: Any = None,
    ) -> None:
        async def probe() -> bool:
            return self.postgres_up

        self.postgres_up = postgres_up
        self.app = create_app(
            settings=settings,
            queue=queue,
            postgres_probe=probe,
            probe_interval=0.05,
            reader=reader,
            monitored=monitored,
            heartbeat=heartbeat,
        )

    async def __aenter__(self) -> Self:
        self._lifespan = self.app.router.lifespan_context(self.app)
        await self._lifespan.__aenter__()
        transport = httpx.ASGITransport(app=self.app, raise_app_exceptions=False)
        self._http = httpx.AsyncClient(transport=transport, base_url="http://test")
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._http.aclose()
        await self._lifespan.__aexit__(None, None, None)

    async def post(
        self,
        path: str,
        body: bytes,
        *,
        token: str | None = TOKEN,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        sent = dict(headers or {})
        if token is not None:
            sent["Authorization"] = f"Bearer {token}"
        return await self._http.post(path, content=body, headers=sent)

    async def get(self, path: str, *, token: str | None = None) -> httpx.Response:
        return await self.send("GET", path, token=token)

    async def send(self, method: str, path: str, *, token: str | None) -> httpx.Response:
        headers = {} if token is None else {"Authorization": f"Bearer {token}"}
        return await self._http.request(method, path, headers=headers)


def run[T](test: Callable[[], Coroutine[Any, Any, T]]) -> T:
    return asyncio.run(test())
