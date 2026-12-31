"""Small scenarios, runs and results for the tests of the benchmark. All of it is made up."""

import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from driftwatch_benchmark.records import Alert, Header, Result, RunRecord, Series, run_seed
from driftwatch_benchmark.schema import Scenario, Split
from driftwatch_evaluations.files import file_hash

T0 = datetime(2030, 1, 1, tzinfo=UTC)
CODES = {"o": "ok", "d": "detected", "i": "insufficient_data", "n": "not_evaluable"}
Json = dict[str, Any]


def at(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


def scenario(name: str = "test-latency", **changes: Any) -> Json:
    """A valid scenario file: 10 minutes of baseline, 30 under watch, made-up requests."""
    value: Json = {
        "format": "driftwatch-scenario/1",
        "scenario_id": name,
        "scenario_version": "1",
        "title": "A test",
        "kind": "synthetic",
        "runnable": True,
        "detectors": ["latency"],
        "fault": {
            "type": "latency_increase",
            "unit": "ms",
            "harmful": True,
            "levels": [{"level": 20, "expected": False}, {"level": 1500, "expected": True}],
        },
        "injection": {
            "point": "adapter_wrapper",
            "workload": "generated",
            "sources": [],
            "changed": {},
        },
        "timeline": {
            "requests_per_minute": 20,
            "baseline_s": 600,
            "watch_s": 1800,
            "fault_earliest_s": 600,
            "fault_latest_s": 800,
            "fault_length_s": None,
        },
        "expected": {"judged_per": "window", "behaviour": "alert_from_expected_levels"},
        "labels": {"granularity": "window", "rule": "overlap_with_fault_window"},
        "evidence": ["requests", "windows"],
        "seed": "test-seed",
        "repeats": {"calibration": 1, "held_out": 2},
    }
    return value | changes


def quiet(name: str = "test-quiet") -> Json:
    """The same without a fault."""
    value = scenario(name, fault=None)
    value["injection"] = value["injection"] | {"point": "none"}
    value["expected"] = value["expected"] | {"behaviour": "no_alert"}
    value["timeline"] = value["timeline"] | {"fault_earliest_s": None, "fault_latest_s": None}
    return value


def made(value: Json) -> Scenario:
    return Scenario.model_validate(value)


def project(root: Path, *values: Json, controls: bool = False, kind: str = "synthetic") -> Path:
    """A folder that looks like the repository to the command. Gives the file of the set."""
    folder = root / "benchmarks"
    folder.mkdir(parents=True)
    members = []
    for value in values:
        name = f"{value['scenario_id']}.json"
        (folder / name).write_text(json.dumps(value), encoding="utf-8")
        members.append({"file": name, "sha256": made(value).sha256})
    splits = {"format": "x", "rule": "x", "calibration": ["q01"], "held_out": ["q02"]}
    (folder / "splits.json").write_text(json.dumps(splits), encoding="utf-8")
    documents = root / "docs" / "phase-7"
    documents.mkdir(parents=True)
    (documents / "PREREGISTRATION.md").write_text("values\n", encoding="utf-8")
    chosen = {
        "format": "driftwatch-scenario-set/1",
        "set_id": "test-set",
        "set_version": "1",
        "kind": kind,
        "controls": controls,
        "scenarios": members,
    }
    path = folder / "set.json"
    path.write_text(json.dumps(chosen), encoding="utf-8")
    return path


def run(
    value: Json | None = None,
    states: str = "",
    alerts: Sequence[tuple[float, float]] = (),
    fault: tuple[float, float] | None = None,
    *,
    detector: str = "latency",
    repeat: int = 1,
    level: float | str | None = 1500.0,
    split: Split = "calibration",
    **changes: Any,
) -> RunRecord:
    """A record with windows of 5 minutes from minute 10 on. ``states`` has one letter for each
    window; an alert is (start of its window, time it was created), in minutes."""
    chosen = made(value or (scenario() if fault else quiet()))
    if fault is None:
        level = None
    record = RunRecord(
        scenario_id=chosen.scenario_id,
        scenario_version=chosen.scenario_version,
        scenario_sha256=chosen.sha256,
        kind=chosen.kind,
        split=split,
        level=level,
        expected=fault is not None and level != 20.0,
        harmful=fault is not None,
        repeat=repeat,
        seed=run_seed(chosen.seed, split, chosen, level, repeat),
        clock="virtual",
        baseline_start=at(0),
        baseline_end=at(10),
        watch_start=at(10),
        watch_end=at(10 + 5 * max(1, len(states))),
        fault_start=None if fault is None else at(fault[0]),
        fault_end=None if fault is None else at(fault[1]),
        requests=100,
        configurations={detector: "0" * 64},
        series={
            detector: Series.model_validate(
                {"first": at(10), "length_s": 300, "states": [CODES[s] for s in states]}
            )
        },
        alerts=[
            Alert(
                detector=detector,
                severity="warning",
                window_start=at(window),
                window_end=at(window + 5),
                created_at=at(created),
            )
            for window, created in alerts
        ],
    )
    return RunRecord.model_validate(record.model_dump() | changes)


def result(values: Sequence[Json], runs: Sequence[RunRecord], *, planned: int = 1,
           controls: bool = False) -> Result:  # fmt: skip
    chosen = [made(value) for value in values]
    header = Header(
        run_id="bench-0123456789ab",
        kind=chosen[0].kind,
        split=runs[0].split if runs else "calibration",
        set_id="test-set",
        set_version="1",
        set_sha256="1" * 64,
        commit="unknown",
        engine_sha256="2" * 64,
        freeze_sha256=None,
        planned_runs=planned,
        controls=controls,
        drafts_note="Made up.",
    )
    return Result(header=header, scenarios=chosen, runs=list(runs))


def recorded_file(root: Path, answers: Sequence[Json]) -> Json:
    """A saved run with one arm, as Phase 6 writes them, and the entry that names it."""
    path = root / "recorded.json"
    path.write_text(json.dumps({"arms": {"baseline": {"answers": list(answers)}}}), "utf-8")
    return {"file": "recorded.json", "sha256": file_hash(path), "arms": ["baseline"]}
