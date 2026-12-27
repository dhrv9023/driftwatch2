"""Faults that the Phase 2 audits left untested (docs/phase-3/PLAN.md section 4, rows 4 to 12)."""

import asyncio
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import httpx
import pytest
import redis.exceptions
from driftwatch_api.app import create_app
from driftwatch_core.settings import Settings
from driftwatch_ingest.connections import make_async_redis, make_redis
from driftwatch_ingest.keys import GROUP, StreamKeys
from driftwatch_ingest.queue import RedisAcceptQueue
from proof import Senders, Stores, batches_of, event, ids, settings_for, until
from stack import PROJECT_ID, ROOT, Stack, WorkerProcess

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("empty_queue")]

FAST = {
    "retry_backoff_base_ms": "100",
    "retry_backoff_cap_ms": "1000",
    "pending_idle_ms": "1000",
    "outage_probe_interval_ms": "500",
}
NOT_AN_EVENT = '{"schema_version":"1.0"}'


@pytest.fixture
def own(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> Iterator[Stores]:
    """The shared stack with a stream of its own, so that counts belong to one test."""
    stores = Stores(
        settings_for(
            stack,
            monkeypatch,
            DRIFTWATCH_STREAM_PREFIX=f"driftwatch:f{secrets.token_hex(4)}",
            DRIFTWATCH_PROJECT_TOKEN_HASHES=stack.env["DRIFTWATCH_PROJECT_TOKEN_HASHES"],
        )
    )
    yield stores
    stores.close()


@contextmanager
def _worker(stack: Stack, stores: Stores, mode: str = "normal") -> Iterator[WorkerProcess]:
    process = WorkerProcess(stack, mode, stream_prefix=stores.settings.stream_prefix, **FAST)
    try:
        yield process
    finally:
        process.kill()


def _post(settings: Settings, keys: StreamKeys, stack: Stack, events: list[str]) -> httpx.Response:
    """Through the real API code, in this process, on the test's own stream."""

    async def up() -> bool:
        return True

    async def go() -> httpx.Response:
        queue = RedisAcceptQueue(make_async_redis(settings), keys)
        transport = httpx.ASGITransport(
            app=create_app(settings=settings, queue=queue, postgres_probe=up)
        )
        headers = {"Authorization": f"Bearer {stack.token}"}
        async with httpx.AsyncClient(
            transport=transport, base_url="http://in", headers=headers
        ) as c:
            return await c.post("/v1/events/batch", content="\n".join(events).encode())

    return asyncio.run(go())


def _queue(own: Stores, stack: Stack, events: list[str]) -> list[str]:
    assert _post(own.settings, own.keys, stack, events).status_code == 202
    return ids(events)


def _queue_poison(own: Stores) -> None:
    """An entry the API would never write. The worker refuses it at once."""
    fields: Any = {
        "v": "1",
        "event_id": "x",
        "received_at": "2026-12-25T10:00:00Z",
        "event": NOT_AN_EVENT,
    }
    own.redis.xadd(own.keys.events, fields)
    own.redis.hincrby(own.keys.stats, "accepted", 1)


def _pending(own: Stores) -> int:
    summary: Any = own.redis.xpending(own.keys.events, GROUP)
    return int(summary["pending"])


# ----- Redis refuses writes


@pytest.mark.parametrize("group_exists", [True, False])
def test_a_full_redis_is_drained_without_more_memory(
    stack: Stack, own: Stores, group_exists: bool
) -> None:
    """Redis refuses every counting command when it is full, so the worker must settle without."""
    events = [event(attributes={"pad": "x" * 200}) for _ in range(400)]
    if group_exists:  # A worker has run before.
        own.redis.xgroup_create(own.keys.events, GROUP, id="0", mkstream=True)
    _queue_poison(own)
    for start in range(0, 400, 50):
        _queue(own, stack, events[start : start + 50])
    original = str(own.redis.config_get("maxmemory")["maxmemory"])
    try:
        own.redis.config_set("maxmemory", "1")  # Refuses every command that may need memory.
        with pytest.raises(redis.exceptions.OutOfMemoryError):
            own.redis.incr("probe")
        refused = _post(own.settings, own.keys, stack, [event()])
        assert refused.status_code == 503
        assert refused.json()["errors"][0]["code"] == "backpressure"
        with _worker(stack, own) as worker:
            if group_exists:
                until(lambda: own.depth() == 1, what="drain", timeout=60)
                assert own.rows_for(ids(events)) == 400
                assert not own.counts().balanced  # Redis could not count yet.
            else:  # Creating the group needs memory, so the worker waits instead of dying.
                until(lambda: "redis_full" in worker.output(), what="the refusal", timeout=30)
            assert worker.process.poll() is None
            own.redis.config_set("maxmemory", original)
            until(lambda: own.depth() == 0, what="the rest", timeout=60)
            until(lambda: own.counts().balanced, what="the delayed counts", timeout=20)
    finally:
        own.redis.config_set("maxmemory", original)
    counts = own.counts()
    assert own.rows_for(ids(events)) == 400
    assert (counts.persisted, counts.duplicates_ignored, counts.dead_lettered) == (400, 0, 1)
    assert _pending(own) == 0


def test_a_refused_dead_letter_write_stops_nothing(stack: Stack, own: Stores) -> None:
    """The dead-letter key has the wrong type, so the move fails with a non-connection error."""
    own.redis.set(own.keys.dead, "not a stream")
    _queue_poison(own)
    with _worker(stack, own) as worker:
        until(lambda: "dead_letter_refused" in worker.output(), what="the refusal")
        healthy = _queue(own, stack, [event() for _ in range(5)])
        until(lambda: own.rows_for(healthy) == 5, what="the healthy events")
        assert worker.process.poll() is None
        assert _pending(own) == 1  # Kept, not lost.
        own.redis.delete(own.keys.dead)
        until(lambda: own.depth() == 0, what="the move")
    assert own.redis.xlen(own.keys.dead) == 1
    assert _pending(own) == 0  # The move also acknowledges.
    assert own.counts().balanced


def test_clients_keep_sending_through_a_redis_outage(stack: Stack, own: Stores) -> None:
    """Scenario 4 restarts Redis between sends; here 4 clients send while it is away."""
    events = [event() for _ in range(1_000)]
    senders = Senders(stack, clients=4, max_attempts=12)
    stores = Stores(own.settings.model_copy(update={"stream_prefix": "driftwatch:v1"}))
    # Named, because the fixture has put the test's own stream into the environment.
    worker = WorkerProcess(stack, stream_prefix="driftwatch:v1", **FAST)
    try:
        stack.compose("stop", "--timeout", "10", "redis")
        sending = threading.Thread(target=senders.run, args=(batches_of(events),))
        sending.start()
        time.sleep(4)
        assert sending.is_alive()
        assert not senders.accepted  # Nothing is confirmed while Redis is away.
        stack.up("redis")
        sending.join(timeout=120)
        assert not sending.is_alive()
        until(lambda: stores.depth() == 0, what="drain")
        assert senders.retried > 0
        assert senders.accepted
        assert stores.rows_for(senders.accepted) == len(senders.accepted)
        assert len(senders.accepted) + len(senders.failed) == 1_000
        assert stores.counts().balanced
    finally:
        worker.kill()
        stores.close()


def test_a_stale_redis_connection_is_replaced_without_an_error(own: Stores) -> None:
    """What the single retry is for: the pooled connection was closed by the server (F10)."""
    client = make_redis(own.settings)
    try:
        for _ in range(3):
            stale = client.client_id()
            own.redis.client_kill_filter(_id=str(stale))
            assert client.ping() is True
            assert client.client_id() != stale
    finally:
        client.close()


# ----- stopping


def test_a_stop_request_ends_the_wait_for_postgres(stack: Stack, own: Stores) -> None:
    """F9: the container was killed after its grace period; now the worker leaves by itself."""
    with _worker(stack, own) as worker:
        until(lambda: "worker_started" in worker.output(), what="the worker")
        stack.compose("stop", "--timeout", "10", "postgres")
        try:
            queued = _queue(own, stack, [event() for _ in range(20)])
            until(lambda: "postgres_unavailable" in worker.output(), what="the outage")
            began = time.monotonic()
            assert worker.stop() == 0
            assert time.monotonic() - began < 10
            assert own.depth() == 20  # Nothing was acknowledged.
        finally:
            stack.up("postgres")
    stack.wait_for("/readyz", "ready", timeout=60)
    with _worker(stack, own):
        until(lambda: own.depth() == 0, what="drain")
    assert own.rows_for(queued) == 20
    assert own.counts().balanced


def test_a_stop_request_between_commit_and_acknowledgement(stack: Stack, own: Stores) -> None:
    queued = _queue(own, stack, [event() for _ in range(50)])
    with _worker(stack, own, "stop-after-commit") as worker:
        assert worker.wait() == 0
    assert own.rows_for(queued) == 50
    assert (own.depth(), _pending(own)) == (0, 0)  # The batch in hand was finished.
    counts = own.counts()
    assert (counts.persisted, counts.duplicates_ignored) == (50, 0)
    assert counts.balanced


# ----- input that looks like SQL, and the usage example


@pytest.mark.parametrize(
    "name",
    [
        "'; DROP TABLE projects; --",
        "\"quoted\" and 'single'",
        "a\\' OR 1=1 --",
        "$1 %s %(x)s :name {0}",
        "back`tick; SELECT pg_sleep(9)",
        "\u2019\u02bc\uff07",
    ],
)
def test_quote_characters_are_stored_as_they_are(stack: Stack, own: Stores, name: str) -> None:
    fields = dict.fromkeys(("provider_name", "model_id", "model_version", "prompt_id"), name)
    text = event(**fields, prompt_version=name, attributes={"note": name})
    queued = _queue(own, stack, [text])
    with _worker(stack, own):
        until(lambda: own.depth() == 0, what="drain")
    assert own.rows_for(queued) == 1
    stored = json.loads(
        stack.psql(
            "SELECT json_build_array(m.provider_name, m.model_id, m.model_version, p.prompt_id,"  # noqa: S608
            " p.prompt_version, o.attributes->>'note') FROM request_observations o"
            " JOIN model_versions m ON m.id = o.model_version_id"
            f" JOIN prompt_versions p ON p.id = o.prompt_version_id WHERE event_id = '{queued[0]}'"
        )
    )
    assert stored == [name] * 6
    assert stack.psql("SELECT count(*) FROM projects") != "0"


def test_the_usage_example_works_against_the_stack(stack: Stack) -> None:
    before = int(stack.redis_cli("HGET", "driftwatch:v1:stats", "accepted") or 0)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}

    def run(token: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603 - this interpreter, a file of this repository
            [sys.executable, str(ROOT / "examples" / "send_one_event.py")],
            env=env | {"DW_TOKEN": token, "DW_API_URL": stack.api},
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    good = run(stack.token)
    assert (good.returncode, good.stdout.strip()) == (0, "queued 1, rejected 0")
    assert int(stack.redis_cli("HGET", "driftwatch:v1:stats", "accepted")) == before + 1
    bad = run("w" * 43)
    assert (bad.returncode, bad.stderr.strip()) == (1, "not delivered: unauthorized")
    assert stack.token not in good.stdout + good.stderr + bad.stdout + bad.stderr
    assert PROJECT_ID == "sample-rag"  # The project the example writes to.
