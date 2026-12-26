"""The verdict of gate P4-11 (docs/phase-4/OBSERVABILITY-MEASUREMENT.md section 5)."""

import json
from pathlib import Path
from typing import Any

import pytest
from p3_12_verdict import FAIL, INCONCLUSIVE, PASS
from p4_11_verdict import invalid_reasons, recompute, verdict, write_host, write_vm
from vm_sampler import Sample

RESULTS = Path(__file__).parents[2] / "docs" / "evidence" / "phase-4" / "p4-11"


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
        "targets_up_at_end": ["api", "worker"],
        "grafana_queries": 40,
        "grafana_queries_failed": 0,
        "alerts_fired": ["QueueGrowing"] if condition != "A" else [],
        "events_per_s": 1000.0,
        "batch_p95_ms": 100.0,
    } | changes


def _all(**changes: dict[str, Any]) -> list[dict[str, Any]]:
    runs = [_run(k) for k in "AAAAOOOMMM"]
    for condition, change in changes.items():
        next(run for run in runs if run["condition"] == condition).update(change)
    return runs


def test_everything_exactly_at_its_threshold_passes() -> None:
    result = verdict(_all())
    assert result["overall"] == PASS
    assert result["valid_runs"] == {"A": 4, "O": 3, "M": 3}
    assert {len(found) for found in result["items"].values()} == {7, 9}


@pytest.mark.parametrize(
    ("condition", "change", "item"),
    [
        ("O", {"vm": {"available_min_mib": 399.9, "oom_kill_change": 0}}, "W2 VM memory"),
        ("A", {"vm": {"available_min_mib": 900.0, "oom_kill_change": 1}}, "W3 no exhaustion"),
        ("M", {"containers": [{"restarts": 1, "oom_killed": False}]}, "W3 no exhaustion"),
        ("M", {"containers": []}, "W3 no exhaustion"),
        ("O", {"host_available_min_mb": 1535.9}, "W4 host memory"),
        ("M", {"valid": False, "aborted_low_memory": True}, "W4 host memory"),
        ("A", {"load_rows": 9_999}, "W5 no event lost"),
        ("O", {"balanced": False}, "W5 no event lost"),
        ("A", {"models_at_end": ["m"]}, "W6 services really used"),
        ("O", {"models_at_end": ["m"]}, "W6 services really used"),
        ("O", {"targets_up_at_end": ["api"]}, "W6 services really used"),
        ("O", {"grafana_queries": 0}, "W6 services really used"),
        ("M", {"grafana_queries_failed": 1}, "W6 services really used"),
        ("M", {"chosen_model_at_end": False}, "W6 services really used"),
        ("M", {"generations_failed": 1}, "W6 services really used"),
        ("O", {"alerts_fired": ["DeadLetters"]}, "W7 alerts quiet"),
    ],
)
def test_one_bad_run_fails_its_item(condition: str, change: dict[str, Any], item: str) -> None:
    result = verdict(_all(**{condition: change}))
    assert result["items"][condition][item] == FAIL
    assert result["overall"] == FAIL


def test_too_few_valid_runs_are_never_a_pass() -> None:
    result = verdict(_all(M={"valid": False}))
    assert result["overall"] == INCONCLUSIVE
    assert set(result["items"]["M"].values()) == {INCONCLUSIVE, PASS}  # PASS: the two medians.
    assert verdict([])["overall"] == INCONCLUSIVE


@pytest.mark.parametrize(
    ("condition", "speed", "latency", "expected"),
    [
        ("O", 850.0, 130.0, (PASS, PASS)),
        ("O", 849.0, 131.0, (FAIL, FAIL)),
        ("M", 750.0, 160.0, (PASS, PASS)),
        ("M", 749.0, 161.0, (FAIL, FAIL)),
    ],
)
def test_the_relative_items(
    condition: str, speed: float, latency: float, expected: tuple[str, str]
) -> None:
    runs = _all()
    for run in runs:
        if run["condition"] == condition:
            run |= {"events_per_s": speed, "batch_p95_ms": latency}
    items = verdict(runs)["items"][condition]
    assert (items["W8 throughput"], items["W9 batch latency"]) == expected


def test_noise_above_the_tolerance_decides_nothing() -> None:
    items = verdict(_all(A={"events_per_s": 1200.0}))["items"]
    assert items["O"]["W8 throughput"] == INCONCLUSIVE  # Noise 0.2, tolerance 0.15.
    assert items["M"]["W8 throughput"] == PASS  # Tolerance 0.25.


def test_a_stopped_sampler_is_the_reason_whatever_broke_afterwards() -> None:
    """Phase 3 audit F8: it was reported as "procedure failure: KeyError"."""
    assert invalid_reasons(["7.0 s without a sample"], "KeyError") == [
        "sampler: 7.0 s without a sample"
    ]
    assert invalid_reasons([], "KeyError") == ["procedure failure: KeyError"]
    assert invalid_reasons([], None) == []


def test_the_figures_can_be_recomputed_from_the_files(tmp_path: Path) -> None:
    vm, host = tmp_path / "vm.csv", tmp_path / "host.csv"
    write_vm(vm, [Sample(0.1, 0, 4096, 2048, 0, 3), Sample(1.1, 1, 4096, 1024, 512, 5)])
    write_host(host, [(0.0, 3000.04), (0.5, 2000.06), (1.0, 2500.0)])
    found = recompute(vm, host)
    assert found["vm"]["available_min_mib"] == 1.0
    assert found["vm"]["oom_kill_change"] == 2
    assert found["host_available_min_mb"] == 2000.1
    assert vm.read_text("utf-8").count("\n") == 3


def test_the_published_results_follow_from_their_files() -> None:
    """Every published run and the verdict, from the raw samples. Nothing to do before stage I."""
    for path in RESULTS.glob("sequence.json"):
        record = json.loads(path.read_text("utf-8"))
        for run in record["runs"]:
            stem = f"run-{run['run']:02}-{run['condition']}"
            found = recompute(RESULTS / f"{stem}-vm.csv", RESULTS / f"{stem}-host.csv")
            assert found == {name: run[name] for name in found}, stem
        assert verdict(record["runs"][1:]) == record["verdict"]
