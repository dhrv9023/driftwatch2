"""The API's background reading of the queue and the database (gate P4-6; ADR-0020 D1 to D3).

A figure that could not be read becomes NaN: Prometheus then shows a gap, not the last value and
not a healthy-looking zero.
"""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Final

import redis.exceptions
import structlog
from driftwatch_ingest.backlog import Backlog
from driftwatch_ingest.metrics import ApiMetrics

MONITOR_INTERVAL_S: Final = 5.0
READ_TIMEOUT_S: Final = 3.0
_NAN: Final = float("nan")

ReadBacklog = Callable[[], Awaitable[Backlog]]
ReadDatabase = Callable[[], tuple[int, int]]  # Size in bytes, connections. It may block.

log = structlog.get_logger("driftwatch.api")


class Monitor:
    def __init__(
        self,
        metrics: ApiMetrics,
        read_backlog: ReadBacklog,
        read_database: ReadDatabase,
        *,
        timeout: float = READ_TIMEOUT_S,
    ) -> None:
        self._metrics = metrics
        self._read_backlog = read_backlog
        self._read_database = read_database
        self._timeout = timeout
        # One thread of its own: a call that hangs holds up nothing but the next reading.
        self._thread = ThreadPoolExecutor(max_workers=1, thread_name_prefix="monitor")
        self._database_call: asyncio.Future[tuple[int, int]] | None = None
        self._failing: set[str] = set()
        self._task: asyncio.Task[None] | None = None

    def start(self, interval: float = MONITOR_INTERVAL_S) -> None:
        self._task = asyncio.create_task(self._loop(interval))

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._thread.shutdown(wait=False, cancel_futures=True)

    async def _loop(self, interval: float) -> None:
        while True:
            await self.refresh()
            await asyncio.sleep(interval)

    async def refresh(self) -> None:
        await asyncio.gather(self._refresh_backlog(), self._refresh_database())

    async def _refresh_backlog(self) -> None:
        m = self._metrics
        gauges = (
            m.stream_entries,
            m.stream_undelivered,
            m.stream_pending,
            m.stream_oldest_age,
            m.dead_letter_entries,
        )
        up = m.dependency_up.labels(dependency="redis")
        try:
            found = await asyncio.wait_for(self._read_backlog(), self._timeout)
        except Exception as error:
            for gauge in gauges:
                gauge.set(_NAN)
            unreachable = redis.exceptions.ConnectionError, redis.exceptions.TimeoutError
            if isinstance(error, (*unreachable, TimeoutError)):
                up.set(0)
            self._failed("backlog", error)
            return
        up.set(1)
        values = (
            found.entries,
            found.undelivered,
            found.pending,
            found.oldest_age_s,
            found.dead_letters,
        )
        for gauge, value in zip(gauges, values, strict=True):
            gauge.set(value)
        self._worked("backlog")

    async def _refresh_database(self) -> None:
        m = self._metrics
        try:
            if self._database_call is None or self._database_call.done():
                loop = asyncio.get_running_loop()
                self._database_call = loop.run_in_executor(self._thread, self._read_database)
            # asyncio.wait leaves a slow call running, so that calls cannot pile up behind it.
            done, _ = await asyncio.wait({self._database_call}, timeout=self._timeout)
            if not done:
                raise TimeoutError
            size, connections = self._database_call.result()
        except Exception as error:
            m.database_size.set(_NAN)
            m.database_connections.set(_NAN)
            self._failed("database", error)
            return
        m.database_size.set(size)
        m.database_connections.set(connections)
        self._worked("database")

    def _failed(self, source: str, error: Exception) -> None:
        """One log line when a source starts to fail, not one per reading."""
        if source not in self._failing:
            self._failing.add(source)
            log.warning("monitor_failed", source=source, error_type=type(error).__name__)

    def _worked(self, source: str) -> None:
        if source in self._failing:
            self._failing.discard(source)
            log.info("monitor_recovered", source=source)
