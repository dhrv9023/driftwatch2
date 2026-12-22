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
        """Every accepted entry is in the stream, stored, a duplicate, or dead-lettered."""
        settled = self.in_stream + self.persisted + self.duplicates_ignored + self.dead_lettered
        return self.accepted == settled

    def as_dict(self) -> dict[str, object]:
        return asdict(self) | {"balanced": self.balanced}


def read_counts(client: redis.Redis, keys: StreamKeys, engine: Engine | None) -> Counts:
    stats = {k: int(v) for k, v in client.hgetall(keys.stats).items()}
    in_stream = int(client.xlen(keys.events))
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
        in_stream=in_stream,
        pending=pending,
        persisted=stats.get("persisted", 0),
        duplicates_ignored=stats.get("duplicates_ignored", 0),
        dead_lettered=stats.get("dead_lettered", 0),
        dead_letter_stream=int(client.xlen(keys.dead)),
        rows=rows,
    )
