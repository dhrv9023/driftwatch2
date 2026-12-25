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
# Under appendfsync everysec a wait lasts up to about one second (measured on 8.12.2).
_WAITAOF_TIMEOUT_MS: Final = 3000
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


def refused_for_memory(error: BaseException) -> bool:
    """Whether Redis refused a command because it is out of memory.

    redis-py removes the "OOM" code from the message, so the class is the reliable sign (ADR-0018
    addendum 2026-12-23). A proxy or another client version may deliver the same refusal as a
    plain error that still carries the code.
    """
    return isinstance(error, redis.exceptions.OutOfMemoryError) or (
        isinstance(error, redis.exceptions.RedisError) and str(error).startswith("OOM ")
    )


class AcceptQueue(Protocol):
    async def enqueue(self, events: Sequence[QueuedEvent]) -> None:
        """Append the events in one transaction, and count them. All or none."""
        ...

    async def depth(self) -> int:
        """Entries that no worker has acknowledged (acknowledged entries are deleted)."""
        ...

    async def take_rate(self, project: str, count: int, limit: int, second: int) -> bool:
        """Count ``count`` events against the project's window. False if that exceeds ``limit``.

        Raises QueueFull when Redis has no memory left to count with.
        """
        ...

    async def ping(self) -> None:
        """Raises QueueUnavailable when Redis cannot be reached."""
        ...


class RedisAcceptQueue:
    def __init__(
        self, client: redis.asyncio.Redis, keys: StreamKeys, *, wait_for_fsync: bool = False
    ) -> None:
        self._redis = client
        self._keys = keys
        self._wait_for_fsync = wait_for_fsync

    async def enqueue(self, events: Sequence[QueuedEvent]) -> None:
        if not events:
            return
        try:
            if self._wait_for_fsync:
                await self._enqueue_and_wait(events)
                return
            async with self._redis.pipeline(transaction=True) as pipe:
                for event in events:
                    pipe.xadd(self._keys.events, encode(event))  # type: ignore[arg-type]
                pipe.hincrby(self._keys.stats, "accepted", len(events))
                await pipe.execute()
        except _UNAVAILABLE as error:
            raise QueueUnavailable from error
        except redis.exceptions.RedisError as error:
            if refused_for_memory(error):  # Nothing was written; nothing is logged here.
                raise QueueFull from error
            raise

    async def _enqueue_and_wait(self, events: Sequence[QueuedEvent]) -> None:
        """The same transaction, then WAITAOF on the same connection (ADR-0018 D9, policy B).

        WAITAOF covers only the writes of its own connection, and a transactional pipeline
        releases its connection at once. So MULTI, the writes, EXEC and WAITAOF go as one
        non-transactional pipeline: one connection, one round trip (verified on 8.12.2).
        """
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.execute_command("MULTI")
            for event in events:
                fields = [item for pair in encode(event).items() for item in pair]
                pipe.execute_command("XADD", self._keys.events, "*", *fields)
            pipe.execute_command("HINCRBY", self._keys.stats, "accepted", len(events))
            pipe.execute_command("EXEC")
            pipe.execute_command("WAITAOF", 1, 0, _WAITAOF_TIMEOUT_MS)
            replies = await pipe.execute()
        if not isinstance(replies[-2], list):  # EXEC did not run the transaction.
            raise QueueUnavailable
        # [local fsynced, replicas]. Unconfirmed means the client must not be told "queued";
        # its retry is safe because the worker ignores a repeated event_id.
        if int(replies[-1][0]) < 1:
            raise QueueUnavailable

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
        except redis.exceptions.RedisError as error:
            # Counting needs memory as well, and it comes before the write (ADR-0019 D21). Every
            # other refusal is a fault of this service or its set-up and stays an internal error.
            if refused_for_memory(error):
                raise QueueFull from error
            raise
        return True

    async def ping(self) -> None:
        try:
            await self._redis.ping()
        except _UNAVAILABLE as error:
            raise QueueUnavailable from error
