"""The errors of the release gate with the real classes of the libraries (AR-2, AR-7)."""

import errno
import socket
from collections.abc import Iterator
from pathlib import Path

import pytest
import sqlalchemy.exc
from driftwatch_cli import main, release
from driftwatch_core.settings import load_settings
from driftwatch_evaluations.files import Refused
from driftwatch_ingest import registry
from driftwatch_ingest.evaluations import WriteFailed
from driftwatch_providers import make_provider
from sqlalchemy import Engine, create_engine, text
from test_release_check import BOTH, DATASET, World, _registered, policy_file, world

__all__ = ["policy_file", "world"]  # Fixtures.

VALUE = "value-of-a-row-1729"


def _all(kind: type[BaseException]) -> Iterator[type[BaseException]]:
    yield kind
    for one in kind.__subclasses__():
        yield from _all(one)


def _made(kind: type[BaseException]) -> BaseException:
    """An instance without the constructor: each class wants other arguments."""
    made = kind.__new__(kind)
    made.args = (VALUE,)
    return made


@pytest.fixture
def engine() -> Iterator[Engine]:
    made = create_engine("sqlite://")
    yield made
    made.dispose()


ERRORS = sorted(set(_all(sqlalchemy.exc.SQLAlchemyError)), key=lambda kind: kind.__name__)


@pytest.mark.parametrize("kind", ERRORS, ids=lambda kind: kind.__name__)
def test_every_error_of_the_database_becomes_its_name(
    engine: Engine, kind: type[BaseException]
) -> None:
    with (
        pytest.raises(WriteFailed) as caught,
        registry.transaction(engine),
    ):
        raise _made(kind)
    assert str(caught.value) == kind.__name__
    assert VALUE not in repr(caught.value)


def test_the_classes_that_a_driver_raises_are_among_them() -> None:
    names = {kind.__name__ for kind in ERRORS}
    assert {"OperationalError", "IntegrityError", "DataError", "ProgrammingError"} <= names
    assert {"InterfaceError", "TimeoutError", "DBAPIError", "PendingRollbackError"} <= names


def test_a_real_error_of_a_driver_is_reached(engine: Engine) -> None:
    with (
        pytest.raises(WriteFailed, match=r"^OperationalError$"),
        registry.transaction(engine) as connection,
    ):
        connection.execute(text("SELECT no_such_column FROM no_such_table"))


def test_what_is_no_error_of_the_database_is_not_hidden(engine: Engine) -> None:
    with (
        pytest.raises(ZeroDivisionError),
        registry.transaction(engine),
    ):
        raise ZeroDivisionError


@pytest.fixture
def closed_port() -> Iterator[int]:
    """A port that is taken and does not listen, so that nobody else can answer on it."""
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        yield int(taken.getsockname()[1])


def test_a_database_that_is_not_there(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    policy_file: Path,
    capsys: pytest.CaptureFixture[str],
    closed_port: int,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DRIFTWATCH_MODEL_PROVIDER", "stub")
    monkeypatch.setenv("DRIFTWATCH_DATABASE_PASSWORD", VALUE)
    monkeypatch.setenv("DRIFTWATCH_DATABASE_PORT", str(closed_port))
    given = ["--dataset", DATASET, "--policy", str(policy_file)]
    assert main.main(["release", "check", *given, *BOTH]) == main.Exit.NOT_READY
    said = capsys.readouterr()
    assert "not ready: PostgreSQL (OperationalError)" in said.err
    assert VALUE not in said.err + said.out
    assert not Path("release-check").exists()


def test_a_runtime_that_is_not_there(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    policy_file: Path,
    capsys: pytest.CaptureFixture[str],
    closed_port: int,
) -> None:
    _registered(world, "baseline", "reworded")
    monkeypatch.setenv("DRIFTWATCH_MODEL_PROVIDER", "ollama")
    monkeypatch.setenv("DRIFTWATCH_OLLAMA_URL", f"http://127.0.0.1:{closed_port}")
    monkeypatch.setattr(release, "make_provider", make_provider)
    given = ["--dataset", DATASET, "--policy", str(policy_file)]
    assert main.main(["release", "check", *given, *BOTH]) == main.Exit.NOT_READY
    assert "not ready: unavailable" in capsys.readouterr().err
    assert not Path("release-check").exists()
    assert world.decisions.kept == []


@pytest.mark.parametrize("name", ["saved-run.json", "decision.json", "decision.md"])
def test_an_output_that_cannot_be_written(
    world: World, policy_file: Path, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    """A folder in the place of the file: the operating system refuses, not our guard alone."""
    Path("out", name).mkdir(parents=True)
    given = ["--dataset", DATASET, "--policy", str(policy_file), "--output", "out"]
    assert main.main(["release", "check", *given, *BOTH]) == main.Exit.REFUSED
    assert "refused: --output" in capsys.readouterr().err


@pytest.mark.parametrize("kind", [PermissionError, FileNotFoundError, NotADirectoryError, OSError])
def test_an_error_while_writing_shows_its_name_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, kind: type[OSError]
) -> None:
    def refuse(path: Path, content: str) -> None:
        raise kind(errno.ENOSPC, VALUE, str(path))

    monkeypatch.setattr(release, "write_text", refuse)
    with pytest.raises(Refused) as caught:
        release._write(tmp_path / "decision.json", "{}")
    assert str(caught.value) == f"--output: cannot be written ({kind.__name__})"


def test_the_settings_of_these_tests_are_the_defaults() -> None:
    assert load_settings(env_file=None).database_host == "127.0.0.1"
