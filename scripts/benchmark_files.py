"""Writes the scenario files, sets and splits of Phase 7 from the values of the pre-registration.

    uv run --locked python scripts/benchmark_files.py            # compare with the files
    uv run --locked python scripts/benchmark_files.py --write    # write what is missing

The files are what the benchmark reads and what a freeze fixes; this script only saves typing and
shows that they hold the pre-registered values (docs/phase-7/PREREGISTRATION.md). It never
replaces a file that exists.
"""

import json
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any, Final

from driftwatch_benchmark.schema import Scenario
from driftwatch_evaluations.files import file_hash

ROOT: Final = Path(__file__).resolve().parents[1]
FOLDER: Final = ROOT / "benchmarks"
V2: Final = "docs/evidence/phase-6/release-v2"
SPLIT_RULE: Final = "driftwatch-7-split-1:"
TIME: Final = {"requests_per_minute": 12, "baseline_s": 1800, "watch_s": 4800}
FAULT: Final = {"fault_earliest_s": 1800, "fault_latest_s": 2400, "fault_length_s": None}
QUIET: Final = {"fault_earliest_s": None, "fault_latest_s": None, "fault_length_s": None}
SHARES: Final = (0.1, 0.25, 0.5, 0.75, 1.0)
FACTORS: Final = (1.1, 1.25, 1.5, 2.0, 3.0)
WORKLOAD: Final = {
    "fixture": "recorded",
    "synthetic": "generated",
    "live-model": "sample-application",
}
ALL: Final = ["latency", "tokens-input", "tokens-output", "quality"]


def splits() -> dict[str, Any]:
    """Approved questions and drafts apart, each ordered by a hash; ten of each to a side."""
    found: dict[str, list[str]] = {"calibration": [], "held_out": []}
    for numbers in (range(1, 21), range(21, 41)):
        ids = sorted(
            (f"q{n:02}" for n in numbers),
            key=lambda i: sha256(f"{SPLIT_RULE}{i}".encode()).digest(),
        )
        found["calibration"] += ids[:10]
        found["held_out"] += ids[10:]
    rule = f"SHA-256 of '{SPLIT_RULE}' and the id; q01 to q20 and q21 to q40 apart; ten to a side"
    return {"format": "driftwatch-benchmark-splits/1", "rule": rule} | {
        name: sorted(ids) for name, ids in found.items()
    }


def _source(folder: str, *arms: str) -> dict[str, Any]:
    file = f"{folder}/saved-run.json"
    return {"file": file, "sha256": file_hash(ROOT / file), "arms": [*arms]}


def _scenario(
    name: str, title: str, kind: str, detectors: list[str], point: str,
    fault: tuple[str, str, bool, list[tuple[float | str, bool]]] | None,
    held_out: int = 20, changed: dict[str, Any] | None = None,
) -> dict[str, Any]:  # fmt: skip
    recorded = kind == "fixture"
    harmful = fault is not None and fault[2]
    return {
        "format": "driftwatch-scenario/1",
        "scenario_id": name,
        "scenario_version": "1",
        "title": title,
        "kind": kind,
        "runnable": True,
        "detectors": detectors,
        "fault": None
        if fault is None
        else {
            "type": fault[0],
            "unit": fault[1],
            "harmful": fault[2],
            "levels": [{"level": level, "expected": meant} for level, meant in fault[3]],
        },
        "injection": {
            "point": point,
            "workload": WORKLOAD[kind],
            "sources": [
                _source(f"{V2}/m2-degraded-2", "baseline", "repeat"),
                _source(f"{V2}/m3-reworded", "baseline", "repeat"),
            ]
            if recorded
            else [],
            "changed": changed or {},
        },
        "timeline": TIME | (QUIET if fault is None else FAULT),
        "expected": {
            "judged_per": "window",
            "behaviour": "alert_from_expected_levels" if harmful else "no_alert",
        },
        "labels": {"granularity": "window", "rule": "overlap_with_fault_window"},
        "evidence": ["requests", "traces", "windows"],
        "seed": "driftwatch-7",
        "repeats": {"calibration": 5, "held_out": held_out},
    }


def live_scenarios() -> list[dict[str, Any]]:
    """In the order of their priority (section 9). The timeline is that of the held-out course;
    the calibration has a shorter one, in ``driftwatch_benchmark.live``."""
    prompts = {
        name: {
            "file": f"release/prompts/{name}.json",
            "sha256": file_hash(ROOT / f"release/prompts/{name}.json"),
            "arms": ["prompt"],
        }
        for name in ("degraded", "degraded-2")
    }
    found = [
        _scenario("live-no-fault", "The sample application without any change", "live-model", ALL,
                  "none", None),
        _scenario("live-latency-increase", "Time added to each chat call", "live-model",
                  ["latency"], "adapter_wrapper",
                  ("latency_increase", "ms", True, [(700.0, True)])),
        _scenario("live-token-increase", "The model reports twice the tokens, input and output",
                  "live-model", ["tokens-input", "tokens-output"], "usage_inflation",
                  ("token_increase", "factor", True, [(2.0, True)])),
        _scenario("live-retrieval-degradation",
                  "Each question gets the passages found for the next one", "live-model",
                  ["quality"], "retrieval_change",
                  ("retrieval_degradation", "share", True, [(1.0, True)])),
        _scenario("live-prompt-regression", "A degraded prompt of Phase 6 is in use",
                  "live-model", ["quality"], "prompt_change",
                  ("prompt_regression", "prompt", True, [("degraded", True), ("degraded-2", True)]),
                  changed=prompts),
    ]  # fmt: skip
    for one in found:
        one["repeats"] = {"calibration": 1, "held_out": 1}
        one["timeline"] = {"requests_per_minute": 30, "baseline_s": 1200, "watch_s": 1800} | (
            QUIET
            if one["fault"] is None
            else {"fault_earliest_s": 660, "fault_latest_s": 840, "fault_length_s": None}
        )
    return found


def _from(levels: tuple[float, ...], least: float) -> list[tuple[float | str, bool]]:
    return [(level, level >= least) for level in levels]


def scenarios() -> list[dict[str, Any]]:
    degraded = {
        "degraded": _source("docs/evidence/phase-6/release/i2-degraded", "candidate"),
        "degraded-2": _source(f"{V2}/m2-degraded-2", "candidate"),
    }
    shares = (0.1, 0.2, 0.3, 0.4, 0.5, 0.75)
    delays = (50.0, 150.0, 300.0, 450.0, 700.0, 1400.0)
    return [
        _scenario("prompt-regression", "Recorded answers to a degraded prompt take over", "fixture",
                  ["quality"], "prompt_change",
                  ("prompt_regression", "prompt", True, [("degraded", True), ("degraded-2", True)]),
                  changed=degraded),
        _scenario("retrieval-degradation", "A share of requests gets passages that do not fit",
                  "synthetic", ["quality"], "retrieval_change",
                  ("retrieval_degradation", "share", True, _from(SHARES, 0.5))),
        _scenario("weaker-model-stub", "A degraded stub gives a share of answers without support",
                  "synthetic", ["quality"], "adapter_wrapper",
                  ("weaker_model", "share", True, _from(SHARES, 0.5))),
        _scenario("groundedness-regression", "A share of recorded answers loses its support",
                  "fixture", ["quality"], "dataset_transform",
                  ("groundedness_regression", "share", True, _from(shares, 0.5))),
        _scenario("token-increase-input", "Reported input tokens times a factor", "fixture",
                  ["tokens-input"], "usage_inflation",
                  ("token_increase_input", "factor", True, _from(FACTORS, 1.5))),
        _scenario("token-increase-output", "Reported output tokens times a factor", "fixture",
                  ["tokens-output"], "usage_inflation",
                  ("token_increase_output", "factor", True, _from(FACTORS, 1.5))),
        _scenario("latency-increase", "Time added to each model call", "fixture", ["latency"],
                  "adapter_wrapper", ("latency_increase", "ms", True, _from(delays, 450.0))),
        _scenario("no-fault", "Recorded answers without any change", "fixture", ALL,
                  "none", None, 80),
        _scenario("no-fault-synthetic", "Made-up requests without any change", "synthetic", ALL,
                  "none", None, 80),
        _scenario("benign-question-mix", "Half of the questions is asked three times as often",
                  "fixture", ALL, "dataset_transform",
                  ("question_mix", "weight", False, [(3.0, False)]), 80),
    ]  # fmt: skip


def _set(name: str, kind: str, controls: bool) -> dict[str, Any]:
    chosen = [s for s in [*scenarios(), *live_scenarios()] if s["kind"] == kind]
    return {
        "format": "driftwatch-scenario-set/1",
        "set_id": name,
        "set_version": "1",
        "kind": kind,
        "controls": controls,
        "scenarios": [
            {
                "file": f"scenarios/{s['scenario_id']}-1.json",
                "sha256": Scenario.model_validate(s).sha256,
            }
            for s in chosen
        ],
    }


def files() -> dict[str, dict[str, Any]]:
    found = {f"scenarios/{s['scenario_id']}-1.json": s for s in [*scenarios(), *live_scenarios()]}
    return found | {
        "splits.json": splits(),
        "fixture-1.json": _set("fixture", "fixture", controls=True),
        "synthetic-1.json": _set("synthetic", "synthetic", controls=False),
        "live-1.json": _set("live", "live-model", controls=False),
    }


def main() -> int:
    wrong = 0
    for name, value in files().items():
        path = FOLDER / name
        if "--write" in sys.argv[1:] and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8", newline="\n")
        same = path.exists() and json.loads(path.read_text(encoding="utf-8")) == value
        wrong += not same
        if not same:
            print(f"{name}: not what the pre-registration gives")
    print(f"{len(files())} files, {wrong} differ")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
