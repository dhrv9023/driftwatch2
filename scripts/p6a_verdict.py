"""The criteria of docs/phase-6a/PREREGISTRATION.md sections 5 to 7, as code.

It reads records only, so it can be tested without a computer to measure. W1 to W5 are those of
gate P4-11, unchanged.
"""

from collections.abc import Callable, Mapping, Sequence
from typing import Any, Final

from driftwatch_detection.statistics import upper_bound
from p3_12_verdict import FAIL, INCONCLUSIVE, MIN_VALID_RUNS, PASS, Run, _relative, noise
from p4_11_verdict import _w2, _w3, _w4, _w5

# Condition: (lowest share of A's throughput, highest multiple of A's p95).
RELATIVE: Final = {"D": (0.85, 1.30), "M": (0.75, 1.60)}
LEAST_DETECTIONS: Final = 30
MOST_HEARTBEAT_S: Final = 120
LEAST_OK: Final = 0.8
STALE_WITHIN_S: Final = 150
FRESH_WITHIN_S: Final = 120


def _w6(run: Run) -> bool:
    """The runner really worked, and the model only where it belongs."""
    if run["condition"] != "M" and run["models_at_end"]:
        return False
    if run["condition"] == "A":
        return True
    worked = run["detections_after_load_start"] >= LEAST_DETECTIONS
    age = run["heartbeat_age_s"]
    if not (worked and age is not None and age <= MOST_HEARTBEAT_S):
        return False
    generated = run.get("generations", 0) > 0 and run.get("generations_failed") == 0
    return run["condition"] == "D" or bool(run["chosen_model_at_end"] and generated)


ABSOLUTE: Final[dict[str, Callable[[Run], bool]]] = {
    "W2 VM memory": _w2,
    "W3 no exhaustion": _w3,
    "W4 host memory": _w4,
    "W5 no event lost": _w5,
    "W6 runner really worked": _w6,
}


def profile_verdict(runs: Sequence[Run]) -> dict[str, Any]:
    """I1. The warm-up run must not be in ``runs``."""
    items: dict[str, dict[str, str]] = {}
    valid = {k: [r for r in runs if r["condition"] == k and r["valid"]] for k in "ADM"}
    for condition, judged in valid.items():
        starved = any(r["condition"] == condition and r["aborted_low_memory"] for r in runs)
        enough = PASS if len(judged) >= MIN_VALID_RUNS else INCONCLUSIVE
        found = {"W1 sampler": enough}
        for name, check in ABSOLUTE.items():
            found[name] = enough if all(check(run) for run in judged) else FAIL
        if starved:  # Too little host memory is a result, not an invalid run.
            found["W4 host memory"] = FAIL
        items[condition] = found
    speed = {k: [r["events_per_s"] for r in valid[k]] for k in "ADM"}
    late = {k: [r["batch_p95_ms"] for r in valid[k]] for k in "ADM"}
    ratios: dict[str, dict[str, float]] = {}
    for condition, (lowest, highest) in RELATIVE.items():
        w8, fast = _relative(speed["A"], speed[condition], lowest, True)
        w9, slow = _relative(late["A"], late[condition], highest, False)
        items[condition] |= {"W8 throughput": w8, "W9 batch latency": w9}
        ratios[condition] = {"throughput": round(fast, 3), "latency_p95": round(slow, 3)}
    results = {result for found in items.values() for result in found.values()}
    overall = FAIL if FAIL in results else INCONCLUSIVE if INCONCLUSIVE in results else PASS
    return {
        "overall": overall,
        "profile": "core" if overall == PASS else "detection",
        "items": items,
        "valid_runs": {condition: len(judged) for condition, judged in valid.items()},
        "ratios_to_a": ratios,
        "noise_a": {
            name: round(noise(values), 3) if len(values) > 1 else None
            for name, values in (("throughput", speed["A"]), ("latency_p95", late["A"]))
        },
    }


def quiet_verdict(
    states: Mapping[str, Mapping[str, int]], alerts: Mapping[str, int], expected: Mapping[str, int]
) -> dict[str, Any]:
    """I2, for each detector: no alert, and enough windows ``ok``. A window that is missing
    counts as one that is not ``ok``."""
    found = {}
    for detector, windows in expected.items():
        counted = dict(states.get(detector, {}))
        detected, raised = counted.get("detected", 0), alerts.get(detector, 0)
        share = counted.get("ok", 0) / windows
        found[detector] = {
            "windows": windows,
            "states": counted,
            "missing": windows - sum(counted.values()),
            "alerts": raised,
            "share_ok": round(share, 3),
            "share_detected_upper_95": round(upper_bound(detected, windows), 4),
            "result": PASS if raised == 0 and detected == 0 and share >= LEAST_OK else FAIL,
        }
    return found


def stale_verdict(
    stale_after_s: float | None, metric: float | None, fresh_after_s: float | None,
    doubled_windows: int, alerts_added: int,
) -> str:  # fmt: skip
    """I3."""
    stale = stale_after_s is not None and stale_after_s <= STALE_WITHIN_S
    shown = metric is not None and metric > MOST_HEARTBEAT_S
    fresh = fresh_after_s is not None and fresh_after_s <= FRESH_WITHIN_S
    return PASS if stale and shown and fresh and doubled_windows == alerts_added == 0 else FAIL
