"""Gate P4-11: the home laptop with the observability services.

    uv run python scripts/measure_p4_11.py --dry-run     # one short run of every condition
    uv run python scripts/measure_p4_11.py               # the whole sequence, about 40 minutes

Procedure and criterion: docs/phase-4/OBSERVABILITY-MEASUREMENT.md. Home laptop, Windows only.
Load, senders, readiness checks and counters are those of the P2-17 and P3-12 scripts. Every raw
memory sample is written. No model text, name of the computer or path is written.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

assert sys.platform == "win32"  # noqa: S101 - mypy skips the rest elsewhere

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

import measure_p2_17 as old  # noqa: E402
import measure_p3_12 as phase3  # noqa: E402
from p3_12_verdict import Run  # noqa: E402
from p4_11_verdict import invalid_reasons, recompute, verdict, write_host, write_vm  # noqa: E402
from sample_client import http, until  # noqa: E402
from stack import Stack  # noqa: E402
from vm_sampler import VmSampler  # noqa: E402

OUT = ROOT / "docs" / "evidence" / "phase-4" / "p4-11"
CORE = ("redis", "postgres", "migrate", "api", "worker")
OBSERVED = (*CORE, "prometheus", "grafana", "otel-collector", "jaeger")
SEQUENCE = ("A", "A", "A", "O", "M", "A", "M", "O", "O", "M", "A")  # The first is the warm-up.
MODEL = "qwen2.5:1.5b"
DASHBOARD = "driftwatch-queue"
EVERY_S = 10.0


class HostGuard:
    """Windows memory twice a second, every sample kept; aborts when it or the sampler fails."""

    def __init__(self) -> None:
        self.samples: list[tuple[float, float]] = []
        self.sampler: VmSampler | None = None
        self.abort = threading.Event()
        self.low_memory = False
        self._began = time.monotonic()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._watch, daemon=True)

    def _watch(self) -> None:
        while True:
            free = old.available_mb()
            self.samples.append((time.monotonic() - self._began, free))
            if free < old.AVAILABLE_ABORT_MB:
                self.low_memory = True
                self.abort.set()
            if self.sampler is not None and self.sampler.stalled():
                self.abort.set()
            if self._stop.wait(0.5):
                return

    def __enter__(self) -> HostGuard:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        self._thread.join(timeout=5)


class Viewer:
    """Asks Grafana for one dashboard's queries every 10 s, as an open page does, and notes which
    alerts fire meanwhile."""

    def __init__(self, stack: Stack) -> None:
        self._grafana = f"http://127.0.0.1:{stack.grafana_port}"
        self._prometheus = f"http://127.0.0.1:{stack.prometheus_port}"
        self.asked = 0
        self.failed = 0
        self.alerts: set[str] = set()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def targets_up(self) -> list[str]:
        found = http(f"{self._prometheus}/api/v1/targets")[1]["data"]["activeTargets"]
        return sorted(t["labels"]["job"] for t in found if t["health"] == "up")

    def start(self) -> None:
        both = ["api", "worker"]
        until(lambda: self.targets_up() == both or None, "both targets", timeout=60)
        shown = http(f"{self._grafana}/api/dashboards/uid/{DASHBOARD}")[1]["dashboard"]
        self._panels = [panel["targets"] for panel in shown["panels"]]
        self._thread.start()

    def _loop(self) -> None:
        while True:
            for targets in self._panels:
                queries = [{**t, "intervalMs": 10_000, "maxDataPoints": 500} for t in targets]
                self.asked += 1
                self.failed += not self._draws(queries)
            self._note_alerts()
            if self._stop.wait(EVERY_S):
                return

    def _draws(self, queries: list[dict[str, Any]]) -> bool:
        body = {"queries": queries, "from": "now-30m", "to": "now"}
        try:
            status, answer = http(f"{self._grafana}/api/ds/query", body)
            return status == 200 and not any("error" in r for r in answer["results"].values())
        except OSError, ValueError, KeyError:
            return False

    def _note_alerts(self) -> None:
        try:
            found = http(f"{self._prometheus}/api/v1/alerts")[1]["data"]["alerts"]
        except OSError, ValueError, KeyError:
            self.failed += 1
            return
        self.alerts |= {a["labels"]["alertname"] for a in found if a["state"] == "firing"}

    def finish(self) -> None:
        self._stop.set()
        self._thread.join(timeout=60)


def run_once(number: int, condition: str, small: bool, out: Path) -> Run:
    """One run on a fresh stack, which is removed again whatever happens."""
    events_n, idle = (1_000, 5.0) if small else (10_000, 60.0)
    record: Run = {
        "evidence_kind": "live-model" if condition == "M" else "fixture",
        "run": number,
        "condition": condition,
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "small": small,
        "power": old.power_state(),
    }
    began_at = time.monotonic()
    observed = condition != "A"
    stack = Stack(services=OBSERVED if observed else CORE, rate_limit=1_000_000)
    failure: str | None = None
    problems: list[str] = []
    guard = HostGuard()
    names: set[str] = set()
    vm_file, host_file = (out / f"run-{number:02}-{condition}-{x}.csv" for x in ("vm", "host"))
    try:
        with VmSampler() as sampler, guard:
            guard.sampler = sampler
            window = sampler.now()
            try:
                names = _body(stack, condition, events_n, idle, guard.abort, record)
            except Exception as error:
                failure = type(error).__name__
            window_end = sampler.now()
            problems = sampler.problems(window)
            samples = [s for s in sampler.samples if window <= s.t <= window_end]
        write_vm(vm_file, samples)
        write_host(host_file, guard.samples)
        if samples:
            record |= recompute(vm_file, host_file)
        if failure is None:
            record |= phase3._correctness(stack, events_n)
    except Exception as error:
        failure = failure or type(error).__name__
    finally:
        stack.down()
        if condition == "M":
            old.ollama_unload(MODEL)
    invalid = invalid_reasons(problems, failure)
    if names - {MODEL}:
        invalid.append("a model of another session appeared")
    if old.seconds_since_input() < time.monotonic() - began_at:
        invalid.append("keyboard or mouse input during the run")
    if old.process_counts()["windows_update"]:
        invalid.append("a Windows Update worker appeared")
    if not old.power_state()["on_mains"]:
        invalid.append("mains power was lost")
    if guard.low_memory:
        invalid.append("aborted: too little Windows memory")
    return record | {
        "sampler_problems": problems,
        "aborted_low_memory": guard.low_memory,
        "valid": not invalid,
        "invalid_reasons": invalid,
        "seconds": round(time.monotonic() - began_at, 1),
    }


def _body(
    stack: Stack, condition: str, events_n: int, idle: float, abort: threading.Event, record: Run
) -> set[str]:
    """Start, idle, load, drain. Returns the models that were resident at the end."""
    stack.up()
    viewer: Viewer | None = None
    generator: old.Generator | None = None
    try:
        if condition == "M":
            old.ollama_load(MODEL)
        if condition != "A":
            viewer = Viewer(stack)
            viewer.start()
        abort.wait(idle)
        if condition == "M":
            generator = old.Generator(MODEL)
            generator.start()
        record |= phase3._load(stack, events_n, abort)
        if generator is not None:
            generator.finish()
        loaded = old.ollama_ps()
        names = {model["name"].removesuffix(":latest") for model in loaded}
        record |= {
            "models_at_end": sorted(names),
            "chosen_model_at_end": names == {MODEL},
            "gpu_share_at_end": [model["gpu_share"] for model in loaded],
            "container_memory_mib": _memory(stack),
        }
        if generator is not None:
            speeds = [r["tokens_per_s"] for r in generator.records if r["tokens_per_s"]]
            record |= {
                "generations": len(generator.records),
                "generations_failed": sum(r["status"] != 200 for r in generator.records),
                "tokens_per_s": statistics.median(speeds) if speeds else None,
            }
        if viewer is not None:
            viewer.finish()
            record |= {
                "targets_up_at_end": viewer.targets_up(),
                "grafana_queries": viewer.asked,
                "grafana_queries_failed": viewer.failed,
                "alerts_fired": sorted(viewer.alerts),
            }
        return names
    finally:
        if generator is not None:
            generator.stop.set()
        if viewer is not None:
            viewer._stop.set()


def _memory(stack: Stack) -> dict[str, float]:
    ids = stack.compose("ps", "-q").split()
    lines = old.run(
        ["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}", *ids]
    ).splitlines()
    return {
        line.split()[0].removeprefix(stack.name + "-"): round(old.to_mib(line.split()[1]), 1)
        for line in lines
        if line
    }


def _versions() -> dict[str, str]:
    commands = {
        "docker": ["docker", "version", "--format", "{{.Server.Version}}"],
        "compose": ["docker", "compose", "version", "--short"],
        "ollama": ["ollama", "--version"],
        "commit": ["git", "rev-parse", "--short", "HEAD"],
    }
    found = {
        name: subprocess.run(command, cwd=ROOT, capture_output=True, text=True).stdout.strip()
        for name, command in commands.items()
    }
    return found | {"python": sys.version.split()[0]}


def main() -> int:
    parser = argparse.ArgumentParser(description="Gate P4-11")
    parser.add_argument("--dry-run", action="store_true", help="short runs; nothing is kept")
    options = parser.parse_args()
    out = Path(tempfile.mkdtemp(prefix="dw-p4-11-")) if options.dry_run else OUT
    out.mkdir(parents=True, exist_ok=True)
    if not options.dry_run and any(out.iterdir()):
        raise SystemExit("results exist already; runs are never replaced")
    sequence = ("A", "O", "M") if options.dry_run else SEQUENCE
    record: dict[str, Any] = {
        "header": "evidence kind: fixture (A, O) and live-model (M); machine: home",
        "versions": _versions(),
        "model": MODEL,
        "order": "".join(sequence),
        "runs": [],
    }
    target = out / "sequence.json"

    def go(number: int, condition: str) -> None:
        waited = 0
        while not options.dry_run and (reasons := phase3.not_ready()):
            if waited >= phase3.MAX_WAIT_S:
                raise SystemExit(f"run {number} not started: {reasons}")
            if waited % 600 == 0:
                print(f"run {number} waits: {reasons}", flush=True)
            time.sleep(30)
            waited += 30
        run = run_once(number, condition, options.dry_run, out)
        record["runs"].append(run)
        target.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
        names = ("host_available_min_mb", "events_per_s", "batch_p95_ms", "alerts_fired")
        shown = {name: run.get(name) for name in names}
        lowest = (run.get("vm") or {}).get("available_min_mib")
        print(f"run {number} {condition} {run['invalid_reasons']} vm={lowest} {shown}", flush=True)
        if not options.dry_run:
            time.sleep(phase3.COOL_DOWN_S)

    for number, condition in enumerate(sequence):
        go(number, condition)
    if not options.dry_run:
        judged = record["runs"][1:]
        again = [r for r in judged if not r["valid"] and not r["aborted_low_memory"]]
        for run in again:  # Once, at the end (section 4).
            go(len(record["runs"]), run["condition"])
        record["verdict"] = verdict(record["runs"][1:])
        target.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(record["verdict"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
