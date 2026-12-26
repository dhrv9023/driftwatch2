"""Running a query: rate limit, threads and connections of its own, and what a failure means
(gates P4-7 and P4-9; ADR-0020 D17, D18)."""

import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Final, Literal

import psycopg.errors
import sqlalchemy.exc
from driftwatch_ingest.classify import Kind, classify
from driftwatch_ingest.queries import POOL_WAIT_S, QUERY_CONNECTIONS, Reader

Reason = Literal["database_unavailable", "query_timeout", "query_busy"]
# Beyond the statement timeout: connecting, and turning rows into an answer.
_MARGIN_S: Final = 2.0


class QueryFailed(Exception):
    """The query has no answer. It must never be shown as an empty result."""

    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason = reason


class RateLimiter:
    """Queries per project in one wall-clock second. It remembers the current second only."""

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._second = -1
        self._used: dict[str | None, int] = {}

    def take(self, project: str | None, second: int) -> bool:
        # With authentication disabled ``project`` is None: one shared limit, so that made-up
        # project names cannot fill the memory. With tokens the projects are a fixed list.
        if second != self._second:
            self._second, self._used = second, {}
        used = self._used.get(project, 0) + 1
        if used > self._limit:
            return False
        self._used[project] = used
        return True


class Queries:
    def __init__(
        self, reader: Reader, *, timeout_ms: int, database_up: Callable[[], bool] = lambda: True
    ) -> None:
        self._reader = reader
        self._database_up = database_up  # What the readiness probe last found.
        self._limit_s = timeout_ms / 1000 + _MARGIN_S
        self._threads = ThreadPoolExecutor(QUERY_CONNECTIONS, thread_name_prefix="query")
        self._free = asyncio.Semaphore(QUERY_CONNECTIONS)

    async def run[T](self, work: Callable[[Reader], T]) -> T:
        """``work`` in a query thread. Raises QueryFailed when there is no answer."""
        try:
            await asyncio.wait_for(self._free.acquire(), POOL_WAIT_S)
        except TimeoutError:
            raise QueryFailed("query_busy") from None
        call = asyncio.get_running_loop().run_in_executor(self._threads, work, self._reader)
        # Freed when the thread is, not when the caller stops waiting.
        call.add_done_callback(self._finished)
        done, _ = await asyncio.wait({call}, timeout=self._limit_s)
        if not done:  # The server neither answers nor stops the statement itself.
            raise QueryFailed("query_timeout" if self._database_up() else "database_unavailable")
        try:
            return call.result()
        except Exception as error:
            reason = failure_reason(error)
            if reason is None:
                raise
            raise QueryFailed(reason) from None

    def _finished(self, call: asyncio.Future[Any]) -> None:
        self._free.release()
        if not call.cancelled():
            call.exception()  # Read, so that asyncio does not report it as never retrieved.

    def close(self) -> None:
        self._threads.shutdown(wait=False, cancel_futures=True)


def failure_reason(error: Exception) -> Reason | None:
    """None: a defect, not a condition of the database."""
    if isinstance(error, sqlalchemy.exc.TimeoutError):
        return "query_busy"
    original = error.orig if isinstance(error, sqlalchemy.exc.DBAPIError) else error
    if isinstance(original, psycopg.errors.QueryCanceled):
        return "query_timeout"
    return "database_unavailable" if classify(error) is Kind.OUTAGE else None
