"""Liveness and readiness (ADR-0018 D17, ADR-0017 D12).

ready: Redis and PostgreSQL answer. degraded: Redis answers, PostgreSQL does not; events are
still accepted. not ready: Redis does not answer. PostgreSQL is probed in the background and the
result is cached, so a slow database cannot slow an accept.
"""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from typing import Final, Literal

from driftwatch_ingest.metrics import ApiMetrics
from driftwatch_ingest.queue import AcceptQueue, QueueUnavailable
from sqlalchemy import Engine, text

State = Literal["ready", "degraded", "not_ready"]
PROBE_INTERVAL_S: Final = 2.0
PROBE_TIMEOUT_S: Final = 0.5

PostgresProbe = Callable[[], Awaitable[bool]]


def engine_probe(engine: Engine) -> PostgresProbe:
    """A probe that asks PostgreSQL for ``SELECT 1`` in a thread."""

    def ask() -> bool:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception:
            return False
        return True

    async def probe() -> bool:
        return await asyncio.to_thread(ask)

    return probe


class Readiness:
    def __init__(
        self, queue: AcceptQueue, probe: PostgresProbe, metrics: ApiMetrics | None = None
    ) -> None:
        self._queue = queue
        self._probe = probe
        self._metrics = metrics
        self.postgres_up = False
        self._task: asyncio.Task[None] | None = None

    async def start(self, interval: float = PROBE_INTERVAL_S) -> None:
        await self._refresh()  # The first answer is known before the first request.
        self._task = asyncio.create_task(self._loop(interval))

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

    async def _loop(self, interval: float) -> None:
        while True:
            await asyncio.sleep(interval)
            await self._refresh()

    async def _refresh(self) -> None:
        try:
            self.postgres_up = await asyncio.wait_for(self._probe(), PROBE_TIMEOUT_S)
        except Exception:  # A failed or slow probe is "down".
            self.postgres_up = False
        if self._metrics is not None:
            self._metrics.dependency_up.labels(dependency="postgres").set(int(self.postgres_up))

    async def redis_up(self) -> bool:
        try:
            await asyncio.wait_for(self._queue.ping(), PROBE_TIMEOUT_S)
        except QueueUnavailable, TimeoutError:
            return False
        return True

    async def state(self) -> tuple[State, dict[str, str]]:
        redis_up = await self.redis_up()
        if self._metrics is not None:
            self._metrics.dependency_up.labels(dependency="redis").set(int(redis_up))
        parts = {
            "redis": "up" if redis_up else "unavailable",
            "postgres": "up" if self.postgres_up else "unavailable",
        }
        if not redis_up:
            return "not_ready", parts
        return ("ready" if self.postgres_up else "degraded"), parts
