"""The accept side of the queue (ADR-0018 D6, D8, D10).

``AcceptQueue`` is what the API needs from Redis. Tests for the API use an in-memory version of
it. ``RedisAcceptQueue`` is the real one.
"""

from collections.abc import Sequence
from typing import Final, Protocol

import redis.asyncio
import redis.exceptions

from driftwatch_ingest.codec import QueuedEvent, encode
from driftwatch_ingest.keys import StreamKeys

# The window counter outlives its second by one, so a late increment still lands on a live key.
_RATE_KEY_TTL_S: Final = 2
_UNAVAILABLE: Final = (
    redis.exceptions.ConnectionError,
    redis.exceptions.TimeoutError,
    redis.exceptions.BusyLoadingError,
    redis.exceptions.ReadOnlyError,
    OSError,
)


class QueueUnavailable(Exception):
    """Redis cannot be reached. Nothing was accepted."""


class QueueFull(Exception):
    """Redis refused the write because it is out of memory. Nothing was accepted."""


class AcceptQueue(Protocol):
    async def enqueue(self, events: Sequence[QueuedEvent]) -> None:
        """Append the events in one transaction, and count them. All or none."""
        ...

    async def depth(self) -> int:
        """Entries that no worker has acknowledged (acknowledged entries are deleted)."""
        ...

    async def take_rate(self, project: str, count: int, limit: int, second: int) -> bool:
        """Count ``count`` events against the project's window. False if that exceeds ``limit``."""
        ...

    async def ping(self) -> None:
        """Raises QueueUnavailable when Redis cannot be reached."""
        ...


class RedisAcceptQueue:
    def __init__(self, client: redis.asyncio.Redis, keys: StreamKeys) -> None:
        self._redis = client
        self._keys = keys

    async def enqueue(self, events: Sequence[QueuedEvent]) -> None:
        if not events:
            return
        try:
            async with self._redis.pipeline(transaction=True) as pipe:
                for event in events:
                    pipe.xadd(self._keys.events, encode(event))  # type: ignore[arg-type]
                pipe.hincrby(self._keys.stats, "accepted", len(events))
                await pipe.execute()
        except _UNAVAILABLE as error:
            raise QueueUnavailable from error
        except redis.exceptions.RedisError as error:
            if "OOM" in str(error):
                raise QueueFull from error
            raise

    async def depth(self) -> int:
        try:
            return int(await self._redis.xlen(self._keys.events))
        except _UNAVAILABLE as error:
            raise QueueUnavailable from error

    async def take_rate(self, project: str, count: int, limit: int, second: int) -> bool:
        key = self._keys.rate(project, second)
        try:
            async with self._redis.pipeline(transaction=True) as pipe:
                pipe.incrby(key, count)
                pipe.expire(key, _RATE_KEY_TTL_S)
                used = int((await pipe.execute())[0])
            if used > limit:
                await self._redis.decrby(key, count)  # Give the share back; it was not used.
                return False
        except _UNAVAILABLE as error:
            raise QueueUnavailable from error
        return True

    async def ping(self) -> None:
        try:
            await self._redis.ping()
        except _UNAVAILABLE as error:
            raise QueueUnavailable from error
