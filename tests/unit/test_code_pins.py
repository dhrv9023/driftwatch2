"""The code of the benchmark is the one that the stored held-out results were made with (B-3)."""

import json
import shutil
import subprocess
from pathlib import Path

import check_code_pins as pins
import pytest

DETECTOR = "packages/detection/src/driftwatch_detection/detectors.py"
# One file of every part that decides what a run gives.
PARTS = (
    DETECTOR,
    "packages/detection/src/driftwatch_detection/configs/quality-1.json",
    "packages/ingest/src/driftwatch_ingest/detection_store.py",
    "apps/detector/src/driftwatch_detector/runner.py",
    "packages/benchmark/src/driftwatch_benchmark/live.py",
    "apps/cli/src/driftwatch_cli/benchmark_faults.py",
    "apps/cli/src/driftwatch_cli/benchmark_traffic.py",
    "scripts/benchmark_live.py",
    "benchmarks/scenarios/latency-increase-1.json",
)


def _git(root: Path, *arguments: str) -> str:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c",
                "commit.gpgsign=false", "-c", "core.autocrlf=false")  # fmt: skip
    done = subprocess.run(  # noqa: S603 - fixed program, arguments of this file
        ["git", *identity, *arguments],  # noqa: S607
        cwd=root, check=True, capture_output=True, text=True,
    )  # fmt: skip
    return done.stdout.strip()


def _commit(root: Path) -> str:
    _git(root, "add", "--all")
    _git(root, "commit", "--quiet", "--allow-empty", "--message", "x")
    return _git(root, "rev-parse", "HEAD")


def _pin(root: Path, number: int, reason: str = "first") -> Path:
    content = pins.made(root, _git(root, "rev-parse", "HEAD"), reason)
    path = root / "benchmarks" / f"code-pins-{number}.json"
    path.write_text(json.dumps(content), encoding="utf-8", newline="\n")
    return path


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("pins") / "repository"
    for name in pins.in_use(pins.ROOT):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        # As Git stores it: a checkout on Windows may have other line ends.
        (root / name).write_bytes((pins.ROOT / name).read_bytes().replace(b"\r\n", b"\n"))
    _git(root, "init", "--quiet")
    _commit(root)
    _pin(root, 1)
    _commit(root)
    return root


@pytest.fixture
def repo(template: Path, tmp_path: Path) -> Path:
    shutil.copytree(template, tmp_path / "repository")
    return tmp_path / "repository"


def test_the_code_is_the_one_of_the_held_out_live_run() -> None:
    assert pins.mistakes(pins.ROOT) == []
    first = json.loads(pins.lists(pins.ROOT)[0].read_text("utf-8"))
    header = json.loads((pins.ROOT / pins.RESULTS.format("held-out-live-1")).read_text("utf-8"))
    assert first["commit"].startswith(header["header"]["commit"])
    assert set(first["files"]) == set(pins.PINNED) and all(first["files"].values())
    assert first["results"]["held-out-live-1"]["other_files"] == []
    assert set(PARTS) <= set(pins.named(first))


def test_an_unchanged_copy_has_no_mistake(repo: Path) -> None:
    assert pins.mistakes(repo) == []


@pytest.mark.parametrize("committed", [False, True])
@pytest.mark.parametrize("path", PARTS)
def test_one_changed_character_is_found(repo: Path, path: str, committed: bool) -> None:
    (repo / path).write_bytes((repo / path).read_bytes() + b" ")
    if committed:
        _commit(repo)
    found = pins.mistakes(repo)
    assert len(found) == 1 and found[0].startswith(f"{path}: not the file that code-pins-1.json")


def test_a_new_and_a_removed_file_are_found(repo: Path) -> None:
    (repo / DETECTOR).with_name("extra.py").write_text("x = 1\n", encoding="utf-8")
    (repo / DETECTOR).unlink()
    found = pins.mistakes(repo)
    assert len(found) == 2 and any(DETECTOR in one for one in found)


def test_line_ends_are_no_change(repo: Path) -> None:
    content = (repo / DETECTOR).read_bytes().replace(b"\r\n", b"\n")
    (repo / DETECTOR).write_bytes(content.replace(b"\n", b"\r\n"))
    assert pins.mistakes(repo) == []


def test_a_wanted_change_needs_the_next_list_and_a_reason(repo: Path) -> None:
    (repo / DETECTOR).write_bytes((repo / DETECTOR).read_bytes() + b"# more\n")
    _commit(repo)
    _pin(repo, 2, reason=" ")
    _commit(repo)
    assert pins.mistakes(repo) == ["code-pins-2.json: no reason"]
    (repo / "benchmarks/code-pins-2.json").unlink()
    _git(repo, "reset", "--quiet", "--hard", "HEAD~1")
    _pin(repo, 2, reason="a repaired detector")
    _commit(repo)
    assert pins.mistakes(repo) == []


def test_a_list_that_is_edited_with_the_code_is_found(repo: Path) -> None:
    """The change that hides itself: the file and its hash together."""
    path = repo / DETECTOR
    old, listed = pins.blob(path), repo / "benchmarks/code-pins-1.json"
    path.write_bytes(path.read_bytes() + b"# more\n")
    listed.write_bytes(listed.read_bytes().replace(old.encode(), pins.blob(path).encode()))
    _commit(repo)
    found = pins.mistakes(repo)
    assert "code-pins-1.json: differs from a committed version" in found
    assert f"code-pins-1.json: {DETECTOR}: not the file of that commit" in found


def test_a_removed_list_is_found(repo: Path) -> None:
    (repo / "benchmarks/code-pins-1.json").unlink()
    _commit(repo)
    assert "benchmarks/code-pins-1.json: was committed and is missing" in pins.mistakes(repo)


def test_a_folder_without_history_is_a_mistake(tmp_path: Path) -> None:
    assert pins.mistakes(tmp_path)


def test_the_check_is_a_step_of_ci_and_of_the_local_check() -> None:
    workflow = (pins.ROOT / ".github/workflows/ci.yml").read_text("utf-8")
    assert "\n        run: uv run --locked poe check-code-pins\n" in workflow
    tasks = (pins.ROOT / "pyproject.toml").read_text("utf-8")
    assert '\ncheck-code-pins = "python scripts/check_code_pins.py"\n' in tasks
    assert '"check-code-pins"' in tasks.split("\ncheck = [", 1)[1].split("]", 1)[0]
