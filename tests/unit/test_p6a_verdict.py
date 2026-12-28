"""The verdicts of the measurements of Phase 6A (docs/phase-6a/PREREGISTRATION.md 5 to 7)."""

import json
from pathlib import Path
from typing import Any

import pytest
from p3_12_verdict import FAIL, INCONCLUSIVE, PASS
from p6a_verdict import profile_verdict, quiet_verdict, stale_verdict

OUTPUTS = Path(__file__).parents[2] / "docs" / "evidence" / "phase-6a" / "outputs"
WINDOWS = {"latency": 24, "quality": 12}


def _run(condition: str, **changes: Any) -> dict[str, Any]:
    """A run exactly at every threshold."""
    return {
        "condition": condition,
        "valid": True,
        "aborted_low_memory": False,
        "vm": {"available_min_mib": 400.0, "oom_kill_change": 0},
        "containers": [{"restarts": 0, "oom_killed": False}],
        "host_available_min_mb": 1536.0,
        "accepted": 10_000,
        "load_rows": 10_000,
        "balanced": True,
        "models_at_end": ["m"] if condition == "M" else [],
        "chosen_model_at_end": condition == "M",
        "generations": 5,
        "generations_failed": 0,
        "detections_after_load_start": 30,
        "heartbeat_age_s": 120.0,
        "events_per_s": 1000.0,
        "batch_p95_ms": 100.0,
    } | changes


def _all(**changes: dict[str, Any]) -> list[dict[str, Any]]:
    runs = [_run(k) for k in "AAAADDDMMM"]
    for condition, change in changes.items():
        next(run for run in runs if run["condition"] == condition).update(change)
    return runs


def test_a_profile_exactly_at_every_threshold_is_core() -> None:
    found = profile_verdict(_all())
    assert (found["overall"], found["profile"]) == (PASS, "core")
    assert found["valid_runs"] == {"A": 4, "D": 3, "M": 3}


@pytest.mark.parametrize(
    ("condition", "change", "item"),
    [
        ("D", {"vm": {"available_min_mib": 399.9, "oom_kill_change": 0}}, "W2 VM memory"),
        ("D", {"containers": [{"restarts": 1, "oom_killed": False}]}, "W3 no exhaustion"),
        ("M", {"host_available_min_mb": 1535.9}, "W4 host memory"),
        ("A", {"load_rows": 9_999}, "W5 no event lost"),
        ("D", {"detections_after_load_start": 29}, "W6 runner really worked"),
        ("D", {"heartbeat_age_s": 120.1}, "W6 runner really worked"),
        ("M", {"heartbeat_age_s": None}, "W6 runner really worked"),
        ("M", {"generations_failed": 1}, "W6 runner really worked"),
        ("M", {"chosen_model_at_end": False}, "W6 runner really worked"),
        ("A", {"models_at_end": ["m"]}, "W6 runner really worked"),
        ("D", {"models_at_end": ["m"]}, "W6 runner really worked"),
    ],
)
def test_one_run_past_a_threshold_makes_the_profile_optional(
    condition: str, change: dict[str, Any], item: str
) -> None:
    found = profile_verdict(_all(**{condition: change}))
    assert (found["overall"], found["profile"]) == (FAIL, "detection")
    assert found["items"][condition][item] == FAIL


@pytest.mark.parametrize(
    ("condition", "name", "good", "bad"),
    [
        ("D", "events_per_s", 850.0, 849.0),
        ("D", "batch_p95_ms", 130.0, 130.2),
        ("M", "events_per_s", 750.0, 749.0),
        ("M", "batch_p95_ms", 160.0, 160.2),
    ],
)
def test_the_relative_limits_of_the_profile(
    condition: str, name: str, good: float, bad: float
) -> None:
    for value, wanted in ((good, PASS), (bad, FAIL)):
        runs = [_run(k, **({name: value} if k == condition else {})) for k in "AAAADDDMMM"]
        assert profile_verdict(runs)["overall"] == wanted


def test_too_few_valid_runs_or_too_much_noise_decide_nothing() -> None:
    few = profile_verdict(_all(D={"valid": False}))
    noisy = profile_verdict(_all(A={"events_per_s": 1200.0}))
    for found in (few, noisy):
        assert (found["overall"], found["profile"]) == (INCONCLUSIVE, "detection")
    starved = profile_verdict(_all(M={"valid": False, "aborted_low_memory": True}))
    assert starved["overall"] == FAIL


def test_quiet_needs_no_alert_and_most_windows_ok() -> None:
    states = {"latency": {"ok": 20, "insufficient_data": 4}, "quality": {"ok": 12}}
    found = quiet_verdict(states, {}, WINDOWS)
    assert [one["result"] for one in found.values()] == [PASS, PASS]
    assert found["latency"]["share_detected_upper_95"] == 0.1173
    assert found["quality"]["share_detected_upper_95"] == 0.2209


@pytest.mark.parametrize(
    ("states", "alerts"),
    [
        ({"ok": 19, "insufficient_data": 5}, 0),  # 79 percent.
        ({"ok": 24}, 1),
        ({"ok": 23, "detected": 1}, 0),
        ({"ok": 19}, 0),  # A missing window is not a good one.
        ({}, 0),
    ],
)
def test_noise_or_silence_is_not_quiet(states: dict[str, int], alerts: int) -> None:
    found = quiet_verdict({"latency": states}, {"latency": alerts}, {"latency": 24})["latency"]
    assert found["result"] == FAIL
    assert found["missing"] == 24 - sum(states.values())


@pytest.mark.parametrize(
    ("values", "result"),
    [
        ((150.0, 120.1, 120.0, 0, 0), PASS),
        ((150.1, 121.0, 10.0, 0, 0), FAIL),
        ((None, None, 10.0, 0, 0), FAIL),
        ((130.0, 120.0, 10.0, 0, 0), FAIL),
        ((130.0, 121.0, 120.1, 0, 0), FAIL),
        ((130.0, 121.0, None, 0, 0), FAIL),
        ((130.0, 121.0, 10.0, 1, 0), FAIL),
        ((130.0, 121.0, 10.0, 0, 1), FAIL),
    ],
)
def test_the_limits_of_staleness(values: tuple[Any, ...], result: str) -> None:
    assert stale_verdict(*values) == result


def test_the_kept_verdict_follows_from_the_kept_runs() -> None:
    """Before the measurement there is nothing to compare, and the document check says so."""
    path = OUTPUTS / "i1" / "sequence.json"
    if path.exists():
        kept = json.loads(path.read_text(encoding="utf-8"))
        assert profile_verdict(kept["runs"][1:]) == kept["verdict"]
