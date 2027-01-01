"""``poe check-benchmark`` notices what was done to the held-out records (AR-15)."""

import json
import subprocess
from pathlib import Path

import check_benchmark
import pytest
from benchmark_support import made, quiet, result, run
from driftwatch_benchmark import ledger, records, report
from driftwatch_evaluations.files import read_text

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


def _forged(path: Path) -> None:
    """Another outcome with every hash made again: nothing in the file itself is wrong."""
    content, _ = records.read_result(path)
    first = content.runs[0]
    states = dict(first.series)
    name = next(iter(states))
    found = list(states[name].states)
    found[0] = "detected"
    states[name] = states[name].model_copy(update={"states": found})
    runs = [first.model_copy(update={"series": states}), *content.runs[1:]]
    whole = records.as_file(content.model_copy(update={"runs": runs}))
    path.write_text(report.json_text(whole), encoding="utf-8", newline="\n")
    assert records.read_result(path)[0] != content


def test_forged_result_with_new_hashes_is_found_by_its_history(repo: tuple[Path, Path]) -> None:
    """Audit finding B-4. Only the comparison with the Git history can see this."""
    _forged(repo[1] / "held-out-1" / "results.json")
    _commit(repo[0].parent)
    assert check_benchmark.state(*repo) == []
    told = "held-out-1/results.json: differs from a committed version"
    assert check_benchmark.mistakes(*repo) == [told]


@pytest.mark.parametrize("name", ["held-out-fixture-2", "held-out-live-1", "held-out-synthetic-1"])
def test_every_stored_held_out_result_is_compared_with_its_history(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The results of this repository: one that was forged would be named."""
    real, target = read_text, check_benchmark.EVIDENCE / name / "results.json"
    assert target.exists()
    monkeypatch.setattr(
        check_benchmark, "read_text", lambda path: real(path) + (" " if path == target else "")
    )
    found = check_benchmark.history(check_benchmark.FOLDER, check_benchmark.EVIDENCE)
    assert found == [f"{name}/results.json: differs from a committed version"]


def test_command_fails_for_a_forged_result(
    repo: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(check_benchmark, "FOLDER", repo[0])
    monkeypatch.setattr(check_benchmark, "EVIDENCE", repo[1])
    assert check_benchmark.main() == 0
    _forged(repo[1] / "held-out-1" / "results.json")
    _commit(repo[0].parent)
    assert check_benchmark.main() == 1
    assert "differs from a committed version" in capsys.readouterr().out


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
    workflow = (root / ".github/workflows/ci.yml").read_text("utf-8")
    assert "\n        run: uv run --locked poe check-benchmark\n" in workflow
    tasks = (root / "pyproject.toml").read_text("utf-8")
    assert '\ncheck-benchmark = "python scripts/check_benchmark.py"\n' in tasks
    assert '"check-benchmark"' in tasks.split("\ncheck = [", 1)[1].split("]", 1)[0]
