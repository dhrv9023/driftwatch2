"""The Phase 2 proof scenarios (PLAN section 8.1), each recording its counts.

Run with ``uv run poe proof`` to write docs/evidence/phase-2/outputs/scenarios.json. All
figures are from one laptop and are not a benchmark claim.
"""

import asyncio
import json
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import httpx
import pytest
from driftwatch_api.app import create_app
from driftwatch_core.errors import ErrorCode, error_registry
from driftwatch_ingest.connections import make_async_redis
from driftwatch_ingest.keys import StreamKeys
from driftwatch_ingest.queue import RedisAcceptQueue
from proof import (
    Senders,
    Stores,
    batches_of,
    event,
    ids,
    percentiles,
    record,
    settings_for,
    stores,
    until,
)
from stack import Stack, WorkerProcess

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("empty_queue")]

FAST = {
    "retry_backoff_base_ms": "100",
    "pending_idle_ms": "1000",
    "outage_probe_interval_ms": "500",
}


def _status(code: ErrorCode) -> int:
    status = error_registry()[code].http_status
    assert status is not None
    return status


def _post(stack: Stack, path: str, body: bytes, token: str | None = None) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token if token is not None else stack.token}"}
    return httpx.post(stack.api + path, content=body, headers=headers, timeout=10)


def test_s01_happy_path(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> None:
    events = [event() for _ in range(2_000)]
    worker = WorkerProcess(stack, **FAST)
    try:
        with stores(stack, monkeypatch) as s:
            # The session stack is shared: an earlier test may have left entries unprocessed.
            until(lambda: s.depth() == 0, what="entries left by earlier tests")
            before = s.counts()
            senders = Senders(stack)
            senders.run(batches_of(events))
            until(lambda: s.depth() == 0, what="drain")
            after = s.counts()
            rows = s.rows_for(ids(events))
    finally:
        worker.kill()
    record(
        "01_happy_path",
        sent=2_000,
        accepted=len(senders.accepted),
        persisted_delta=after.persisted - before.persisted,
        rows=rows,
        balanced=after.balanced,
    )
    assert len(senders.accepted) == rows == 2_000
    assert after.persisted - before.persisted == 2_000
    assert after.balanced


def test_s02_duplicate_delivery(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> None:
    one = event()
    worker = WorkerProcess(stack, **FAST)
    try:
        with stores(stack, monkeypatch) as s:
            time.sleep(1)  # An earlier test may have used up the events of this second.
            before = s.counts()
            for _ in range(25):
                assert _post(stack, "/v1/events", one.encode()).status_code == 202
            until(lambda: s.depth() == 0, what="drain")
            # Forced redelivery: the same entry written to the stream again, as a replay would.
            fields = {"v": "1", "event_id": ids([one])[0], "received_at": "2026-12-23T00:00:00Z"}
            entry: Any = fields | {"event": one}
            s.redis.xadd(s.keys.events, entry)
            s.redis.hincrby(s.keys.stats, "accepted", 1)
            until(lambda: s.depth() == 0, what="drain after redelivery")
            after = s.counts()
            rows = s.rows_for(ids([one]))
    finally:
        worker.kill()
    duplicates = after.duplicates_ignored - before.duplicates_ignored
    record(
        "02_duplicate_delivery",
        deliveries=26,
        rows=rows,
        duplicates_counted=duplicates,
        balanced=after.balanced,
    )
    assert rows == 1
    assert duplicates == 25
    assert after.balanced


@pytest.mark.parametrize("mode", ["kill-before-commit", "kill-after-commit"])
def test_s03_worker_killed(stack: Stack, monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    events = [event() for _ in range(100)]
    with stores(stack, monkeypatch) as s:
        Senders(stack, clients=1).run(batches_of(events))
        doomed = WorkerProcess(stack, mode, **FAST)
        assert doomed.wait() == 17
        committed = s.rows_for(ids(events))
        rescuer = WorkerProcess(stack, **FAST)
        try:
            until(lambda: s.depth() == 0, what="reclaim and drain")
        finally:
            rescuer.kill()
        rows = s.rows_for(ids(events))
        balanced = s.counts().balanced
    record(f"03_{mode}", sent=100, rows_after_kill=committed, rows_final=rows, balanced=balanced)
    assert committed == (100 if mode == "kill-after-commit" else 0)
    assert rows == 100
    assert balanced


@pytest.mark.parametrize("variant", ["clean", "kill"])
def test_s04_redis_restart_under_load(
    stack: Stack, monkeypatch: pytest.MonkeyPatch, variant: str
) -> None:
    """P2-11 at the level of PLAN 8.2: 4 clients, 200 events/s for 20 s, restart after 8 s."""
    events = [event() for _ in range(4_000)]
    senders = Senders(stack, clients=4, max_attempts=12)
    worker = WorkerProcess(stack, **FAST)

    def restart() -> None:
        time.sleep(8)
        if variant == "clean":
            stack.compose("restart", "redis")
        else:
            stack.compose("kill", "redis")
            stack.compose("start", "redis")

    try:
        with stores(stack, monkeypatch) as s:
            before = s.counts()
            restarter = __import__("threading").Thread(target=restart)
            restarter.start()
            seconds = senders.run(batches_of(events), pace_s=1.0)  # 4 x 50 per second
            restarter.join()
            stack.wait_for("/readyz", "ready", timeout=60)
            until(lambda: s.depth() == 0, timeout=180, what="drain")
            after = s.counts()
            rows = s.rows_for(senders.accepted)
    finally:
        worker.kill()
    record(
        f"04_redis_restart_{variant}",
        sent=4_000,
        seconds=round(seconds, 1),
        accepted=len(senders.accepted),
        failed_after_retries=len(senders.failed),
        sdk_retries=senders.retried,
        accepted_rows=rows,
        accepted_delta=after.accepted - before.accepted,
        persisted_delta=after.persisted - before.persisted,
        duplicates_delta=after.duplicates_ignored - before.duplicates_ignored,
        balanced=after.balanced,
    )
    assert rows == len(senders.accepted)  # Every accepted event exactly once (UNIQUE: <= 1).
    assert after.balanced


def test_s04_aof_tail_simulation(monkeypatch: pytest.MonkeyPatch) -> None:
    """The honest failure case of D9: a lost AOF tail. A simulation, not a power-loss test."""
    with Stack(services=("redis", "postgres", "migrate", "api")) as own:
        events = [event() for _ in range(200)]
        senders = Senders(own, clients=1)
        senders.run(batches_of(events))
        own.compose("stop", "redis")
        script = (
            "f=$(ls /data/appendonlydir/*.incr.aof | tail -n 1); "
            'before=$(stat -c %s "$f"); truncate -s -3000 "$f"; echo "$before $(stat -c %s "$f")"'
        )
        sizes = own.compose("run", "--rm", "--no-deps", "--entrypoint", "sh", "redis", "-c", script)
        own.compose("start", "redis")
        until(lambda: own.get("/readyz")[0] == 200, timeout=60, what="redis back")
        with stores(own, monkeypatch) as s:
            in_stream = s.depth()
            counts = s.counts()
    missing = len(senders.accepted) - in_stream
    record(
        "04_aof_tail_simulation",
        label="SIMULATION: last 3000 bytes of the AOF removed while Redis was stopped",
        aof_bytes_before_after=sizes.strip(),
        client_accepted=len(senders.accepted),
        in_stream_after_restart=in_stream,
        missing=missing,
        server_counter_accepted=counts.accepted,
        server_identity_balanced=counts.balanced,
    )
    assert len(senders.accepted) == 200
    assert missing > 0  # The tail really was lost; only the client's count shows it.


def test_s05_redis_unavailable(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> None:
    with stores(stack, monkeypatch) as s:
        before = s.counts().accepted
    stack.compose("stop", "redis")
    try:
        began = time.perf_counter()
        response = _post(stack, "/v1/events", event().encode())
        answered_s = time.perf_counter() - began
        ready = stack.get("/readyz")
    finally:
        stack.compose("start", "redis")
    stack.wait_for("/readyz", "ready", timeout=60)
    after_ok = _post(stack, "/v1/events", event().encode()).status_code
    with stores(stack, monkeypatch) as s:
        after = s.counts().accepted
    body = response.json()
    record(
        "05_redis_unavailable",
        status=response.status_code,
        code=body["errors"][0]["code"],
        retry_after=response.headers.get("retry-after"),
        answered_s=round(answered_s, 2),
        readyz=list(ready),
        accepted_during_outage=after - before - 1,
        status_after_recovery=after_ok,
    )
    assert response.status_code == _status(ErrorCode.QUEUE_UNAVAILABLE)
    assert body["errors"][0]["code"] == "queue_unavailable" and body["accepted"] == 0
    assert ready[0] == 503 and ready[1]["state"] == "not_ready"
    assert answered_s < 5  # Fails fast; the SDK, not the server, does the retrying.
    assert after_ok == 202 and after - before == 1


def test_s06_postgres_down_60_seconds(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> None:
    worker = WorkerProcess(stack, **FAST)
    try:
        with stores(stack, monkeypatch) as s:
            before = s.counts()
            stack.compose("stop", "postgres")
            stack.wait_for("/readyz", "degraded")
            began = time.monotonic()
            sent: list[str] = []
            statuses: set[int] = set()
            while time.monotonic() - began < 60:
                batch = [event() for _ in range(50)]
                statuses.add(
                    _post(stack, "/v1/events/batch", "\n".join(batch).encode()).status_code
                )
                sent += batch
                time.sleep(2)
            backlog = s.depth()
            attempts_during = int(s.redis.hlen(s.keys.attempts))
            stack.compose("start", "postgres")
            stack.wait_for("/readyz", "ready", timeout=60)
            drain_began = time.monotonic()
            until(lambda: s.depth() == 0, timeout=180, what="drain")
            drain_s = time.monotonic() - drain_began
            after = s.counts()
            rows = s.rows_for(ids(sent))
    finally:
        worker.kill()
    record(
        "06_postgres_down_60s",
        sent=len(sent),
        statuses=sorted(statuses),
        backlog_at_60s=backlog,
        attempt_records_during_outage=attempts_during,
        drain_seconds=round(drain_s, 1),
        rows=rows,
        dead_lettered_delta=after.dead_lettered - before.dead_lettered,
        balanced=after.balanced,
    )
    assert statuses == {202}
    assert backlog >= len(sent)
    assert attempts_during == 0
    assert rows == len(sent)
    assert after.dead_lettered == before.dead_lettered
    assert after.balanced


def test_s07_backpressure_never_trims(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> None:
    """P2-10: workers stopped, a small guard exceeded; nothing removed; accepts resume.

    The API runs in this process against the stack's Redis, on its own stream prefix, so that
    the guard can be small without changing the containers.
    """
    prefix = f"driftwatch:p210{secrets.token_hex(3)}"
    settings = settings_for(
        stack,
        monkeypatch,
        DRIFTWATCH_STREAM_PREFIX=prefix,
        DRIFTWATCH_STREAM_MAX_ENTRIES="200",
        # Not under test here: 800 events can fall into one second when the drain is fast.
        DRIFTWATCH_RATE_LIMIT_EVENTS_PER_SECOND="100000",
        DRIFTWATCH_PROJECT_TOKEN_HASHES=stack.env["DRIFTWATCH_PROJECT_TOKEN_HASHES"],
    )
    keys = StreamKeys.from_prefix(prefix)

    async def up() -> bool:
        return True

    async def scenario() -> dict[str, Any]:
        app = create_app(
            settings=settings,
            queue=RedisAcceptQueue(make_async_redis(settings), keys),
            postgres_probe=up,
        )
        transport = httpx.ASGITransport(app=app)
        headers = {"Authorization": f"Bearer {stack.token}"}
        queued: list[str] = []
        codes: list[str] = []
        async with httpx.AsyncClient(
            transport=transport, base_url="http://in", headers=headers
        ) as c:
            for _ in range(8):  # 400 events offered against a guard of 200
                batch = [event() for _ in range(50)]
                r = await c.post("/v1/events/batch", content="\n".join(batch).encode())
                if r.status_code == 202:
                    queued += batch
                else:
                    codes.append(r.json()["errors"][0]["code"])
        return {"queued": queued, "codes": codes}

    result = asyncio.run(scenario())
    s = Stores(settings)
    try:
        in_stream = s.depth()
        entries: Any = s.redis.xrange(keys.events)
        stored_ids = {f["event_id"] for _, f in entries}
        worker = WorkerProcess(stack, stream_prefix=prefix, **FAST)
        try:
            until(lambda: s.depth() == 0, what="drain")
        finally:
            worker.kill()
        resumed = asyncio.run(scenario())
        counts = s.counts()
    finally:
        s.close()
    record(
        "07_backpressure",
        guard=200,
        offered=400,
        queued=len(result["queued"]),
        refusals=result["codes"],
        in_stream_with_workers_stopped=in_stream,
        queued_after_drain=len(resumed["queued"]),
        balanced=counts.balanced,
    )
    assert result["codes"] and set(result["codes"]) == {"backpressure"}
    assert in_stream == len(result["queued"])  # Nothing trimmed.
    assert stored_ids == set(ids(result["queued"]))
    assert set(resumed["codes"]) <= {"backpressure"}
    assert len(resumed["queued"]) >= 200
    assert counts.balanced


def test_s08_poison_event(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> None:
    good = [event() for _ in range(49)]
    poison = event(attributes={"note": "x\u0000y"})
    worker = WorkerProcess(stack, **FAST)
    try:
        with stores(stack, monkeypatch) as s:
            before = s.counts()
            assert (
                _post(stack, "/v1/events/batch", "\n".join([*good, poison]).encode()).status_code
                == 202
            )
            until(lambda: s.depth() == 0, what="drain")
            after = s.counts()
            rows_good = s.rows_for(ids(good))
            dead: Any = s.redis.xrevrange(s.keys.dead, count=1)
            last = dead[0][1]
    finally:
        worker.kill()
    record(
        "08_poison",
        good=49,
        rows_good=rows_good,
        dead_letter_reason=last["reason_code"],
        attempts=last["attempts"],
        dead_lettered_delta=after.dead_lettered - before.dead_lettered,
    )
    assert rows_good == 49
    assert last["reason_code"] == "persistence_constraint_violation"
    assert last["attempts"] == "5"
    assert last["event_id"] == ids([poison])[0]
    assert after.dead_lettered - before.dead_lettered == 1


def _invalid_cases(canary: str) -> dict[str, bytes]:
    base = json.loads(event())

    def body(**changes: Any) -> bytes:
        return json.dumps({k: v for k, v in (base | changes).items() if v is not None}).encode()

    return {
        "malformed_json": b'{"canary": "' + canary.encode(),
        "unsupported_schema_version": body(schema_version="9.9", request_id=canary),
        "missing_field": body(request_id=None, operation=canary),
        "invalid_type": body(duration_ms=canary),
        "invalid_value": body(status=canary),
        "unknown_field": body(**{canary: 1}),
        "conditional_field_violation": body(status="error", request_id=canary),
        "attributes_limit_exceeded": body(attributes={f"k{n}": canary for n in range(200)}),
        "content_capture_disabled": body(content={"input_text": canary}),
        "payload_too_large": b"x" * 1_100_000,
    }


def test_s09_invalid_inputs(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> None:
    canary = "canary" + secrets.token_hex(10)
    seen: dict[str, Any] = {}
    for expected, payload in _invalid_cases(canary).items():
        r = _post(stack, "/v1/events", payload)
        item = r.json()
        errors = item.get("errors") or item["results"][0]["errors"]
        codes = {e["code"] for e in errors}
        seen[expected] = [r.status_code, sorted(codes)]
        assert expected in codes, expected
        assert r.status_code == _status(ErrorCode(errors[0]["code"])), expected
        assert canary not in r.text, expected
    big = "\n".join(event() for _ in range(51)).encode()
    r = _post(stack, "/v1/events/batch", big)
    seen["batch_too_large"] = [r.status_code, r.json()["errors"][0]["code"]]
    assert r.status_code == _status(ErrorCode.BATCH_TOO_LARGE)
    r = _post(stack, "/v1/events", event().encode(), token=canary)
    seen["unauthorized"] = [r.status_code, r.json()["errors"][0]["code"]]
    assert r.status_code == _status(ErrorCode.UNAUTHORIZED) and canary not in r.text
    limited = None
    deadline = time.monotonic() + 5
    # The limit is 500 events in one second. One new connection per batch is too slow to pass it
    # reliably on the home laptop, so four senders keep their connections.
    headers = {"Authorization": f"Bearer {stack.token}"}
    with httpx.Client(headers=headers, timeout=10) as client, ThreadPoolExecutor(4) as senders:
        while limited is None and time.monotonic() < deadline:
            batches = ["\n".join(event() for _ in range(50)).encode() for _ in range(4)]
            answers = senders.map(
                lambda body: client.post(stack.api + "/v1/events/batch", content=body), batches
            )
            limited = next((r for r in list(answers) if r.status_code == 429), None)
    assert limited is not None
    seen["rate_limited"] = [
        limited.status_code,
        limited.json()["errors"][0]["code"],
        limited.headers.get("retry-after"),
    ]
    time.sleep(int(limited.headers.get("retry-after", "1")) + 1)  # Leave the window empty.
    # And the queue: a worker of the next test would store these accepted events first.
    worker = WorkerProcess(stack, **FAST)
    try:
        with stores(stack, monkeypatch) as s:
            until(lambda: s.depth() == 0, what="drain")
    finally:
        worker.kill()
    logs = stack.compose("logs", "--no-color", "api")
    record(
        "09_invalid_inputs",
        cases=seen,
        canary_in_api_logs=canary in logs,
        note="queue_unavailable: scenario 05; backpressure: scenario 07; dead-letter codes: 08",
    )
    assert canary not in logs


def test_s10_privacy_canaries(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> None:
    """Capture off: canary content and names never reach logs, metrics, errors, streams, DB.

    A canary in an attribute *value* of an accepted event is stored by design (attributes are
    not content); it is checked to be absent from logs, metrics and error bodies only.
    """
    content, name, value, attr = (f"canary{k}{secrets.token_hex(8)}" for k in "cnva")
    worker = WorkerProcess(stack, **FAST)
    bodies = []
    try:
        base = json.loads(event())
        for payload in (
            base | {"content": {"input_text": content, "output_text": content}},
            base | {name: "x"},
            base | {"status": value},
        ):
            bodies.append(_post(stack, "/v1/events", json.dumps(payload).encode()).text)
        accepted = event(attributes={"note": attr})
        assert _post(stack, "/v1/events", accepted.encode()).status_code == 202
        with stores(stack, monkeypatch) as s:
            until(lambda: s.rows_for(ids([accepted])) == 1, what="the accepted row")
            stream = json.dumps(s.redis.xrange(s.keys.events)) + json.dumps(
                s.redis.xrange(s.keys.dead)
            )
    finally:
        worker.stop()
    dump = stack.compose(
        "exec", "-T", "postgres", "pg_dump", "-U", "driftwatch", "--data-only", "driftwatch"
    )
    api_logs = stack.compose("logs", "--no-color", "api")
    worker_logs = worker.output()
    metrics = httpx.get(stack.api + "/metrics", timeout=10).text
    surfaces = {
        "error_bodies": "\n".join(bodies),
        "api_logs": api_logs,
        "worker_logs": worker_logs,
        "api_metrics": metrics,
        "streams": stream,
        "database": dump,
    }
    found = {
        surface: [
            k
            for k, c in (
                ("content", content),
                ("name", name),
                ("value", value),
                ("attribute", attr),
            )
            if c in textual
        ]
        for surface, textual in surfaces.items()
    }
    record(
        "10_privacy",
        canaries_found_by_surface=found,
        note="database/attribute is expected: an attribute value of an accepted event is stored "
        "by design; content, field names and unknown values must be found nowhere",
    )
    assert found == {
        "error_bodies": [],
        "api_logs": [],
        "worker_logs": [],
        "api_metrics": [],
        "streams": [],
        "database": ["attribute"],
    }


@pytest.mark.parametrize("workers", [1, 2])
def test_s11_load_run(monkeypatch: pytest.MonkeyPatch, workers: int) -> None:
    """10,000 events, 4 clients, batches of 50. Laptop scale; not a benchmark claim."""
    with Stack(rate_limit=1_000_000) as own:
        events = [event() for _ in range(10_000)]
        running = [WorkerProcess(own) for _ in range(workers)]
        samples: list[int] = []
        try:
            with stores(own, monkeypatch) as s:
                stop = __import__("threading").Event()

                def sample() -> None:
                    while not stop.is_set():
                        samples.append(s.depth())
                        stop.wait(0.5)

                sampler = __import__("threading").Thread(target=sample)
                sampler.start()
                senders = Senders(own, clients=4)
                seconds = senders.run(batches_of(events))
                drain_began = time.monotonic()
                until(lambda: s.depth() == 0, timeout=300, what="drain")
                drained = time.monotonic() - drain_began
                stop.set()
                sampler.join()
                lag = s.lag_ms(senders.accepted)
                rows = s.rows_for(senders.accepted)
        finally:
            for w in running:
                w.kill()
    record(
        f"11_load_{workers}_worker",
        events=10_000,
        clients=4,
        batch=50,
        workers=workers,
        accept_seconds=round(seconds, 1),
        accept_events_per_second=round(10_000 / seconds, 1),
        batch_latency_ms=percentiles(senders.latencies_ms),
        queue_depth_max=max(samples),
        queue_depth_samples=len(samples),
        drain_after_last_accept_s=round(drained, 1),
        worker_lag_ms=percentiles(lag),
        rows=rows,
        caveat="one laptop, rate limit raised for this run; not a benchmark",
    )
    assert rows == len(senders.accepted) == 10_000
