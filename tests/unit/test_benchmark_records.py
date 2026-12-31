"""Stored results, their hashes and the exports (gates P7-6, P7-7, P7-9, P7-10; AR-22)."""

import csv
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from benchmark_support import at, made, quiet, result, run, scenario
from driftwatch_benchmark import records, report
from driftwatch_benchmark.records import as_file, planned, read_result, run_seed
from driftwatch_cli import benchmark
from driftwatch_evaluations.files import Refused, value_hash
from pydantic import ValidationError

FAULT = (22.0, 40.0)


def _result(controls: bool = False) -> records.Result:
    runs = [
        run(states="oooooo", fault=FAULT, level=20.0),
        run(states="odoodd", alerts=[(15, 21), (30, 36)], fault=FAULT),
        run(quiet(), states="oooiin"),
    ]
    return result([scenario(), quiet()], runs, planned=3, controls=controls)


def _stored(folder: Path, value: Any) -> Path:
    path = folder / "results.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def test_result_survives_the_way_to_a_file_and_back(tmp_path: Path) -> None:
    before = _result()
    after, sha256 = read_result(_stored(tmp_path, as_file(before)))
    assert after == before
    assert sha256 == as_file(before)["result_sha256"]
    assert after.missing() == []


def _edit(value: Any, path: list[Any], new: Any) -> None:
    for step in path[:-1]:
        value = value[step]
    value[path[-1]] = new


EDITS: list[tuple[list[Any], Any]] = [
    (["runs", 1, "series", "latency", "states", 2], "detected"),
    (["runs", 1, "alerts", 0, "created_at"], "2030-01-01T00:30:00Z"),
    (["runs", 1, "fault_start"], "2030-01-01T00:20:00Z"),
    (["runs", 1, "invalid"], ["mains_lost"]),
    (["runs", 1, "expected"], False),
    (["header", "kind"], "live-model"),
    (["header", "freeze_sha256"], "0" * 64),
    (["scenarios", 0, "title"], "Another"),
]


@pytest.mark.parametrize(("path", "new"), EDITS)
def test_any_edit_by_hand_is_found(tmp_path: Path, path: list[Any], new: Any) -> None:
    value = as_file(_result())
    _edit(value, path, new)
    with pytest.raises(Refused, match="hash"):
        read_result(_stored(tmp_path, value))


def test_edit_with_only_the_outer_hash_made_again_is_found(tmp_path: Path) -> None:
    value = as_file(_result())
    _edit(value, ["runs", 1, "series", "latency", "states", 2], "detected")
    body = {k: v for k, v in value.items() if k != "result_sha256"}
    with pytest.raises(Refused, match=r"runs\.1"):
        read_result(_stored(tmp_path, body | {"result_sha256": value_hash(body)}))


def test_dropped_run_is_missing_even_with_right_hashes(tmp_path: Path) -> None:
    whole = _result()
    less = whole.model_copy(update={"runs": whole.runs[1:]})
    found, _ = read_result(_stored(tmp_path, as_file(less)))
    assert found.missing() == [("test-latency@1", "20.0", 1)]
    text = report.exports(found, "0" * 64)["report.md"]
    assert "INCOMPLETE" in text and "test-latency@1 20.0 1 | missing" in text


def test_result_refuses_what_does_not_belong_together() -> None:
    whole = _result()
    other = run(scenario("test-other"), states="oooooo", fault=FAULT)
    twice = [*whole.runs, whole.runs[0]]
    held_out = run(quiet(), states="oooooo", split="held_out", repeat=2)
    for runs in ([other], twice, [held_out]):
        with pytest.raises(ValueError, match="run"):
            records.Result(header=whole.header, scenarios=whole.scenarios, runs=runs)


@pytest.mark.parametrize(
    "text", ["[]", "{}", '{"format": "driftwatch-benchmark-result/1"}', "x", '{"format": "x"}']
)
def test_other_files_are_not_results(tmp_path: Path, text: str) -> None:
    path = tmp_path / "results.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(Refused):
        read_result(path)


def test_invalid_run_is_listed_and_not_counted() -> None:
    whole = _result()
    bad = whole.runs[1].model_copy(update={"invalid": ["database_failed"]})
    again = whole.runs[1].model_copy(update={"attempt": 2})
    both = records.Result(
        header=whole.header, scenarios=whole.scenarios, runs=[whole.runs[0], bad, again,
                                                              whole.runs[2]]
    )  # fmt: skip
    assert both.missing() == []
    found = report.analysis(both, "0" * 64)
    assert found["invalid_runs"] == [
        {"run": "test-latency@1 level 1500 repeat 1", "attempt": 1, "reasons": ["database_failed"]}
    ]
    row = next(r for r in found["rows"] if r["level"] == "1500")
    assert row["runs"]["runs"] == 1


def test_run_without_a_valid_record_is_missing() -> None:
    whole = _result()
    bad = whole.runs[1].model_copy(update={"invalid": ["database_failed"]})
    short = whole.model_copy(update={"runs": [whole.runs[0], bad, whole.runs[2]]})
    assert short.missing() == [("test-latency@1", "1500.0", 1)]
    assert not benchmark.Done(short, "0" * 64, {}).complete
    assert benchmark.Done(whole, "0" * 64, {}).complete


@pytest.mark.parametrize(
    "changes",
    [
        {"baseline_end": at(11)},  # After the begin of the watch.
        {"fault_start": at(9)},
        {"fault_end": at(41)},
        {"fault_start": at(35), "fault_end": at(30)},
        {"fault_end": None},
    ],
)
def test_run_with_times_out_of_order_is_refused(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="not in order"):
        run(states="oooooo", fault=FAULT, **changes)


# ----- seeds


def test_seeds_differ_between_splits_levels_and_repeats() -> None:
    chosen = made(scenario())
    seeds = [
        run_seed(chosen.seed, split, chosen, level, repeat)
        for split in ("calibration", "held_out")
        for level in (20.0, 1500.0, "degraded", None)
        for repeat in range(1, 21)
    ]
    assert len(set(seeds)) == len(seeds)
    assert run_seed("s", "held_out", chosen, 20, 1) == run_seed("s", "held_out", chosen, 20.0, 1)


def test_every_level_and_repeat_is_planned() -> None:
    assert planned(made(scenario()), "held_out") == [
        (20.0, False, 1), (20.0, False, 2), (1500.0, True, 1), (1500.0, True, 2),
    ]  # fmt: skip
    assert planned(made(quiet()), "calibration") == [(None, False, 1)]


# ----- the exports


def _tables(text: str) -> list[tuple[str, list[str]]]:
    """(the heading above, the header cells) of every table in the Markdown."""
    found, heading, before = [], "", ""
    for line in text.splitlines():
        if line.startswith("#"):
            heading = line
        if line.startswith("| ---"):
            found.append((heading, [cell.strip() for cell in before.split("|")[1:-1]]))
        before = line
    return found


PER_WINDOW = {"TP", "FP", "FN", "TN", "Precision", "Recall", "F1", "Specificity"}
PER_RUN = {"Runs", "Missed", "Missed share", "Median time-to-detect", "Alerts", "False alerts"}


def test_every_table_of_figures_names_one_unit() -> None:
    text = report.exports(_result(), "0" * 64)["report.md"]
    seen = set()
    for heading, head in _tables(text):
        windows, runs = PER_WINDOW & set(head), PER_RUN & set(head)
        assert not (windows and runs), heading
        if windows:
            assert "(unit: detector window)" in heading
        if runs:
            assert "(unit: scenario run)" in heading
        seen |= windows | runs
    assert seen == PER_WINDOW | PER_RUN


def test_csv_files_have_one_unit_and_one_kind_each() -> None:
    files = report.exports(_result(), "0" * 64)
    for name, unit in (("windows.csv", "detector window"), ("runs.csv", "scenario run")):
        rows = list(csv.DictReader(io.StringIO(files[name])))
        assert rows and {row["unit"] for row in rows} == {unit}
        assert {row["kind"] for row in rows} == {"synthetic"}
    windows = list(csv.DictReader(io.StringIO(files["windows.csv"])))
    assert not any("ttd" in key or "missed" in key for key in windows[0])
    clean = next(row for row in windows if row["scenario"] == "test-quiet@1")
    assert clean["recall"] == clean["precision"] == "undefined"


def test_formats_agree_with_each_other() -> None:
    files = report.exports(_result(), "0" * 64)
    found = json.loads(files["report.json"])
    windows = list(csv.DictReader(io.StringIO(files["windows.csv"])))
    runs = list(csv.DictReader(io.StringIO(files["runs.csv"])))
    assert len(found["rows"]) == len(windows) == len(runs)
    for row, window, one in zip(found["rows"], windows, runs, strict=True):
        recall = row["windows"]["recall"]["value"]
        assert window["recall"] == ("undefined" if recall is None else str(recall))
        assert int(window["true_positive"]) == row["windows"]["true_positive"]
        assert int(one["missed"]) == row["runs"]["missed"]
        assert f"| {row['scenario']} | {row['level']} |" in files["report.md"]


def test_misses_and_false_alerts_are_all_listed() -> None:
    text = report.exports(_result(), "0" * 64)["report.md"]
    listed = text[text.index("## Every miss") : text.index("## Runs that are missing")]
    assert "| test-latency@1 | 20 | latency | 1 | none |" in listed
    assert "| test-latency@1 | 1500 | latency | none | 1 |" in listed


def test_weak_detector_is_called_weak() -> None:
    value = scenario() | {"repeats": {"calibration": 20, "held_out": 20}}
    calm = quiet() | {"repeats": {"calibration": 80, "held_out": 80}}
    runs = [run(value, states="oooooo", fault=FAULT, repeat=n + 1) for n in range(20)]
    runs += [run(calm, states="oooooo", repeat=n + 1) for n in range(80)]
    text = report.exports(result([value, calm], runs, planned=120), "0" * 64)["report.md"]
    assert "| test-latency@1 | latency | 0 of 20 | 0.000 [0.000, 0.168] |" in text
    assert "**weak** |" in text and "**meets the bar here** |" not in text


def test_live_results_get_no_verdict() -> None:
    value = scenario(kind="live-model")
    value["injection"] = value["injection"] | {"workload": "sample-application"}
    record = run(value, states="oooddd", alerts=[(25, 31)], fault=FAULT)
    found = report.analysis(result([value], [record]), "0" * 64)
    assert {v["verdict"] for v in found["verdicts"]} == {"not formed"}


CLAIMS = re.compile(
    r"(?i)\b(?:outperforms?|superior|best|leading|state[- ]of[- ]the[- ]art|guarantees?|"
    r"industry|competitors?|(?<!no )human[- ]validated|trusted)\b"
)


def test_report_claims_nothing_beyond_its_figures() -> None:
    files = report.exports(_result(controls=True), "0" * 64)
    for name, text in files.items():
        assert not CLAIMS.search(text), name
    text = files["report.md"]
    assert "ADVISORY" in text and "not a comparison" in text and "synthetic" in text


_SCRIPT = """
import sys
from pathlib import Path
from driftwatch_benchmark import records, report
for name, text in sorted(report.exports(*records.read_result(Path(sys.argv[1]))).items()):
    sys.stdout.buffer.write(f"{name}\\n{text}".encode())
"""


def test_exports_are_the_same_in_every_process(tmp_path: Path) -> None:
    path = _stored(tmp_path, as_file(_result(controls=True)))
    outputs = {
        subprocess.run(  # noqa: S603 - this interpreter and a constant
            [sys.executable, "-c", _SCRIPT, str(path)],
            env=os.environ | {"PYTHONHASHSEED": seed},
            capture_output=True,
            check=True,
        ).stdout
        for seed in ("0", "1", "4242")
    }
    assert len(outputs) == 1 and len(outputs.pop()) > 1000
