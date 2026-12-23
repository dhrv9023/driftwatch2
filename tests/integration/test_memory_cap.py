"""The Redis memory cap reaches the client as 503 `backpressure`, never 500 (ADR-0018 D10).

Found by the Phase 2 closing audit: the refusal Redis sends when it is out of memory was
returned as 500 `internal`. The cap is lowered with CONFIG SET for this test only and restored
afterwards, because Compose fixes it at 768 MB and filling that would take minutes.
"""

import asyncio
import json
import re
import secrets
from typing import Any

import httpx
import pytest
from driftwatch_api.app import create_app
from driftwatch_ingest.connections import make_async_redis
from driftwatch_ingest.keys import StreamKeys
from driftwatch_ingest.queue import RedisAcceptQueue
from proof import Stores, event, ids, record, settings_for, until
from stack import Stack, WorkerProcess

pytestmark = pytest.mark.integration

FAST = {
    "retry_backoff_base_ms": "100",
    "pending_idle_ms": "1000",
    "outage_probe_interval_ms": "500",
}
HEADROOM_BYTES = 6 * 1024 * 1024


def _large_event() -> str:
    """About 135 KB. Citations are identifiers, so any project may send them (ADR-0017 A3)."""
    document = json.loads(event())
    document["content"] = {"citations": [{"source_id": "\U00010400" * 126 + "ab"}] * 256}
    return json.dumps(document, ensure_ascii=False)


def test_a_full_redis_answers_backpressure_not_500(
    stack: Stack, monkeypatch: pytest.MonkeyPatch
) -> None:
    prefix = f"driftwatch:mem{secrets.token_hex(3)}"
    settings = settings_for(
        stack,
        monkeypatch,
        DRIFTWATCH_STREAM_PREFIX=prefix,
        DRIFTWATCH_PROJECT_TOKEN_HASHES=stack.env["DRIFTWATCH_PROJECT_TOKEN_HASHES"],
    )
    keys = StreamKeys.from_prefix(prefix)
    s = Stores(settings)
    original = str(s.redis.config_get("maxmemory")["maxmemory"])
    used = int(s.redis.info("memory")["used_memory"])

    async def up() -> bool:
        return True

    async def fill() -> dict[str, Any]:
        app = create_app(
            settings=settings,
            queue=RedisAcceptQueue(make_async_redis(settings), keys),
            postgres_probe=up,
        )
        headers = {"Authorization": f"Bearer {stack.token}"}
        statuses: list[int] = []
        codes: list[str] = []
        queued: list[str] = []
        depth_at_first_refusal = -1
        retry_after: str | None = None
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://in", headers=headers
        ) as c:
            for _ in range(200):
                batch = [_large_event() for _ in range(6)]
                r = await c.post("/v1/events/batch", content="\n".join(batch).encode())
                statuses.append(r.status_code)
                if r.status_code == 202:
                    queued += batch
                    continue
                codes.append(r.json()["errors"][0]["code"])
                if depth_at_first_refusal < 0:
                    depth_at_first_refusal = s.depth()
                    retry_after = r.headers.get("retry-after")
                if len(codes) >= 5:
                    break
        return {
            "statuses": statuses,
            "codes": codes,
            "queued": queued,
            "depth_at_first_refusal": depth_at_first_refusal,
            "retry_after": retry_after,
        }

    try:
        s.redis.config_set("maxmemory", str(used + HEADROOM_BYTES))
        s.redis.config_set("maxmemory-policy", "noeviction")
        result = asyncio.run(fill())
        depth_after_refusals = s.depth()
    finally:
        s.redis.config_set("maxmemory", original)
    try:
        record(
            "12_memory_cap",
            maxmemory_headroom_bytes=HEADROOM_BYTES,
            large_event_bytes=len(_large_event().encode()),
            requests=len(result["statuses"]),
            queued_events=len(result["queued"]),
            refusals=result["codes"],
            status_500=result["statuses"].count(500),
            stream_depth_at_first_refusal=result["depth_at_first_refusal"],
            stream_depth_after_refusals=depth_after_refusals,
        )
        assert 500 not in result["statuses"]
        assert result["codes"], "the cap was never reached; raise the number of events"
        assert set(result["codes"]) == {"backpressure"}
        assert result["retry_after"] == "1"
        assert result["queued"], "nothing was queued before the cap"
        # Refusals removed nothing and added nothing.
        assert result["depth_at_first_refusal"] == len(result["queued"])
        assert depth_after_refusals == len(result["queued"])
        # Draining makes room, and accepts resume.
        worker = WorkerProcess(stack, stream_prefix=prefix, **FAST)
        try:
            until(lambda: s.depth() == 0, what="drain", timeout=120)
        finally:
            worker.kill()
        assert s.rows_for(ids(result["queued"])) == len(result["queued"])
        again = asyncio.run(_one_more(settings, keys, stack))
        assert again == 202
    finally:
        s.redis.config_set("maxmemory", original)
        assert re.fullmatch(r"\d+", str(s.redis.config_get("maxmemory")["maxmemory"]))
        s.close()


async def _one_more(settings: Any, keys: StreamKeys, stack: Stack) -> int:
    async def up() -> bool:
        return True

    app = create_app(
        settings=settings,
        queue=RedisAcceptQueue(make_async_redis(settings), keys),
        postgres_probe=up,
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://in",
        headers={"Authorization": f"Bearer {stack.token}"},
    ) as c:
        r = await c.post("/v1/events", content=event().encode())
        return r.status_code
