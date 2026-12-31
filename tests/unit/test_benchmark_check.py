"""``poe check-benchmark`` notices what was done to the held-out records (AR-15)."""

import json
import subprocess
from pathlib import Path

import check_benchmark
import pytest
from benchmark_support import made, quiet, result, run
from driftwatch_benchmark import ledger, records, report

VALUE = quiet()


def _git(folder: Path, *arguments: str) -> None:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c",
                "commit.gpgsign=false", "-c", "core.autocrlf=false"]  # fmt: skip
    subprocess.run(  # noqa: S603 - fixed program, arguments of this file
        ["git", *identity, *arguments],  # noqa: S607
        cwd=folder, check=True, capture_output=True,
    )  # fmt: skip


def _commit(root: Path) -> None:
    _git(root, "add", "-A")
    _git(root, "commit", "-m", "x")


def _use(folder: Path, run_id: str, reason: str | None = None) -> None:
    chosen = [made(VALUE)]
    now = ledger.freeze_content("a", "b", {}, "c", chosen)
    ledger.begin(folder, run_id, "synthetic", now, chosen, reason)


def _store(evidence: Path, name: str, run_id: str) -> Path:
    held = [run(VALUE, states="oooooo", split="held_out", repeat=n) for n in (1, 2)]
    made_ = result([VALUE], held)
    header = made_.header.model_copy(update={"run_id": run_id, "freeze_sha256": "0" * 64})
    path = evidence / name / "results.json"
    path.parent.mkdir(parents=True)
    whole = made_.model_copy(update={"header": header})
    path.write_text(report.json_text(records.as_file(whole)), encoding="utf-8", newline="\n")
    return path


RUN = "bench-00000000000a"


@pytest.fixture
def repo(tmp_path: Path) -> tuple[Path, Path]:
    folder, evidence = tmp_path / "benchmarks", tmp_path / "evidence"
    folder.mkdir()
    evidence.mkdir()
    _git(tmp_path, "init", "-q")
    freeze = ledger.freeze_content("a", "b", {}, "c", [made(VALUE)])
    (folder / ledger.FREEZE).write_text(json.dumps(freeze), encoding="utf-8")
    _commit(tmp_path)
    _use(folder, RUN)
    _store(evidence, "held-out-1", RUN)
    _commit(tmp_path)
    return folder, evidence


def test_intact_records_have_no_mistake(repo: tuple[Path, Path]) -> None:
    assert check_benchmark.mistakes(*repo) == []


@pytest.mark.parametrize("committed", [False, True])
def test_deleted_ledger_is_found(repo: tuple[Path, Path], committed: bool) -> None:
    (repo[0] / ledger.LEDGER).unlink()
    if committed:
        _commit(repo[0].parent)
    assert any("missing" in one for one in check_benchmark.mistakes(*repo))


@pytest.mark.parametrize("committed", [False, True])
def test_changed_ledger_line_is_found(repo: tuple[Path, Path], committed: bool) -> None:
    path = repo[0] / ledger.LEDGER
    path.write_bytes(path.read_bytes().replace(b'"reason":null', b'"reason":"x"'))
    if committed:
        _commit(repo[0].parent)
    assert any("changed or missing" in one for one in check_benchmark.mistakes(*repo))


def test_untracked_ledger_in_place_of_the_committed_one_is_found(repo: tuple[Path, Path]) -> None:
    path = repo[0] / ledger.LEDGER
    _git(repo[0], "rm", "--cached", "-q", ledger.LEDGER)
    path.write_text("", encoding="utf-8")
    found = check_benchmark.mistakes(*repo)
    assert any("not committed" in one for one in found)
    assert any("changed or missing" in one for one in found)


@pytest.mark.parametrize("change", ["edit", "delete", "swap"])
def test_changed_held_out_result_is_found(repo: tuple[Path, Path], change: str) -> None:
    path = repo[1] / "held-out-1" / "results.json"
    if change == "edit":
        path.write_text(path.read_text("utf-8").replace('"ok"', '"detected"', 1), encoding="utf-8")
    else:
        path.unlink()
    if change == "swap":  # Another valid result under the same name.
        path.parent.rmdir()
        _store(repo[1], "held-out-1", "bench-00000000000b")
    _commit(repo[0].parent)
    assert check_benchmark.mistakes(*repo)


def test_second_run_needs_a_reason_in_the_ledger(repo: tuple[Path, Path]) -> None:
    second = "bench-00000000000b"
    _use(repo[0], second, reason="the first one was invalid")
    _store(repo[1], "held-out-2", second)
    _commit(repo[0].parent)
    assert check_benchmark.mistakes(*repo) == []
    line = json.loads((repo[0] / ledger.LEDGER).read_text("utf-8").splitlines()[0])
    third = "bench-00000000000c"
    with (repo[0] / ledger.LEDGER).open("a", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(line | {"run_id": third}) + "\n")  # Written past the guard.
    _store(repo[1], "held-out-3", third)
    _commit(repo[0].parent)
    assert any("without a reason" in one for one in check_benchmark.mistakes(*repo))


def test_result_without_a_ledger_line_is_found(repo: tuple[Path, Path]) -> None:
    _store(repo[1], "held-out-2", "bench-00000000000b")
    _commit(repo[0].parent)
    assert any("not in the ledger" in one for one in check_benchmark.mistakes(*repo))


def test_run_without_a_result_needs_an_explanation(repo: tuple[Path, Path]) -> None:
    lost = "bench-00000000000b"
    _use(repo[0], lost, reason="again")
    _commit(repo[0].parent)
    assert any("no result" in one for one in check_benchmark.mistakes(*repo))
    note = repo[0] / check_benchmark.UNFINISHED
    note.write_text(json.dumps({lost: "the process was killed"}), encoding="utf-8")
    _commit(repo[0].parent)
    assert check_benchmark.mistakes(*repo) == []


def test_freeze_that_was_never_committed_is_found(repo: tuple[Path, Path]) -> None:
    chosen = [made(VALUE)]
    now = ledger.freeze_content("other", "b", {}, "c", chosen)
    (repo[0] / ledger.FREEZE).write_text(json.dumps(now), encoding="utf-8")
    ledger.begin(repo[0], "bench-00000000000b", "synthetic", now, chosen, "again")
    assert any("never committed" in one for one in check_benchmark.mistakes(*repo))


def test_shallow_or_missing_history_is_a_mistake(tmp_path: Path) -> None:
    folder = tmp_path / "plain"
    folder.mkdir()
    assert check_benchmark.mistakes(folder, tmp_path / "evidence")


def test_records_of_the_repository_are_checked_in_ci() -> None:
    root = Path(__file__).resolve().parents[2]
    assert "poe check-benchmark" in (root / ".github/workflows/ci.yml").read_text("utf-8")
    assert '"check-benchmark"' in (root / "pyproject.toml").read_text("utf-8")
