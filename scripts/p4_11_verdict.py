"""The criterion of docs/phase-4/OBSERVABILITY-MEASUREMENT.md section 5, as code.

It reads the records and the raw samples of the runs, so it can be tested without a computer to
measure. Every summary figure of memory is computed from the files that are kept (audit F4).
"""

import csv
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any, Final

from p3_12_verdict import (
    EVENTS,
    FAIL,
    INCONCLUSIVE,
    MIN_HOST_MB,
    MIN_VALID_RUNS,
    MIN_VM_MIB,
    PASS,
    Run,
    _relative,
    noise,
)
from vm_sampler import Sample, summary

VM_COLUMNS: Final = ("t_s", "number", "total_kib", "available_kib", "swap_used_kib", "oom_kill")
HOST_COLUMNS: Final = ("t_s", "available_mb")
# Condition: (lowest share of A's throughput, highest multiple of A's p95).
RELATIVE: Final = {"O": (0.85, 1.30), "M": (0.75, 1.60)}
EXPECTED_ALERTS: Final = frozenset({"QueueGrowing"})


def _w2(run: Run) -> bool:
    return bool(run["vm"]["available_min_mib"] >= MIN_VM_MIB)


def _w3(run: Run) -> bool:
    healthy = all(c["restarts"] == 0 and not c["oom_killed"] for c in run["containers"])
    return bool(run["vm"]["oom_kill_change"] == 0 and run["containers"] and healthy)


def _w4(run: Run) -> bool:
    return bool(run["host_available_min_mb"] >= MIN_HOST_MB)


def _w5(run: Run) -> bool:
    return bool(run["accepted"] == EVENTS == run["load_rows"] and run["balanced"])


def _w6(run: Run) -> bool:
    if run["condition"] != "M" and run["models_at_end"]:
        return False
    if run["condition"] == "A":
        return True
    asked = run["grafana_queries"] > 0 and run["grafana_queries_failed"] == 0
    if not (asked and run["targets_up_at_end"] == ["api", "worker"]):
        return False
    generated = run.get("generations", 0) > 0 and run.get("generations_failed") == 0
    return run["condition"] == "O" or bool(run["chosen_model_at_end"] and generated)


def _w7(run: Run) -> bool:
    return run["condition"] == "A" or set(run["alerts_fired"]) <= EXPECTED_ALERTS


ABSOLUTE: Final[dict[str, Callable[[Run], bool]]] = {
    "W2 VM memory": _w2,
    "W3 no exhaustion": _w3,
    "W4 host memory": _w4,
    "W5 no event lost": _w5,
    "W6 services really used": _w6,
    "W7 alerts quiet": _w7,
}


def invalid_reasons(sampler_problems: Sequence[str], failure: str | None) -> list[str]:
    """When the sampler stopped, that is the reason, whatever broke afterwards (audit F8)."""
    if sampler_problems:
        return [f"sampler: {problem}" for problem in sampler_problems]
    return [f"procedure failure: {failure}"] if failure else []


def verdict(runs: Sequence[Run]) -> dict[str, Any]:
    """Items per condition, and the overall verdict. The warm-up run must not be in ``runs``."""
    items: dict[str, dict[str, str]] = {}
    valid = {k: [r for r in runs if r["condition"] == k and r["valid"]] for k in "AOM"}
    for condition, judged in valid.items():
        starved = any(r["condition"] == condition and r["aborted_low_memory"] for r in runs)
        enough = PASS if len(judged) >= MIN_VALID_RUNS else INCONCLUSIVE
        found = {"W1 sampler": enough}
        for name, check in ABSOLUTE.items():
            found[name] = enough if all(check(run) for run in judged) else FAIL
        if starved:  # Too little host memory is a result, not an invalid run (section 4).
            found["W4 host memory"] = FAIL
        items[condition] = found
    speed = {k: [r["events_per_s"] for r in valid[k]] for k in "AOM"}
    late = {k: [r["batch_p95_ms"] for r in valid[k]] for k in "AOM"}
    ratios: dict[str, dict[str, float]] = {}
    for condition, (lowest, highest) in RELATIVE.items():
        w8, fast = _relative(speed["A"], speed[condition], lowest, True)
        w9, slow = _relative(late["A"], late[condition], highest, False)
        items[condition] |= {"W8 throughput": w8, "W9 batch latency": w9}
        ratios[condition] = {"throughput": round(fast, 3), "latency_p95": round(slow, 3)}
    results = {result for found in items.values() for result in found.values()}
    return {
        "overall": FAIL if FAIL in results else INCONCLUSIVE if INCONCLUSIVE in results else PASS,
        "items": items,
        "valid_runs": {condition: len(judged) for condition, judged in valid.items()},
        "ratios_to_a": ratios,
        "noise_a": {
            name: round(noise(values), 3) if len(values) > 1 else None
            for name, values in (("throughput", speed["A"]), ("latency_p95", late["A"]))
        },
    }


# ----- raw samples


def _write(path: Path, columns: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def write_vm(path: Path, samples: Sequence[Sample]) -> None:
    rows = [
        (round(s.t, 3), s.number, s.total_kib, s.available_kib, s.swap_used_kib, s.oom_kill)
        for s in samples
    ]
    _write(path, VM_COLUMNS, rows)


def write_host(path: Path, samples: Sequence[tuple[float, float]]) -> None:
    _write(path, HOST_COLUMNS, [(round(t, 3), round(mb, 1)) for t, mb in samples])


def recompute(vm: Path, host: Path) -> dict[str, Any]:
    """The memory figures of one run, from its two files alone."""
    with vm.open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))[1:]
    samples = [Sample(float(row[0]), *(int(value) for value in row[1:])) for row in rows]
    with host.open(encoding="utf-8", newline="") as file:
        lowest = min(float(row[1]) for row in list(csv.reader(file))[1:])
    return {"vm": summary(samples), "host_available_min_mb": lowest}
