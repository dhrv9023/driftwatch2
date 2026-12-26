"""Dead letters lose their content after the retention time, and no entry is lost (ADR-0020 B10)."""

import json
import secrets
import threading
import time
from collections.abc import Iterator
from typing import Any

import pytest
import redis
from driftwatch_worker.worker import _DEAD_BATCH, Worker
from proof import Stores, event, settings_for
from stack import PROJECT_ID, Stack

pytestmark = pytest.mark.integration

DAY_MS = 86_400_000


@pytest.fixture
def own(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> Iterator[Stores]:
    stores = Stores(
        settings_for(
            stack,
            monkeypatch,
            DRIFTWATCH_STREAM_PREFIX=f"driftwatch:d{secrets.token_hex(4)}",
            DRIFTWATCH_CAPTURE_ALLOWLIST=json.dumps([PROJECT_ID]),
        )
    )
    yield stores
    stores.close()


def _worker(own: Stores) -> Worker:
    return Worker(own.settings, own.redis, own.engine)


def _dead(own: Stores, age_ms: int, text: str, number: int = 0) -> None:
    now: Any = own.redis.time()
    entry_id = f"{now[0] * 1000 - age_ms}-{number}"
    fields: Any = {"reason_code": "retries_exhausted", "event_id": "e", "event": text}
    own.redis.xadd(own.keys.dead, fields, id=entry_id)
    own.redis.hincrby(own.keys.stats, "dead_lettered", 1)
    own.redis.hincrby(own.keys.stats, "accepted", 1)


def _entries(own: Stores) -> list[dict[str, str]]:
    found: Any = own.redis.xrange(own.keys.dead)
    return [fields for _, fields in found]


def _with_content(canary: str) -> str:
    return event(content={"input_text": canary}, capture_allowlist=frozenset({PROJECT_ID}))


def test_only_old_dead_letters_lose_their_content(own: Stores) -> None:
    days = own.settings.content_retention_days
    old, young, broken = (secrets.token_hex(8) for _ in range(3))
    _dead(own, days * DAY_MS + 60_000, _with_content(old))
    _dead(own, days * DAY_MS + 30_000, '{"broken ' + broken)
    _dead(own, days * DAY_MS - 60_000, _with_content(young))
    _worker(own).apply_retention()
    entries = _entries(own)
    everything = json.dumps(entries)
    assert old not in everything
    assert broken not in everything
    assert young in everything
    assert len(entries) == 3
    assert {fields["reason_code"] for fields in entries} == {"retries_exhausted"}
    assert own.counts().balanced
    _worker(own).apply_retention()  # Again: nothing changes.
    assert _entries(own) == entries


def test_more_than_one_batch_with_entries_that_need_nothing(own: Stores) -> None:
    age = own.settings.content_retention_days * DAY_MS + 3_600_000
    canary = secrets.token_hex(8)
    for number in range(_DEAD_BATCH + 5):
        _dead(own, age, event(), number)
    _dead(own, age, _with_content(canary), _DEAD_BATCH + 5)
    worker = _worker(own)
    worker.apply_retention()
    assert canary in json.dumps(_entries(own))  # In the second batch.
    worker.apply_retention()
    assert canary not in json.dumps(_entries(own))
    assert own.counts().balanced


def test_workers_at_the_same_time_never_double_an_entry(own: Stores) -> None:
    age = own.settings.content_retention_days * DAY_MS + 3_600_000
    total = 3 * _DEAD_BATCH
    canary = secrets.token_hex(8)
    for number in range(total):
        _dead(own, age, _with_content(canary), number)
    workers = [_worker(own) for _ in range(4)]
    start = threading.Barrier(len(workers))

    def clear(worker: Worker) -> None:
        start.wait()
        deadline = time.monotonic() + 20
        while worker._next_retention <= time.time() and time.monotonic() < deadline:
            worker.apply_retention()

    threads = [threading.Thread(target=clear, args=(worker,)) for worker in workers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    entries = _entries(own)
    assert len(entries) == total
    assert canary not in json.dumps(entries)
    assert own.counts().balanced


def test_a_full_redis_loses_no_dead_letter(own: Stores) -> None:
    canary = secrets.token_hex(8)
    _dead(own, own.settings.content_retention_days * DAY_MS + 1000, _with_content(canary))
    before: Any = own.redis.xrange(own.keys.dead)
    original = str(own.redis.config_get("maxmemory")["maxmemory"])
    try:
        own.redis.config_set("maxmemory", "1")
        with pytest.raises(redis.exceptions.OutOfMemoryError):
            own.redis.incr("probe")
        worker = _worker(own)
        worker.apply_retention()
        assert own.redis.xrange(own.keys.dead) == before
    finally:
        own.redis.config_set("maxmemory", original)
    worker._next_retention = 0.0
    worker.apply_retention()
    assert canary not in json.dumps(_entries(own))
    assert own.counts().balanced


@pytest.mark.parametrize("allowed", [True, False])
def test_a_new_dead_letter_keeps_content_only_for_an_allowed_project(
    own: Stores, allowed: bool
) -> None:
    """The event was accepted while its project might capture; then the list may have changed."""
    canary = secrets.token_hex(8)
    worker = _worker(own)
    if not allowed:
        worker.settings = own.settings.model_copy(update={"capture_allowlist": frozenset()})
    fields: Any = {"event_id": "e", "event": _with_content(canary)}
    entry_id: Any = own.redis.xadd(own.keys.events, fields)
    own.redis.hincrby(own.keys.stats, "accepted", 1)
    worker._dead_letter(entry_id, fields, "retries_exhausted", 5)
    (moved,) = _entries(own)
    assert (canary in moved["event"]) is allowed
    assert json.loads(moved["event"])["request_id"] == "req-proof"
    assert own.counts().balanced
