"""Helpers for the Phase 2 proof scenarios (PLAN section 8.1). Standard library plus our packages.

Each scenario records what it measured with ``record``; at the end of the session the records
are written to the file named by DW_PROOF_OUTPUT (``poe proof`` sets it), else nowhere.
"""

import json
import os
import statistics
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
import redis
from driftwatch_core.settings import Settings, load_settings
from driftwatch_ingest.connections import make_engine, make_redis
from driftwatch_ingest.keys import StreamKeys
from driftwatch_ingest.reconcile import Counts, read_counts
from driftwatch_sdk import Client, DeliveryError, build_event
from sqlalchemy import Engine, bindparam, text
from stack import PROJECT_ID, Stack

RESULTS: dict[str, dict[str, Any]] = {}


def record(scenario: str, **values: Any) -> None:
    RESULTS[scenario] = RESULTS.get(scenario, {}) | values


def write_results() -> None:
    target = os.environ.get("DW_PROOF_OUTPUT")
    if target and RESULTS:
        payload = {"evidence_kind": "fixture", "scenarios": dict(sorted(RESULTS.items()))}
        Path(target).write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")


def event(**fields: Any) -> str:
    fields.setdefault("request_id", "req-proof")
    return build_event(project_id=PROJECT_ID, operation="chat.answer", **fields)


def ids(events: list[str]) -> list[str]:
    return [json.loads(e)["event_id"] for e in events]


def settings_for(stack: Stack, monkeypatch: pytest.MonkeyPatch, **extra: str) -> Settings:
    for name, value in (stack.settings_env() | extra).items():
        monkeypatch.setenv(name, value)
    return load_settings(env_file=None)


class Stores:
    """Redis and PostgreSQL of one stack, reached from the host."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.redis: redis.Redis = make_redis(settings)
        self.engine: Engine = make_engine(settings)
        self.keys = StreamKeys.from_prefix(settings.stream_prefix)

    def close(self) -> None:
        self.redis.close()
        self.engine.dispose()

    def counts(self) -> Counts:
        return read_counts(self.redis, self.keys, self.engine)

    def depth(self) -> int:
        return int(self.redis.xlen(self.keys.events))

    def rows_for(self, event_ids: list[str]) -> int:
        query = text(
            "SELECT count(*) FROM request_observations WHERE event_id = ANY(:ids)"
        ).bindparams(bindparam("ids"))
        with self.engine.connect() as connection:
            return int(
                connection.execute(query, {"ids": [uuid.UUID(i) for i in event_ids]}).scalar_one()
            )

    def lag_ms(self, event_ids: list[str]) -> list[float]:
        """ingested_at minus received_at, per stored event: the worker's lag."""
        query = text(
            "SELECT extract(epoch FROM ingested_at - received_at) * 1000"
            " FROM request_observations WHERE event_id = ANY(:ids)"
        ).bindparams(bindparam("ids"))
        with self.engine.connect() as connection:
            rows = connection.execute(query, {"ids": [uuid.UUID(i) for i in event_ids]})
            return [float(value) for (value,) in rows]


@contextmanager
def stores(stack: Stack, monkeypatch: pytest.MonkeyPatch, **extra: str) -> Iterator[Stores]:
    opened = Stores(settings_for(stack, monkeypatch, **extra))
    try:
        yield opened
    finally:
        opened.close()


def until(check: Callable[[], bool], timeout: float = 120, what: str = "condition") -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.25)
    raise TimeoutError(what)


def percentiles(values: list[float]) -> dict[str, float]:
    if not values:
        return {}
    ordered = sorted(values)

    def at(share: float) -> float:
        return round(ordered[min(len(ordered) - 1, round(share * (len(ordered) - 1)))], 1)

    return {"p50": round(statistics.median(ordered), 1), "p95": at(0.95), "p99": at(0.99)}


class Senders:
    """N client threads sending batches through the SDK, keeping the IDs of what was accepted."""

    def __init__(self, stack: Stack, clients: int = 4, max_attempts: int = 10) -> None:
        self.stack = stack
        self.clients = clients
        self.max_attempts = max_attempts
        self.accepted: list[str] = []
        self.failed: list[str] = []
        self.latencies_ms: list[float] = []
        self.retried = 0
        self._lock = threading.Lock()

    def run(self, batches: list[list[str]], pace_s: float = 0.0) -> float:
        """Send all batches; each client waits ``pace_s`` between its batches. Returns seconds."""
        shares = [batches[i :: self.clients] for i in range(self.clients)]

        def client(share: list[list[str]]) -> None:
            with Client(
                self.stack.api, self.stack.token, max_attempts=self.max_attempts, timeout_s=10
            ) as sdk:
                for batch in share:
                    began = time.perf_counter()
                    try:
                        result = sdk.send_batch(batch)
                        queued = [
                            batch[item["index"]]
                            for item in result.results
                            if item["state"] == "queued"
                        ]
                        with self._lock:
                            self.accepted += ids(queued)
                            self.latencies_ms.append((time.perf_counter() - began) * 1000)
                    except DeliveryError:
                        with self._lock:
                            self.failed += batch
                    if pace_s:
                        time.sleep(max(0.0, pace_s - (time.perf_counter() - began)))
                with self._lock:
                    self.retried += sdk.counters.retried

        threads = [threading.Thread(target=client, args=(share,)) for share in shares]
        began = time.perf_counter()
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return time.perf_counter() - began


def batches_of(events: list[str], size: int = 50) -> list[list[str]]:
    return [events[i : i + size] for i in range(0, len(events), size)]
