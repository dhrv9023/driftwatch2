"""The pre-registered AOF fsync measurement (ADR-0018 D9, PLAN section D9).

    uv run python scripts/measure_fsync.py <output.json>

For each policy (A everysec, B everysec + WAITAOF 1 0, C always) a fresh Compose stack is
started; 4 clients send 2,000 warm-up events, then 3 repeats of 20,000 events, in batches of 50
typical events of about 1 KB, through the API. Recorded per repeat: events per second and batch
latency p50, p95, p99. The selection rule is applied as written in the plan.

The rate limit is raised for the run only, so that it measures the queue write and not the limit.
Needs Docker and the image built by `docker compose build`.
"""

import json
import statistics
import sys
import threading
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parents[1] / "tests" / "integration"))

from driftwatch_evaluations.files import guard_output
from driftwatch_sdk import build_event
from stack import PROJECT_ID, Stack

CLIENTS = 4
BATCH = 50
WARM_UP = 2_000
EVENTS = 20_000
REPEATS = 3
POLICIES = {"A": ("everysec", "off"), "B": ("everysec", "local"), "C": ("always", "off")}
P99_LIMIT_MS = 500.0
MIN_RATE = 200.0


def typical_event(number: int) -> str:
    """About 1 KB, like the plan's typical event (974 bytes)."""
    return build_event(
        project_id=PROJECT_ID,
        request_id=f"req-{number:08d}",
        operation="chat.answer",
        trace_id=f"{number + 1:032x}",
        span_id=f"{number + 1:016x}",
        provider_name="ollama",
        model_id="llama3.2:3b",
        model_version="sha256-" + "a" * 57,
        prompt_id="answer-with-citations",
        prompt_version="v3",
        retrieval_config_version="bm25-k5-v1",
        duration_ms=812.5,
        input_tokens=512,
        output_tokens=128,
        total_tokens=640,
        attributes={f"tag_{i}": f"value-{i:02d}-" + "x" * 30 for i in range(7)},
    )


def batches(count: int, start: int) -> list[bytes]:
    events = [typical_event(start + i) for i in range(count)]
    return ["\n".join(events[i : i + BATCH]).encode() for i in range(0, count, BATCH)]


def send(stack: Stack, work: list[bytes]) -> tuple[float, list[float], int]:
    """Send the batches from CLIENTS threads. Returns seconds, latencies in ms, failed batches."""
    latencies: list[float] = []
    failures = 0
    lock = threading.Lock()
    shares = [work[i::CLIENTS] for i in range(CLIENTS)]

    def client(share: list[bytes]) -> None:
        nonlocal failures
        headers = {"Authorization": f"Bearer {stack.token}"}
        with httpx.Client(base_url=stack.api, headers=headers, timeout=30) as http:
            for body in share:
                began = time.perf_counter()
                response = http.post("/v1/events/batch", content=body)
                spent = (time.perf_counter() - began) * 1000
                with lock:
                    latencies.append(spent)
                    if response.status_code != 202 or response.json()["accepted"] != BATCH:
                        failures += 1

    threads = [threading.Thread(target=client, args=(share,)) for share in shares]
    began = time.perf_counter()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return time.perf_counter() - began, latencies, failures


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(share * (len(ordered) - 1)))]


def measure(name: str, appendfsync: str, fsync_wait: str) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    with Stack(appendfsync=appendfsync, fsync_wait=fsync_wait, rate_limit=1_000_000) as stack:
        stack.wait_for("/readyz", "ready")
        config = stack.redis_cli("CONFIG", "GET", "appendfsync").splitlines()
        if config[1] != appendfsync:
            raise RuntimeError("Redis did not start with the policy under test")
        send(stack, batches(WARM_UP, 0))
        for repeat in range(1, REPEATS + 1):
            work = batches(EVENTS, repeat * 1_000_000)
            seconds, latencies, failures = send(stack, work)
            row = {
                "policy": name,
                "appendfsync": appendfsync,
                "fsync_wait": fsync_wait,
                "repeat": repeat,
                "events": EVENTS,
                "failed_batches": failures,
                "seconds": round(seconds, 2),
                "events_per_second": round(EVENTS / seconds, 1),
                "p50_ms": round(statistics.median(latencies), 1),
                "p95_ms": round(percentile(latencies, 0.95), 1),
                "p99_ms": round(percentile(latencies, 0.99), 1),
            }
            print(json.dumps(row), flush=True)
            rows.append(row)
    return rows


def choose(rows: list[dict[str, object]]) -> str:
    """Smallest loss window first (C, B, A) whose every repeat meets both limits; else A."""
    for name in ("C", "B", "A"):
        own = [row for row in rows if row["policy"] == name]
        if own and all(
            float(str(row["p99_ms"])) <= P99_LIMIT_MS
            and float(str(row["events_per_second"])) >= MIN_RATE
            and row["failed_batches"] == 0
            for row in own
        ):
            return name
    return "A"


def main(output: Path) -> int:
    guard_output(output, ())  # A measurement gets a new file, never the place of another.
    rows = [row for name, (fsync, wait) in POLICIES.items() for row in measure(name, fsync, wait)]
    chosen = choose(rows)
    result = {
        "procedure": "ADR-0018 D9 as pre-registered in docs/phase-2/PLAN.md",
        "evidence_kind": "fixture",
        "clients": CLIENTS,
        "batch": BATCH,
        "warm_up_events": WARM_UP,
        "events_per_repeat": EVENTS,
        "rows": rows,
        "criterion": f"p99 <= {P99_LIMIT_MS} ms and >= {MIN_RATE} events/s in every repeat",
        "chosen": chosen,
    }
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"chosen policy: {chosen}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
