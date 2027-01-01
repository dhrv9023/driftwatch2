"""Scenario and set files: what is accepted and what is refused (gates P7-1, P7-10, P7-11)."""

import json
from pathlib import Path
from typing import Any

import benchmark_files
import pytest
from benchmark_support import made, project, quiet, scenario
from driftwatch_benchmark import registries, schema
from driftwatch_benchmark.schema import Scenario, load_scenario, load_set
from driftwatch_evaluations.files import Refused

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = sorted((ROOT / "benchmarks" / "examples").glob("*.json"))
FAMILIES = {"stable-baseline", "harmful-shift", "benign-shift", "concept-drift", "data-quality",
            "delayed-labels"}  # fmt: skip


def _set(value: Any, path: str, new: Any) -> Any:
    copy = json.loads(json.dumps(value))
    *steps, last = path.split(".")
    at = copy
    for step in steps:
        at = at[int(step) if step.isdigit() else step]
    at[last] = new
    return copy


def _refusal(folder: Path, text: str | bytes) -> str:
    path = folder / "scenario.json"
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    with pytest.raises(Refused) as caught:
        load_scenario(path)
    return str(caught.value)


def test_valid_scenario_loads_with_any_line_ends(tmp_path: Path) -> None:
    text = json.dumps(scenario(), indent=1)
    hashes = set()
    for name, content in (("a", text), ("b", text.replace("\n", "\r\n"))):
        path = tmp_path / name
        path.write_bytes(content.encode())
        hashes.add(load_scenario(path).sha256)
    assert len(hashes) == 1


@pytest.mark.parametrize("name", sorted(Scenario.model_fields))
def test_every_field_is_required(tmp_path: Path, name: str) -> None:
    value = scenario()
    del value[name]
    assert f"{name}: missing" in _refusal(tmp_path, json.dumps(value))


BAD: list[tuple[str, Any, str]] = [
    ("format", "driftwatch-scenario/2", "format"),
    ("scenario_id", "Test", "scenario_id"),
    ("scenario_id", "t\u00e9st", "scenario_id"),
    ("scenario_id", "test\n", "scenario_id"),
    ("scenario_id", "a--b", "scenario_id"),
    ("scenario_id", "../x", "scenario_id"),
    ("scenario_version", 1, "scenario_version"),
    ("scenario_version", "01", "scenario_version"),
    ("title", "a\nb", "title"),
    ("title", "", "title"),
    ("title", "slow | fast", "title"),
    ("title", "[a](b)", "title"),
    ("title", "\u202eback to front", "title"),
    ("kind", "live", "kind"),
    ("runnable", "yes", "runnable"),
    ("detectors", ["latencies"], "detectors: not in the registry"),
    ("detectors", [], "detectors"),
    ("detectors", ["latency", "latency"], "detectors: named twice"),
    ("detectors", ["feature-drift"], "runnable: an entry"),
    ("evidence", ["rumours"], "evidence: not in the registry"),
    ("evidence", ["windows", "windows"], "evidence: named twice"),
    ("fault.type", "made_up", "fault.type: not in the registry"),
    ("fault.unit", "share", "fault.unit: not that of the type"),
    ("fault.levels", [], "levels"),
    ("fault.levels.0.level", True, "level"),
    ("fault.levels.0.level", -1, "level"),
    ("fault.levels.0.level", "degraded", "fault.levels: a name only for a prompt"),
    ("fault.levels.0.level", 1500, "fault.levels: named twice"),
    ("fault.levels.0.expected", 1, "expected"),
    ("fault.harmful", False, "fault.levels: expected although harmless"),
    ("fault", None, "without a fault"),
    ("injection.point", "none", "injection.point: none although there is a fault"),
    ("injection.point", "magic", "injection.point: not in the registry"),
    ("injection.workload", "magic", "injection.workload: not in the registry"),
    ("injection.workload", "recorded", "injection.sources: only for recorded data"),
    ("injection.workload", "sample-application", "kind: not that of the workload"),
    ("timeline.requests_per_minute", 0, "requests_per_minute"),
    ("timeline.requests_per_minute", 600, "timeline: too many requests"),
    ("timeline.baseline_s", 1.5, "baseline_s"),
    ("timeline.fault_earliest_s", None, "timeline: the start of the fault is missing"),
    ("timeline.fault_earliest_s", 801, "timeline: the earliest start is after the latest"),
    ("timeline.fault_latest_s", 1800, "timeline: the fault ends after the watch"),
    ("timeline.fault_length_s", 1001, "timeline: the fault ends after the watch"),
    ("expected.judged_per", "request", "judged_per"),
    ("expected.behaviour", "no_alert", "expected.behaviour: does not fit the fault"),
    ("labels.granularity", "day", "labels.granularity: not in the registry"),
    ("labels.granularity", "feature", "runnable: an entry"),
    ("labels.rule", "by_hand", "rule"),
    ("seed", "Ends here\n", "seed"),
    ("kind", "fixture", "kind: not that of the workload"),
]


@pytest.mark.parametrize(("path", "new", "told"), BAD)
def test_wrong_value_is_refused_without_repeating_it(
    tmp_path: Path, path: str, new: Any, told: str
) -> None:
    refusal = _refusal(tmp_path, json.dumps(_set(scenario(), path, new)))
    assert told in refusal
    assert "made_up" not in refusal and "magic" not in refusal and "../x" not in refusal


LIMITS = [
    ("repeats.calibration", 1, schema.MAX_REPEATS),
    ("repeats.held_out", 1, schema.MAX_REPEATS),
    ("timeline.baseline_s", schema.MIN_BASELINE_S, None),
]


@pytest.mark.parametrize(("path", "least", "most"), LIMITS)
def test_numbers_are_accepted_up_to_their_limits(
    tmp_path: Path, path: str, least: int, most: int | None
) -> None:
    for value in (least, *([most] if most else [])):
        made(_set(scenario(), path, value))
    for value in (least - 1, *([most + 1] if most else [])):
        assert path.rsplit(".", 1)[1] in _refusal(
            tmp_path, json.dumps(_set(scenario(), path, value))
        )


def test_lengths_and_counts_at_their_limits(tmp_path: Path) -> None:
    levels = [{"level": n, "expected": False} for n in range(1, schema.MAX_LEVELS + 1)]
    made(_set(scenario(), "fault.levels", levels))
    more = [*levels, {"level": 99, "expected": False}]
    assert "levels" in _refusal(tmp_path, json.dumps(_set(scenario(), "fault.levels", more)))
    made(_set(scenario(), "scenario_id", "a" * 64))
    long = json.dumps(_set(scenario(), "scenario_id", "a" * 65))
    assert "scenario_id" in _refusal(tmp_path, long)


def test_size_and_depth_are_limited(tmp_path: Path) -> None:
    text = json.dumps(scenario())
    path = tmp_path / "scenario.json"
    path.write_text(text + " " * (schema.MAX_FILE_BYTES - len(text)), encoding="utf-8")
    load_scenario(path)
    path.write_text(text + " " * (schema.MAX_FILE_BYTES + 1 - len(text)), encoding="utf-8")
    with pytest.raises(Refused, match="larger than"):
        load_scenario(path)
    deep = json.dumps(_set(scenario(), "title", json.loads("[" * 8 + "]" * 8)))
    assert "nested deeper than" in _refusal(tmp_path, deep)
    assert "not valid JSON" in _refusal(tmp_path, "[" * 60_000)


@pytest.mark.parametrize(
    "text",
    [
        b"",
        b"\xff\xfe{}",
        b"[]",
        b"null",
        b'{"format": "driftwatch-scenario/1", "format": "driftwatch-scenario/1"}',
        json.dumps(scenario()).replace("1500", "NaN").encode(),
        json.dumps(scenario()).replace("1500", "1e999").encode(),
        json.dumps(scenario() | {"password-hunter2": 1}).encode(),
    ],
)
def test_hostile_file_is_refused_with_a_fixed_text(tmp_path: Path, text: bytes) -> None:
    refusal = _refusal(tmp_path, text)
    assert refusal.startswith("scenario.json")
    assert "hunter2" not in refusal


# ----- sets


def test_set_loads_and_notices_an_edited_scenario(tmp_path: Path) -> None:
    path = project(tmp_path, scenario(), quiet())
    found, scenarios = load_set(path)
    assert [s.scenario_id for s in scenarios] == ["test-latency", "test-quiet"]
    assert found.kind == "synthetic"
    file = path.parent / "test-latency.json"
    file.write_text(file.read_text("utf-8").replace("1500", "1501"), encoding="utf-8")
    with pytest.raises(Refused, match="another content"):
        load_set(path)


def test_set_refuses_what_does_not_belong_together(tmp_path: Path) -> None:
    fixture = tmp_path / "kind"
    path = project(fixture, scenario())
    value = json.loads(path.read_text("utf-8"))
    for changes, told in (
        ({"kind": "fixture"}, "another kind than the set"),
        ({"scenarios": value["scenarios"] * 2}, "named twice"),
        ({"scenarios": []}, "scenarios"),
        ({"scenarios": [value["scenarios"][0] | {"file": "a/../../x"}]}, "stay in its folder"),
        ({"scenarios": [value["scenarios"][0] | {"file": "/etc/x"}]}, "file"),
        ({"scenarios": [value["scenarios"][0] | {"file": "C:\\x"}]}, "file"),
        ({"scenarios": [value["scenarios"][0] | {"file": "absent.json"}]}, "cannot be read"),
    ):
        path.write_text(json.dumps(value | changes), encoding="utf-8")
        with pytest.raises(Refused, match=told):
            load_set(path)


def test_declaration_cannot_be_run(tmp_path: Path) -> None:
    path = project(tmp_path, scenario(runnable=False))
    with pytest.raises(Refused, match="only a declaration"):
        load_set(path)


# ----- the files of the repository


def test_every_scenario_family_of_phase_8_can_be_declared_and_not_run() -> None:
    found = {path.stem.removeprefix("p8-"): load_scenario(path) for path in EXAMPLES}
    assert set(found) == FAMILIES
    assert not any(one.runnable for one in found.values())
    assert {one.labels.granularity for one in found.values()} == {"feature", "scenario"}
    # Evidence without a request, as a feature detector has it.
    assert all("requests" not in one.evidence for one in found.values())
    for path in EXAMPLES:
        with pytest.raises(ValueError, match="runnable"):
            made(json.loads(path.read_text("utf-8")) | {"runnable": True})


def test_scenario_files_hold_the_pre_registered_values() -> None:
    assert benchmark_files.main() == 0
    kept = {p.relative_to(ROOT / "benchmarks").as_posix()
            for p in (ROOT / "benchmarks" / "scenarios").glob("*")}  # fmt: skip
    assert kept <= set(benchmark_files.files())
    text = (ROOT / "docs" / "phase-7" / "PREREGISTRATION.md").read_text("utf-8")
    table = text[text.index("## 3.") : text.index("## 4.")]
    told = {
        "retrieval-degradation": "0.10, 0.25, 0.50, 0.75, 1.00",
        "weaker-model-stub": "0.10, 0.25, 0.50, 0.75, 1.00",
        "groundedness-regression": "0.10, 0.20, 0.30, 0.40, 0.50, 0.75",
        "token-increase-input": "1.10, 1.25, 1.50, 2.00, 3.00",
        "token-increase-output": "1.10, 1.25, 1.50, 2.00, 3.00",
        "latency-increase": "50, 150, 300, 450, 700, 1,400",
    }
    for name, levels in told.items():
        row = next(line for line in table.splitlines() if line.startswith(f"| `{name}` |"))
        assert levels in row
        found = made(benchmark_files.files()[f"scenarios/{name}-1.json"])
        assert found.fault is not None
        assert [level.level for level in found.fault.levels] == [
            float(one) for one in levels.replace("1,400", "1400").split(", ")
        ]
        least = {"latency-increase": 450.0}.get(name, 1.5 if name.startswith("token") else 0.5)
        assert [x.level for x in found.fault.levels if x.expected] == [
            x.level for x in found.fault.levels if isinstance(x.level, float) and x.level >= least
        ]


def test_registries_name_only_the_detectors_that_exist() -> None:
    from driftwatch_detection.config import load_current

    runnable = {name for name, entry in registries.DETECTORS.items() if entry.runnable}
    assert runnable == {config.detector_id for config in load_current()}
