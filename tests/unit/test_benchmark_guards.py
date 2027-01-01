"""The guards: held-out split, splits, place of the output, exit codes (P7-5, P7-12, AR-15, AR-18).

No database: every refusal here comes before one is asked.
"""

import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from benchmark_support import made, project, quiet, scenario
from driftwatch_benchmark import ledger
from driftwatch_benchmark.ledger import HeldOutRefused
from driftwatch_cli import benchmark, main
from driftwatch_cli.benchmark_command import BenchmarkExit
from driftwatch_core.settings import load_settings
from driftwatch_evaluations.files import Refused

ROOT = Path(__file__).resolve().parents[2]
NOW: dict[str, Any] = ledger.freeze_content("a", "b", {"latency": "c"}, "d", [made(scenario())])
CHOSEN = [made(scenario())]


def _frozen(folder: Path, value: dict[str, Any] | None = None) -> Path:
    (folder / ledger.FREEZE).write_text(json.dumps(value or NOW), encoding="utf-8")
    return folder


def _begin(folder: Path, reason: str | None = None, now: dict[str, Any] | None = None) -> str:
    return ledger.begin(folder, "bench-1", "fixture", now or NOW, CHOSEN, reason)


def test_held_out_needs_a_freeze(tmp_path: Path) -> None:
    with pytest.raises(HeldOutRefused, match="freeze first"):
        _begin(tmp_path)
    assert ledger.entries(tmp_path) == []


def test_second_held_out_run_is_refused_and_logged(tmp_path: Path) -> None:
    _frozen(tmp_path)
    _begin(tmp_path)
    with pytest.raises(HeldOutRefused, match="already"):
        _begin(tmp_path)
    with pytest.raises(HeldOutRefused, match="already"):
        _begin(tmp_path, reason="  \n ")
    _begin(tmp_path, reason="the first one\nwas invalid")
    kinds = [(entry["kind"], entry["reason"]) for entry in ledger.entries(tmp_path)]
    assert kinds == [
        ("held_out", None),
        ("refused", None),
        ("refused", None),
        ("held_out", "the first one was invalid"),
    ]


@pytest.mark.parametrize(
    "name", ["pre_registration_sha256", "engine_sha256", "configurations", "splits_sha256"]
)
def test_held_out_refuses_anything_changed_after_the_freeze(tmp_path: Path, name: str) -> None:
    _frozen(tmp_path)
    with pytest.raises(HeldOutRefused, match=name):
        _begin(tmp_path, now=NOW | {name: "other"})
    assert ledger.entries(tmp_path) == []


def test_freeze_covers_the_runner_and_the_scoring(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    names = [path.stem for path in benchmark.ENGINE_FILES]
    assert names == ["benchmark_engine", "benchmark_store", "benchmark_traffic",
                     "labels", "metrics", "intervals"]  # fmt: skip
    before = benchmark.engine_hash()
    for number, path in enumerate(benchmark.ENGINE_FILES):
        changed = tmp_path / path.name
        changed.write_bytes(path.read_bytes() + b"# changed\n")
        files = [*benchmark.ENGINE_FILES]
        files[number] = changed
        monkeypatch.setattr(benchmark, "ENGINE_FILES", files)
        assert benchmark.engine_hash() != before, path.stem
        monkeypatch.undo()


def test_scenario_edited_after_calibration_is_refused(tmp_path: Path) -> None:
    _frozen(tmp_path)
    changed = made(scenario(title="Edited"))
    now = NOW | {"scenarios": {changed.name: changed.sha256}}
    with pytest.raises(HeldOutRefused, match="a scenario is not the one"):
        ledger.begin(tmp_path, "bench-1", "fixture", now, [changed], None)


def test_two_benchmarks_at_once_cannot_both_be_first(tmp_path: Path) -> None:
    _frozen(tmp_path)

    def one(_: int) -> bool:
        try:
            _begin(tmp_path)
        except HeldOutRefused:
            return False
        except PermissionError:
            # Windows says this, not "it exists", of a lock that is being deleted (P7-R7). The run
            # does not begin, which is what counts here; anywhere else it is a mistake.
            if os.name != "nt":
                raise
            return False
        return True

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(one, range(24))) == 1
    assert [e["kind"] for e in ledger.entries(tmp_path)].count("held_out") == 1
    assert not (tmp_path / ledger.LOCK).exists()


def test_live_runs_have_a_freeze_of_their_own(tmp_path: Path) -> None:
    _frozen(tmp_path)
    with pytest.raises(HeldOutRefused, match=ledger.FREEZE_LIVE):
        ledger.begin(tmp_path, "bench-1", "live-model", NOW, CHOSEN, None)


@pytest.mark.parametrize("line", ["{}", "x", '{"kind": "held_out"}', "[]"])
def test_damaged_ledger_is_refused(tmp_path: Path, line: str) -> None:
    _frozen(tmp_path)
    (tmp_path / ledger.LEDGER).write_text(line + "\n", encoding="utf-8")
    with pytest.raises(Refused):
        _begin(tmp_path)


# ----- the splits


def test_splits_of_the_repository_share_nothing_and_are_balanced() -> None:
    found = benchmark.split_questions(ROOT)
    assert not set(found["calibration"]) & set(found["held_out"])
    for ids in found.values():
        assert len(ids) == 20 and sum(one <= "q20" for one in ids) == 10


def test_question_in_both_splits_is_refused(tmp_path: Path) -> None:
    path = project(tmp_path, scenario()).parent / benchmark.SPLITS
    value = json.loads(path.read_text("utf-8"))
    path.write_text(json.dumps(value | {"held_out": ["q01"]}), encoding="utf-8")
    with pytest.raises(Refused, match="twice"):
        benchmark.split_questions(tmp_path)


# ----- the place of the output, for every option that writes

ACTIONS = ("run", "report")


def _command(action: str, set_file: Path, stored: Path, output: str) -> list[str]:
    source = ["--set", str(set_file)] if action == "run" else ["--result", str(stored)]
    return ["benchmark", action, *source, "--output", output]


@pytest.fixture
def place(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    from benchmark_support import result, run
    from driftwatch_benchmark import records, report

    project(tmp_path, scenario(), quiet())
    stored = result([quiet()], [run(quiet(), states="oooooo")])
    (tmp_path / "results.json").write_text(report.json_text(records.as_file(stored)), "utf-8")
    data = tmp_path / "data"
    data.mkdir()
    (data / "dataset.json").write_text("{}", encoding="utf-8")
    full = tmp_path / "evidence"
    full.mkdir()
    (full / "MANIFEST.md").write_text("kept\n", encoding="utf-8")
    (tmp_path / ".git" / "hooks").mkdir(parents=True)
    for name in list(os.environ):
        if name.startswith(("DRIFTWATCH_", "DW_")):
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize(
    "output",
    [
        "data",
        "data/new",
        "data/../data/new",
        "benchmarks",
        "benchmarks/new",
        "evidence",
        "evidence/MANIFEST.md",
        "results.json",
        "results.json/new",
        "benchmarks/held-out-ledger.jsonl/new",
        ".git/hooks",
        "x\0y",
        "x" * 400,
    ],
)
def test_output_is_refused_where_something_could_be_harmed(
    place: Path, action: str, output: str
) -> None:
    (place / "benchmarks" / "held-out-ledger.jsonl").write_text("", encoding="utf-8")
    before = _tree(place)
    command = _command(action, place / "benchmarks" / "set.json", place / "results.json", output)
    assert main.main(command) == 23
    assert _tree(place) == before


@pytest.mark.parametrize("action", ACTIONS)
def test_output_through_a_link_is_judged_by_where_it_leads(place: Path, action: str) -> None:
    try:
        (place / "link").symlink_to(place / "data", target_is_directory=True)
    except OSError:
        pytest.skip("this account cannot make links")
    before = _tree(place)
    command = _command(action, place / "benchmarks/set.json", place / "results.json", "link/new")
    assert main.main(command) == 23
    assert _tree(place) == before


@pytest.mark.skipif(sys.platform == "win32", reason="folders have no read-only mode there")
@pytest.mark.parametrize("action", ACTIONS)
def test_output_in_a_read_only_folder_is_refused(place: Path, action: str) -> None:
    locked = place / "locked"
    locked.mkdir(mode=0o500)
    if os.access(locked, os.W_OK):
        pytest.skip("this account may write everywhere")
    command = _command(action, place / "benchmarks/set.json", place / "results.json", "locked")
    assert main.main(command) == 23


def test_report_is_written_into_a_new_folder_and_never_over_it(place: Path) -> None:
    command = ["benchmark", "report", "--result", "results.json", "--output", "a/b"]
    assert main.main(command) == 0
    assert sorted(p.name for p in (place / "a/b").iterdir()) == [
        "report.json", "report.md", "runs.csv", "windows.csv",
    ]  # fmt: skip
    before = _tree(place)
    assert main.main(command) == 23
    assert _tree(place) == before


# ----- exit codes


def test_refused_scenario_ends_with_20(place: Path) -> None:
    (place / "benchmarks" / "test-quiet.json").write_text("{}", encoding="utf-8")
    assert main.main(["benchmark", "run", "--set", "benchmarks/set.json", "--output", "o"]) == 20
    assert not (place / "o").exists()
    assert main.main(["benchmark", "run", "--set", "absent.json", "--output", "o"]) == 20
    assert main.main(["benchmark", "report", "--result", "absent.json", "--output", "o"]) == 20


def test_changed_result_ends_with_20_and_writes_nothing(place: Path) -> None:
    path = place / "results.json"
    path.write_text(path.read_text("utf-8").replace('"ok"', '"detected"', 1), encoding="utf-8")
    assert main.main(["benchmark", "report", "--result", "results.json", "--output", "o"]) == 20
    assert not (place / "o").exists()


def test_live_set_is_never_run_with_made_up_requests(place: Path) -> None:
    live = Path(__file__).parents[2] / "benchmarks" / "live-1.json"
    options = benchmark.Options(set_file=live, split="calibration", output=place / "new")
    with pytest.raises(Refused, match="a live set is run by"):
        benchmark.run(load_settings(env_file=None), options)
    assert not (place / "new").exists()


def test_missing_password_ends_with_20_before_anything_is_written(place: Path) -> None:
    command = ["benchmark", "run", "--set", "benchmarks/set.json", "--split", "held_out"]
    assert main.main([*command, "--output", "o"]) == 20
    assert ledger.entries(place / "benchmarks") == []


def test_unreachable_database_ends_with_3_without_a_ledger_line(
    place: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("DRIFTWATCH_DATABASE_OWNER_PASSWORD", "o" * 24)
    monkeypatch.setenv("DRIFTWATCH_DATABASE_PASSWORD", "a" * 24)
    monkeypatch.setenv("DRIFTWATCH_DATABASE_PORT", "1")
    command = ["benchmark", "run", "--set", "benchmarks/set.json", "--split", "held_out"]
    assert main.main([*command, "--output", "o"]) == 3
    assert ledger.entries(place / "benchmarks") == []
    told = capsys.readouterr()
    assert "127.0.0.1" not in told.out + told.err and "oooo" not in told.out + told.err


@pytest.mark.parametrize("jobs", ["0", "5", "x", "-1"])
def test_wrong_usage_ends_with_2(jobs: str) -> None:
    with pytest.raises(SystemExit) as caught:
        main.main(["benchmark", "run", "--set", "s", "--output", "o", "--jobs", jobs])
    assert caught.value.code == 2


def test_exit_codes_of_the_benchmark_are_used_by_nothing_else() -> None:
    own = {code.name: code.value for code in BenchmarkExit}
    assert own == {
        "WRITTEN": 0, "NOT_READY": 3, "SCENARIO_REFUSED": 20, "RUNS_MISSING": 21,
        "HELD_OUT_REFUSED": 22, "OUTPUT_REFUSED": 23,
    }  # fmt: skip
    others = {code.value for code in main.Exit}
    assert int(main.Exit.NOT_READY) == int(BenchmarkExit.NOT_READY)
    assert not {code for code in own.values() if code >= 20} & others


def test_every_option_of_the_benchmark_that_names_a_path_is_known() -> None:
    """Those that write are attacked above, once for each action (AR-18)."""
    text = (ROOT / "apps/cli/src/driftwatch_cli/benchmark_command.py").read_text("utf-8")
    named = re.findall(r'(\w+)\.add_argument\(\s*"(--\w+)", type=Path', text)
    assert sorted(named) == [
        ("again", "--output"), ("again", "--result"), ("one", "--output"), ("one", "--set"),
    ]  # fmt: skip


def test_no_module_of_the_benchmark_imports_a_judge() -> None:
    code = (
        "import sys, driftwatch_benchmark.report, driftwatch_benchmark.ledger;"
        "print([m for m in sys.modules if 'judge' in m or 'heldout' in m])"
    )
    done = subprocess.run(  # noqa: S603 - this interpreter and a constant
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert done.stdout.strip() == "[]"
