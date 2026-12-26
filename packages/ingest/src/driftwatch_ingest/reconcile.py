"""Reconciliation counts (ADR-0018 D16). Read-only: it never changes Redis or PostgreSQL."""

from dataclasses import asdict, dataclass

import redis
from sqlalchemy import Engine, func, select

from driftwatch_ingest.keys import GROUP, StreamKeys
from driftwatch_ingest.store import request_observations


@dataclass(frozen=True, slots=True)
class Counts:
    accepted: int
    in_stream: int
    pending: int
    persisted: int
    duplicates_ignored: int
    dead_lettered: int
    dead_letter_stream: int
    rows: int | None  # None when PostgreSQL could not be read.

    @property
    def balanced(self) -> bool:
        """Every accepted entry is in the stream, stored, a duplicate, or dead-lettered, and
        every dead-lettered one is still in its stream, which nothing trims (ADR-0020 B9)."""
        settled = self.in_stream + self.persisted + self.duplicates_ignored + self.dead_lettered
        return self.accepted == settled and self.dead_letter_stream == self.dead_lettered

    def as_dict(self) -> dict[str, object]:
        return asdict(self) | {"balanced": self.balanced}


def read_counts(client: redis.Redis, keys: StreamKeys, engine: Engine | None) -> Counts:
    with client.pipeline(transaction=True) as pipe:  # One moment, also while a worker runs.
        pipe.hgetall(keys.stats)
        pipe.xlen(keys.events)
        pipe.xlen(keys.dead)
        raw, in_stream, dead = pipe.execute()
    stats = {k: int(v) for k, v in raw.items()}
    try:
        summary = client.xpending(keys.events, GROUP)
        pending = int(summary["pending"])
    except redis.exceptions.ResponseError:  # No group yet: nothing was ever delivered.
        pending = 0
    rows = None
    if engine is not None:
        with engine.connect() as connection:
            rows = int(
                connection.execute(
                    select(func.count()).select_from(request_observations)
                ).scalar_one()
            )
    return Counts(
        accepted=stats.get("accepted", 0),
        in_stream=int(in_stream),
        pending=pending,
        persisted=stats.get("persisted", 0),
        duplicates_ignored=stats.get("duplicates_ignored", 0),
        dead_lettered=stats.get("dead_lettered", 0),
        dead_letter_stream=int(dead),
        rows=rows,
    )
