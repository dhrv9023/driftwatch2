"""Stage H measurements: VM memory (P3-12) and the timed model filters F4 to F6 (P3-11).

    uv run python scripts/measure_p3_12.py --dry-run            # one short run of every kind
    uv run python scripts/measure_p3_12.py --chat-model M       # the whole sequence

Procedures: docs/phase-3/VM-REMEASUREMENT.md and docs/phase-3/MODEL-SELECTION.md. Home laptop,
Windows only. The load, the senders and the Windows counters are those of ``measure_p2_17.py``;
the VM sampler is the new one, whose self-check decides whether a run is valid. No question,
answer or model text is written.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import statistics
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

assert sys.platform == "win32"  # noqa: S101 - mypy skips the rest elsewhere

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

import measure_p2_17 as old  # noqa: E402
from driftwatch_sample_rag.corpus import load_questions  # noqa: E402
from p3_12_verdict import MIN_HOST_MB, MIN_VM_MIB, Run, verdict  # noqa: E402
from sample_client import SAMPLE_SERVICES, ask, ready, until  # noqa: E402
from stack import Stack  # noqa: E402
from vm_sampler import VmSampler, summary  # noqa: E402

OUT = ROOT / "docs" / "evidence" / "phase-3" / "p3-12"
CORE = ("redis", "postgres", "migrate", "api", "worker")
# Section 3: the first run is the warm-up. M is the sample application alone (F4 to F6).
SEQUENCE = ("A", "A", "A", "C", "R", "A", "R", "C", "C", "R", "A", "M")
IDLE_S = 60.0
COOL_DOWN_S = 60.0
QUIET_S = 120.0  # Without keyboard or mouse input before a run may start.
MAX_WAIT_S = 8 * 3600
MAX_ANSWER_P95_S = 20.0  # F4


class HostGuard:
    """Watches twice a second; aborts on too little Windows memory or a stalled sampler."""

    def __init__(self) -> None:
        self.sampler: VmSampler | None = None
        self.lowest = old.available_mb()
        self.abort = threading.Event()
        self.low_memory = False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._watch, daemon=True)

    def _watch(self) -> None:
        while not self._stop.wait(0.5):
            self.lowest = min(self.lowest, old.available_mb())
            if self.lowest < old.AVAILABLE_ABORT_MB:
                self.low_memory = True
                self.abort.set()
            if self.sampler is not None and self.sampler.stalled():
                self.abort.set()  # The self-check afterwards then reports the gap.

    def __enter__(self) -> HostGuard:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        self._thread.join(timeout=5)


class Asker:
    """Asks the seeded questions back-to-back until told to stop; at least one whole pass."""

    def __init__(self, stack: Stack, passes: int, abort: threading.Event) -> None:
        self.seconds: list[float] = []
        self.asked = 0
        self.answered = 0
        self.stop = threading.Event()
        self._stack, self._passes, self._abort = stack, passes, abort
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self) -> None:
        number = 0
        while not self._abort.is_set() and (number < self._passes or not self.stop.is_set()):
            for question in load_questions():
                if self._abort.is_set() or (number >= self._passes and self.stop.is_set()):
                    return
                began = time.perf_counter()
                self.asked += 1
                with contextlib.suppress(OSError, ValueError):
                    self.answered += ask(self._stack, question.question)[0] == 200
                self.seconds.append(time.perf_counter() - began)
            number += 1


def p95(values: list[float]) -> float:
    return sorted(values)[round(0.95 * (len(values) - 1))]


def not_ready() -> list[str]:
    """The checks of P2-17 section 5 step 1. A failed check means "not started"."""
    counts, found = old.process_counts(), []
    if not old.power_state()["on_mains"]:
        found.append("not on mains power")
    if counts["browser"]:
        found.append("a browser is open")
    if counts["windows_update"]:
        found.append("a Windows Update worker is running")
    if old.run(["docker", "ps", "-q"]).split():
        found.append("other containers are running")
    if old.ollama_ps():
        found.append("a model is loaded")
    if old.seconds_since_input() < QUIET_S:
        found.append("the laptop is in use")
    return found


def run_once(number: int, condition: str, chat: str, embedding: str, small: bool) -> Run:
    """One run on a fresh stack, which is removed again whatever happens."""
    events_n, idle = (1_000, 5.0) if small else (10_000, IDLE_S)
    with_app = condition in "RM"
    services = SAMPLE_SERVICES if with_app else CORE
    extra = {
        "DW_MODEL_PROVIDER": "ollama",
        "DW_CHAT_MODEL": chat,
        "DW_EMBEDDING_MODEL": embedding,
    }
    record: Run = {
        "evidence_kind": "fixture" if condition == "A" else "live-model",
        "run": number,
        "condition": condition,
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "small": small,
    }
    invalid: list[str] = []
    stack = Stack(services=services, rate_limit=1_000_000, extra=extra if with_app else {})
    began_at = time.monotonic()
    power = old.power_state()
    asker: Asker | None = None
    generator: old.Generator | None = None
    guard = HostGuard()
    try:
        with VmSampler() as sampler, guard:
            guard.sampler = sampler
            window = sampler.now()
            stack.up()
            if condition == "C":
                old.ollama_load(chat)
            if with_app:  # Builds the index and loads the embedding model.
                until(lambda: ready(stack)["state"] == "ready" or None, "the app", timeout=300)
                ask(stack)  # Loads the chat model.
                asker = Asker(stack, 1 if condition == "R" else 1 if small else 3, guard.abort)
            guard.abort.wait(idle)
            if condition == "C":
                generator = old.Generator(chat)
                generator.start()
            if asker is not None:
                asker.thread.start()
            if condition != "M":
                record |= _load(stack, events_n, guard.abort)
            if generator is not None:
                generator.finish()
            if asker is not None:
                asker.stop.set()
                while asker.thread.is_alive() and not sampler.stalled():
                    asker.thread.join(timeout=1)
            loaded = old.ollama_ps()
            window_end = sampler.now()
            problems = sampler.problems(window)
            samples = [s for s in sampler.samples if window <= s.t <= window_end]
        record |= _correctness(stack, events_n)
        record |= {
            "vm": summary(samples) if samples else None,
            "sampler_problems": problems,
        }
        chosen = {chat, embedding} if with_app else {chat} if condition == "C" else set()
        names = {model["name"].removesuffix(":latest") for model in loaded}
        record |= {
            "models_at_end": sorted(names),
            "gpu_share_at_end": {m["name"]: m["gpu_share"] for m in loaded},
            "chosen_models_at_end": bool(chosen) and names == chosen,
        }
        invalid += [f"sampler: {problem}" for problem in problems]
        if names - chosen:
            invalid.append("a model of another session appeared")
        if generator is not None:
            speeds = [r["tokens_per_s"] for r in generator.records if r["tokens_per_s"]]
            record |= {
                "generations": len(generator.records),
                "generations_failed": sum(r["status"] != 200 for r in generator.records),
                "tokens_per_s": statistics.median(speeds) if speeds else None,
            }
        if asker is not None:
            record |= {
                "asked": asker.asked,
                "answered": asker.answered,
                "answer_s": {
                    "median": round(statistics.median(asker.seconds), 2),
                    "p95": round(p95(asker.seconds), 2),
                    "max": round(max(asker.seconds), 2),
                },
            }
    except Exception as error:
        invalid.append(f"procedure failure: {type(error).__name__}")
    finally:
        stack.down()
        if condition != "A":
            _unload(chat, embedding)
    if old.seconds_since_input() < time.monotonic() - began_at:
        invalid.append("keyboard or mouse input during the run")
    if old.process_counts()["windows_update"]:
        invalid.append("a Windows Update worker appeared")
    if old.power_state() != power:
        invalid.append("the power state changed")
    if guard.low_memory:  # A failure of the criterion, even if the run then broke off.
        invalid.append("aborted: too little Windows memory")
    record |= {
        "host_available_min_mb": round(guard.lowest, 1),
        "aborted_low_memory": guard.low_memory,
        "valid": not invalid,
        "invalid_reasons": invalid,
    }
    record["seconds"] = round(time.monotonic() - began_at, 1)
    return record


def _load(stack: Stack, events_n: int, abort: threading.Event) -> dict[str, Any]:
    senders = old.Senders(stack, abort)  # type: ignore[arg-type]  # Port and token are the same.
    began, ended = senders.run([old.make_event() for _ in range(events_n)])
    drain_began = time.monotonic()
    until(
        lambda: stack.redis_cli("XLEN", old.STREAM_EVENTS) == "0" or abort.is_set() or None,
        "drain",
        timeout=300,
    )
    return {
        "accepted": senders.accepted,
        "events_per_s": round(events_n / (ended - began), 1),
        "batch_p95_ms": old.percentiles(senders.latencies_ms)["p95"],
        # Raw samples, so that throughput and latency can be calculated again.
        "batches": senders.batches,
        "http_statuses": senders.statuses,
        "drain_s": round(time.monotonic() - drain_began, 2),
    }


def _correctness(stack: Stack, events_n: int) -> dict[str, Any]:
    until(lambda: stack.redis_cli("XLEN", old.STREAM_EVENTS) == "0" or None, "drain", timeout=60)
    where = "FROM request_observations WHERE request_id"
    stats = stack.redis_cli("HGETALL", "driftwatch:v1:stats").split()
    counts = {name: int(value) for name, value in zip(stats[::2], stats[1::2], strict=True)}
    settled = sum(counts.get(n, 0) for n in ("persisted", "duplicates_ignored", "dead_lettered"))
    ids = stack.compose("ps", "-a", "-q").split()
    shown = old.run(
        ["docker", "inspect", "--format", "{{.Name}} {{.RestartCount}} {{.State.OOMKilled}}", *ids]
    )
    return {
        "events": events_n,
        "load_rows": int(stack.psql(f"SELECT count(*) {where} = 'req-p2-17'")),
        "application_rows": int(stack.psql(f"SELECT count(*) {where} <> 'req-p2-17'")),
        "counts": counts,
        "balanced": counts.get("accepted", 0) == settled,
        "containers": [
            {
                "service": name.lstrip("/").removeprefix(stack.name + "-"),
                "restarts": int(restarts),
                "oom_killed": killed == "true",
            }
            for name, restarts, killed in (line.split() for line in shown.splitlines() if line)
        ],
    }


def _unload(chat: str, embedding: str) -> None:
    """Only the two models this script loads."""
    for model in old.ollama_ps():
        name = model["name"].removesuffix(":latest")
        if name == chat:
            old.ollama_unload(chat)
        elif name == embedding:
            old.http_json(
                f"{old.OLLAMA}/api/embed", {"model": embedding, "input": "", "keep_alive": 0}
            )


def filters(run: Run) -> dict[str, Any]:
    """F4 to F6 from the run M. F7 comes from the conditions A and C of the sequence."""
    if not run["valid"]:
        return {"valid": False}
    return {
        "valid": True,
        "F4 p95 of an answer, at most 20 s": run["answer_s"]["p95"] <= MAX_ANSWER_P95_S,
        "F5 host memory": run["host_available_min_mb"] >= MIN_HOST_MB,
        "F6 VM memory": run["vm"]["available_min_mib"] >= MIN_VM_MIB,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage H measurements")
    parser.add_argument("--chat-model", default="qwen2.5:1.5b")
    parser.add_argument("--embedding-model", default="nomic-embed-text:v1.5")
    parser.add_argument("--dry-run", action="store_true", help="one short run of every condition")
    parser.add_argument("--only", nargs="*", help="run these conditions once, for example M")
    options = parser.parse_args()
    out = OUT / "dry-run" if options.dry_run else OUT
    out.mkdir(parents=True, exist_ok=True)
    sequence = options.only or (list("ACRM") if options.dry_run else list(SEQUENCE))
    git = ["git", "rev-parse", "--short", "HEAD"]
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    record: dict[str, Any] = {
        "machine": "home",
        "commit": subprocess.run(git, cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        "chat_model": options.chat_model,
        "embedding_model": options.embedding_model,
        "order": sequence,
        "runs": [],
    }
    target = out / f"sequence-{stamp}.json"

    def go(number: int, condition: str) -> Run:
        waited = 0
        while (reasons := not_ready()) and not options.dry_run:
            if waited >= MAX_WAIT_S:
                raise SystemExit(f"run {number} not started: {reasons}")
            if waited % 600 == 0:
                print(f"run {number} waits: {reasons}", flush=True)
            time.sleep(30)
            waited += 30
        run = run_once(
            number, condition, options.chat_model, options.embedding_model, options.dry_run
        )
        record["runs"].append(run)
        target.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(
            f"run {number} {condition}: valid={run['valid']} {run['invalid_reasons']}"
            f" vm_min={(run.get('vm') or {}).get('available_min_mib')}"
            f" host_min={run.get('host_available_min_mb')} eps={run.get('events_per_s')}"
            f" answers={run.get('answer_s')} {run['seconds']} s",
            flush=True,
        )
        if not options.dry_run:
            time.sleep(COOL_DOWN_S)
        return run

    for number, condition in enumerate(sequence):
        go(number, condition)
    if not options.dry_run and not options.only:
        # An invalid judged run is repeated once, at the end (section 4). Low memory is a result.
        again = [r for r in record["runs"][1:] if not r["valid"] and not r["aborted_low_memory"]]
        for run in again:
            go(run["run"] + 100, run["condition"])
        record["verdict"] = verdict([r for r in record["runs"][1:] if r["condition"] in "ACR"])
    record["filters"] = [filters(r) for r in record["runs"] if r["condition"] == "M"]
    target.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: record.get(k) for k in ("verdict", "filters")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
