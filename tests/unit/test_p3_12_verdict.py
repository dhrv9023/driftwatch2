"""The verdict of the memory re-measurement (docs/phase-3/VM-REMEASUREMENT.md section 5)."""

from typing import Any

import pytest
from p3_12_verdict import FAIL, INCONCLUSIVE, PASS, noise, verdict


def _run(condition: str, **changes: Any) -> dict[str, Any]:
    model = condition != "A"
    return {
        "condition": condition,
        "valid": True,
        "aborted_low_memory": False,
        "vm": {"available_min_mib": 400.0, "oom_kill_change": 0},
        "containers": [{"service": "redis", "restarts": 0, "oom_killed": False}],
        "host_available_min_mb": 1536.0,
        "accepted": 10_000,
        "load_rows": 10_000,
        "balanced": True,
        "models_at_end": ["m"] if model else [],
        "chosen_models_at_end": model,
        "generations": 5,
        "generations_failed": 0,
        "asked": 20,
        "answered": 19,
        "events_per_s": 1000.0,
        "batch_p95_ms": 100.0,
    } | changes


def _all(**changes: dict[str, Any]) -> list[dict[str, Any]]:
    """4 A, 3 C and 3 R runs at the thresholds; ``changes`` apply to one run of a condition."""
    runs = [_run("A") for _ in range(4)] + [_run(k) for k in "CCCRRR"]
    for condition, change in changes.items():
        next(run for run in runs if run["condition"] == condition).update(change)
    return runs


def test_everything_exactly_at_its_threshold_passes() -> None:
    result = verdict(_all())
    assert result["overall"] == PASS
    assert result["valid_runs"] == {"A": 4, "C": 3, "R": 3}


@pytest.mark.parametrize(
    ("condition", "change", "item"),
    [
        ("R", {"vm": {"available_min_mib": 399.9, "oom_kill_change": 0}}, "V2 VM memory"),
        ("A", {"vm": {"available_min_mib": 900.0, "oom_kill_change": 1}}, "V3 no exhaustion"),
        ("C", {"containers": [{"restarts": 1, "oom_killed": False}]}, "V3 no exhaustion"),
        ("C", {"containers": [{"restarts": 0, "oom_killed": True}]}, "V3 no exhaustion"),
        ("C", {"containers": []}, "V3 no exhaustion"),
        ("C", {"host_available_min_mb": 1535.9}, "V4 host memory"),
        ("R", {"valid": False, "aborted_low_memory": True}, "V4 host memory"),
        ("A", {"load_rows": 9_999}, "V5 no event lost"),
        ("A", {"accepted": 9_999}, "V5 no event lost"),
        ("R", {"balanced": False}, "V5 no event lost"),
        ("A", {"models_at_end": ["other"]}, "V6 models really used"),
        ("C", {"generations_failed": 1}, "V6 models really used"),
        ("C", {"chosen_models_at_end": False}, "V6 models really used"),
        ("R", {"answered": 18}, "V6 models really used"),
    ],
)
def test_one_bad_run_fails_its_item(condition: str, change: dict[str, Any], item: str) -> None:
    result = verdict(_all(**{condition: change}))
    assert result["items"][condition][item] == FAIL
    assert result["overall"] == FAIL


def test_too_few_valid_runs_are_never_a_pass() -> None:
    result = verdict(_all(R={"valid": False}))
    assert result["overall"] == INCONCLUSIVE
    assert set(result["items"]["R"].values()) == {INCONCLUSIVE}
    assert verdict([])["overall"] == INCONCLUSIVE


@pytest.mark.parametrize(
    ("speed", "latency", "expected"),
    [
        (800.0, 150.0, (PASS, PASS)),
        (799.0, 150.0, (FAIL, PASS)),
        (800.0, 151.0, (PASS, FAIL)),
    ],
)
def test_the_relative_items(speed: float, latency: float, expected: tuple[str, str]) -> None:
    runs = _all()
    for run in runs:
        if run["condition"] == "C":
            run |= {"events_per_s": speed, "batch_p95_ms": latency}
    items = verdict(runs)["items"]["C"]
    assert (items["V7 throughput"], items["V8 batch latency"]) == expected


def test_noise_above_the_tolerance_decides_nothing() -> None:
    result = verdict(_all(A={"events_per_s": 1300.0}))
    assert result["items"]["C"]["V7 throughput"] == INCONCLUSIVE
    assert result["overall"] == INCONCLUSIVE


def test_noise_is_the_larger_of_pair_and_spread() -> None:
    assert noise([100.0, 110.0, 105.0]) == pytest.approx(10 / 105)
    assert noise([100.0, 100.0, 150.0]) == pytest.approx(0.5)
