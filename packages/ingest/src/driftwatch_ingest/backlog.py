"""The state of the queue, read from Redis itself (gate P4-6; ADR-0020 D1 to D3).

The API reads it, not the worker, so that the backlog stays visible while the worker is down or
waits for PostgreSQL (ADR-0015).
"""

from dataclasses import dataclass
from typing import Any

import redis.asyncio
import redis.exceptions

from driftwatch_ingest.keys import GROUP, StreamKeys


@dataclass(frozen=True, slots=True)
class Backlog:
    entries: int  # In the stream: not acknowledged, because the worker deletes what it finishes.
    pending: int  # Of these, delivered to a worker.
    oldest_age_s: float  # Of the oldest entry; 0 for an empty stream.
    dead_letters: int

    @property
    def undelivered(self) -> int:
        return max(0, self.entries - self.pending)


async def read_backlog(client: redis.asyncio.Redis, keys: StreamKeys) -> Backlog:
    """Raises a RedisError when Redis does not answer or refuses."""
    async with client.pipeline(transaction=False) as pipe:
        pipe.xlen(keys.events)
        pipe.xpending(keys.events, GROUP)
        pipe.xrange(keys.events, count=1)
        pipe.time()
        pipe.xlen(keys.dead)
        replies: Any = await pipe.execute(raise_on_error=False)
    entries, summary, first, now, dead = replies
    if isinstance(summary, redis.exceptions.ResponseError) and _no_group(summary):
        summary = {"pending": 0}  # No worker has ever started.
    for reply in (entries, summary, first, now, dead):
        if isinstance(reply, Exception):
            raise reply
    oldest = 0.0
    if first:
        written_ms = int(first[0][0].partition("-")[0])  # An entry id starts with its time.
        oldest = max(0.0, now[0] + now[1] / 1e6 - written_ms / 1000)
    return Backlog(int(entries), int(summary["pending"]), oldest, int(dead))


def _no_group(error: redis.exceptions.ResponseError) -> bool:
    # redis-py has no class of its own for this answer.
    return str(error).startswith("NOGROUP")
