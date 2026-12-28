"""Where a command may write (audit mutant M31; P5-F6, P6-D24).

Every option of a command that names a file or folder is in OPTIONS. Those that write go through
the same guard, and each of them meets the same list of bad places.
"""

import ast
import os
import re
import sys
from collections.abc import Callable
from pathlib import Path

import check_registry
import measure_fsync
import pytest
from driftwatch_cli import main
from driftwatch_evaluations.files import Refused
from test_release_check import BOTH, DATASET, World, _check, _registered, policy_file, world

__all__ = ["policy_file", "world"]

ROOT = Path(__file__).parents[2]
# Program, option: whether it writes there.
OPTIONS = {
    ("driftwatch", "--dataset"): False,
    ("driftwatch", "--output"): True,  # Of "eval run" and of "release check".
    ("driftwatch", "--saved-run"): False,
    ("driftwatch", "--policy"): False,
    ("build_dataset", "--labels"): False,
    ("check_registry", "--write"): True,
    ("check_registry", "--expect"): False,
    ("labelling_kit", "--labels"): False,
    ("register_release", "--prompt"): False,
    ("measure_fsync", "argument 1"): True,
}


def test_the_table_has_every_option_that_names_a_path() -> None:
    found = {("measure_fsync", "argument 1")}  # It has no parser.
    files = {"driftwatch": ROOT / "apps/cli/src/driftwatch_cli/main.py"}
    files |= {path.stem: path for path in (ROOT / "scripts").glob("*.py")}
    for program, path in files.items():
        text = path.read_text(encoding="utf-8")
        if program != "measure_fsync":
            assert not re.search(r"Path\(sys\.argv", text), program
        for node in ast.walk(ast.parse(text)):
            if not isinstance(node, ast.Call) or getattr(node.func, "attr", "") != "add_argument":
                continue
            kinds = [k.value for k in node.keywords if k.arg == "type"]
            if any(isinstance(kind, ast.Name) and kind.id == "Path" for kind in kinds):
                assert isinstance(node.args[0], ast.Constant)
                found.add((program, str(node.args[0].value)))
    assert found == set(OPTIONS)


Writer = Callable[[Path], bool]  # Whether the place was refused.


@pytest.fixture(params=["eval run", "release check", "saved run", "check-registry", "fsync"])
def write(request: pytest.FixtureRequest, world: World, policy_file: Path) -> Writer:
    """Each command with its output at a given place."""
    kind = request.param
    if kind in ("release check", "saved run"):
        _registered(world, "baseline", "reworded")
    if kind == "saved run":
        assert _check(policy_file, *BOTH, "--output", "first") == 0

    def go(path: Path) -> bool:
        if kind == "eval run":
            given = ["eval", "run", "--dataset", DATASET, "--output", str(path)]
            return main.main(given) == main.Exit.REFUSED
        if kind == "check-registry":
            return check_registry.main(["--write", str(path)]) == 2
        if kind == "fsync":
            try:
                measure_fsync.main(path)
            except Refused:
                return True
            return False
        # A folder: the attack is on the file inside it.
        more = BOTH if kind == "release check" else ("--saved-run", "first/saved-run.json")
        return _check(policy_file, *more, "--output", str(path.parent)) == main.Exit.REFUSED

    return go


@pytest.fixture
def places(tmp_path: Path) -> dict[str, Path]:
    """Folders like those of the repository. The file name is one that every command would use."""
    name = "decision.json"
    for folder in ("data/labels", "evidence/run", "other", "link-to"):
        Path(folder).mkdir(parents=True)
    Path("data/dataset.json").write_text("{}", encoding="utf-8")
    Path("evidence/MANIFEST.md").write_text("x", encoding="utf-8")
    Path("evidence/run", name).write_text('{"format": "driftwatch-decision/2"}', encoding="utf-8")
    Path("other", name).write_text("somebody's notes", encoding="utf-8")
    Path("ledger").mkdir()
    Path("ledger", name).write_text('{"split": "held_out"}\n{"split": "x"}\n', encoding="utf-8")
    found = {
        "inside a dataset": Path("data", name),
        "deeper in a dataset": Path("data/labels", name),
        "a file of the evidence": Path("evidence/run", name),
        "a file of somebody else": Path("other", name),
        "a ledger": Path("ledger", name),
        "the long way round": Path("other/../data", name),
        "an absolute path": (tmp_path / "data").resolve() / name,
    }
    if sys.platform == "win32":
        found["a Windows path"] = Path(".\\other\\..\\data\\" + name)
    try:
        Path("link").symlink_to(Path("data").resolve(), target_is_directory=True)
        found["through a link"] = Path("link", name)
    except OSError:  # Windows without the right to make links.
        assert sys.platform == "win32"
    return found


def test_no_command_writes_to_a_bad_place(write: Writer, places: dict[str, Path]) -> None:
    for name, path in places.items():
        before = path.read_bytes() if path.exists() else None
        assert write(path), name
        assert (path.read_bytes() if path.exists() else None) == before, name
    assert not list(Path("data").glob("*.part"))


def test_a_folder_that_cannot_be_written_is_refused(world: World, policy_file: Path) -> None:
    """Read-only for this user, and a file in the place of a folder."""
    _registered(world, "baseline", "reworded")
    Path("file").write_text("x", encoding="utf-8")
    assert _check(policy_file, *BOTH, "--output", "file/inside") == main.Exit.REFUSED
    if sys.platform != "win32" and os.geteuid() != 0:
        Path("closed").mkdir(mode=0o500)
        assert _check(policy_file, *BOTH, "--output", "closed") == main.Exit.REFUSED
        assert list(Path("closed").iterdir()) == []


def test_a_missing_folder_is_made(world: World, policy_file: Path) -> None:
    _registered(world, "baseline", "reworded")
    assert _check(policy_file, *BOTH, "--output", "new/one") == main.Exit.GOOD
    assert Path("new/one/decision.json").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="a backslash divides a path on Windows")
def test_a_windows_path_is_a_plain_name_elsewhere(world: World, policy_file: Path) -> None:
    _registered(world, "baseline", "reworded")
    assert _check(policy_file, *BOTH, "--output", "..\\..\\data") == main.Exit.GOOD
    assert Path("..\\..\\data").is_dir()  # One folder here, not two levels up.
