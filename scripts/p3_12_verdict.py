"""The pre-registered criterion of docs/phase-3/VM-REMEASUREMENT.md section 5, as code.

It only reads the records of the runs, so it can be tested without a computer to measure.
"""

import statistics
from collections.abc import Callable, Sequence
from typing import Any, Final

PASS: Final = "PASS"  # noqa: S105 - a verdict
FAIL: Final = "FAIL"
INCONCLUSIVE: Final = "INCONCLUSIVE"
MIN_VM_MIB: Final = 400.0
MIN_HOST_MB: Final = 1536.0
EVENTS: Final = 10_000
MIN_ANSWERED: Final = 0.95
MIN_THROUGHPUT: Final = 0.80
MAX_LATENCY: Final = 1.50
MIN_VALID_RUNS: Final = 3

Run = dict[str, Any]


def _v2(run: Run) -> bool:
    return bool(run["vm"]["available_min_mib"] >= MIN_VM_MIB)


def _v3(run: Run) -> bool:
    healthy = all(c["restarts"] == 0 and not c["oom_killed"] for c in run["containers"])
    return bool(run["vm"]["oom_kill_change"] == 0 and run["containers"] and healthy)


def _v4(run: Run) -> bool:
    return bool(run["host_available_min_mb"] >= MIN_HOST_MB)


def _v5(run: Run) -> bool:
    return bool(run["accepted"] == EVENTS == run["load_rows"] and run["balanced"])


def _v6(run: Run) -> bool:
    if run["condition"] == "A":
        return not run["models_at_end"]
    if not run["chosen_models_at_end"]:
        return False
    if run["condition"] == "C":
        return bool(run["generations"] > 0 and run["generations_failed"] == 0)
    return bool(run["asked"] > 0 and run["answered"] >= MIN_ANSWERED * run["asked"])


ABSOLUTE: Final[dict[str, Callable[[Run], bool]]] = {
    "V2 VM memory": _v2,
    "V3 no exhaustion": _v3,
    "V4 host memory": _v4,
    "V5 no event lost": _v5,
    "V6 models really used": _v6,
}


def noise(values: Sequence[float]) -> float:
    """The larger of the difference of the first pair and the spread, both relative (P2-17)."""
    first, second = values[0], values[1]
    pair = abs(first - second) / statistics.mean((first, second))
    return max(pair, (max(values) - min(values)) / statistics.median(values))


def _relative(a: list[float], c: list[float], limit: float, lower: bool) -> tuple[str, float]:
    if len(a) < 2 or not c:
        return INCONCLUSIVE, float("nan")
    ratio = statistics.median(c) / statistics.median(a)
    if noise(a) > abs(1 - limit):
        return INCONCLUSIVE, ratio
    return (PASS if (ratio >= limit if lower else ratio <= limit) else FAIL), ratio


def verdict(runs: Sequence[Run]) -> dict[str, Any]:
    """Items per condition, and the overall verdict. The warm-up run must not be in ``runs``."""
    items: dict[str, dict[str, str]] = {}
    valid = {k: [r for r in runs if r["condition"] == k and r["valid"]] for k in "ACR"}
    for condition, judged in valid.items():
        # Too little host memory aborts a run. That is a failure, not an invalid run (section 4).
        starved = any(r["condition"] == condition and r["aborted_low_memory"] for r in runs)
        enough = len(judged) >= MIN_VALID_RUNS
        found = {"V1 sampler": PASS if enough else INCONCLUSIVE}
        for name, check in ABSOLUTE.items():
            if not all(check(run) for run in judged):
                found[name] = FAIL
            else:
                found[name] = PASS if enough else INCONCLUSIVE
        if starved:
            found["V4 host memory"] = FAIL
        items[condition] = found
    speed = {k: [r["events_per_s"] for r in valid[k]] for k in "ACR"}
    late = {k: [r["batch_p95_ms"] for r in valid[k]] for k in "ACR"}
    items["C"]["V7 throughput"], v7 = _relative(speed["A"], speed["C"], MIN_THROUGHPUT, True)
    items["C"]["V8 batch latency"], v8 = _relative(late["A"], late["C"], MAX_LATENCY, False)
    results = {result for found in items.values() for result in found.values()}
    overall = FAIL if FAIL in results else INCONCLUSIVE if INCONCLUSIVE in results else PASS
    return {
        "overall": overall,
        "items": items,
        "valid_runs": {condition: len(judged) for condition, judged in valid.items()},
        "throughput_ratio_c_to_a": round(v7, 3),
        "latency_ratio_c_to_a": round(v8, 3),
        "noise_a": {
            name: round(noise(values), 3) if len(values) > 1 else None
            for name, values in (("throughput", speed["A"]), ("latency", late["A"]))
        },
    }
