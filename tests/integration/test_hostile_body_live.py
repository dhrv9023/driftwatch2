"""A hostile body at the per-event limit does not stall the running API (F2, ADR-0018 D4, D20).

The validator runs on the API's event loop. With the previous nesting scan a 32 KB body stalled
/livez for 3 s on the audit machine and a 256 KiB body would have stalled it for minutes.
"""

import json
import threading
import time
import urllib.error
import urllib.request

import pytest
from proof import record
from stack import Stack

pytestmark = pytest.mark.integration

PER_EVENT_LIMIT = 262_144
# The new scanner answers in about 0.02 s here. The bounds leave room for a slow CI runner and
# are still far below what the old code needed (about 4 minutes for the body, 3 s for /livez
# already at 32 KB).
LIVEZ_BOUND_S = 1.0
ANSWER_BOUND_S = 5.0


def _hostile(size: int) -> bytes:
    return ('{"a": "' + '\\"' * ((size - 7) // 2)).ljust(size).encode()


def _post(stack: Stack, path: str, body: bytes) -> tuple[int, dict[str, object], float]:
    request = urllib.request.Request(  # noqa: S310 - loopback URL of the test stack
        stack.api + path,
        data=body,
        headers={"Authorization": f"Bearer {stack.token}", "Content-Type": "application/json"},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
            return response.status, json.loads(response.read()), time.perf_counter() - started
    except urllib.error.HTTPError as error:
        with error:
            return error.code, json.loads(error.read()), time.perf_counter() - started


def test_hostile_bodies_do_not_stall_livez(stack: Stack) -> None:
    latencies: list[float] = []
    stop = threading.Event()

    def poll() -> None:
        while not stop.is_set():
            started = time.perf_counter()
            status, _ = stack.get("/livez")
            latencies.append(time.perf_counter() - started)
            assert status == 200
            time.sleep(0.01)

    poller = threading.Thread(target=poll)
    poller.start()
    try:
        time.sleep(0.3)
        single = _post(stack, "/v1/events", _hostile(PER_EVENT_LIMIT))
        batch_body = b"\n".join(_hostile(250_000) for _ in range(4))  # 4 hostile lines
        batch = _post(stack, "/v1/events/batch", batch_body)
        time.sleep(0.3)
    finally:
        stop.set()
        poller.join()
    record(
        "13_hostile_body_live",
        single_body_bytes=PER_EVENT_LIMIT,
        single_status=single[0],
        single_answer_s=round(single[2], 3),
        batch_lines=4,
        batch_status=batch[0],
        batch_answer_s=round(batch[2], 3),
        livez_polls=len(latencies),
        livez_max_latency_s=round(max(latencies), 3),
    )
    assert single[0] == 400
    assert batch[0] == 400
    assert single[2] < ANSWER_BOUND_S
    assert batch[2] < ANSWER_BOUND_S
    assert len(latencies) > 10
    assert max(latencies) < LIVEZ_BOUND_S
