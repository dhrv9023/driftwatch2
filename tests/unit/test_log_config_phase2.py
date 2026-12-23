"""The Phase 2 logging rows (ADR-0018 D19). Kill proofs: docs/evidence/phase-2/kill-proofs.md."""

import json
import logging
import secrets
import subprocess
import sys
import textwrap
import threading
from collections.abc import Iterator
from typing import Any

import pytest
import structlog
from driftwatch_core import log_config
from driftwatch_core.log_config import (
    DROPPED_KEYS,
    UNREADABLE_VALUES,
    configure_logging,
    install_exception_hooks,
)
from driftwatch_core.settings import Settings

type Capture = pytest.CaptureFixture[str]


@pytest.fixture(autouse=True)
def _restore() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    hooks = sys.excepthook, threading.excepthook
    yield
    root.handlers[:] = handlers
    root.setLevel(level)
    sys.excepthook, threading.excepthook = hooks
    structlog.reset_defaults()


def _canary() -> str:
    return "canary" + secrets.token_hex(12)


def _lines(capsys: Capture) -> list[dict[str, Any]]:
    captured = capsys.readouterr()
    assert captured.err == ""
    return [json.loads(line) for line in captured.out.splitlines()]


def test_at_most_64_top_level_keys(capsys: Capture) -> None:
    configure_logging(Settings())
    structlog.get_logger("t").info("many", **{f"k{n:03d}": n for n in range(100)})
    [record] = _lines(capsys)
    assert len(record) - 1 <= 64  # The note of how many were dropped is extra.
    assert record[DROPPED_KEYS] == 100 - (64 - 4)  # event, level, logger, timestamp are kept.
    assert record["event"] == "many"


def test_a_long_string_is_clipped_with_a_count(capsys: Capture) -> None:
    configure_logging(Settings())
    structlog.get_logger("t").info("long", detail="x" * 5000, nested={"inner": "y" * 3000})
    [record] = _lines(capsys)
    assert record["detail"] == "x" * 2048 + "...[+2952 chars]"
    assert record["nested"]["inner"] == "y" * 2048 + "...[+952 chars]"


def test_a_long_message_is_clipped(capsys: Capture) -> None:
    configure_logging(Settings())
    logging.getLogger("lib").warning("%s", "z" * 4096)
    [record] = _lines(capsys)
    assert record["event"].endswith("...[+2048 chars]")


class _Hostile:
    """An object whose own code fails while a logger reads it, with a canary in its repr."""

    def __init__(self, canary: str) -> None:
        self.canary = canary

    def __repr__(self) -> str:
        return self.canary

    def __iter__(self) -> Iterator[Any]:
        raise OSError(self.canary)  # Not one of the errors the walk expected before D19.


class _HostileList(list[Any]):
    def __init__(self, canary: str) -> None:
        super().__init__([1])
        self.canary = canary

    def __iter__(self) -> Iterator[Any]:
        raise RuntimeError(self.canary)

    def __repr__(self) -> str:
        return self.canary


def test_an_unreadable_object_is_named_by_type_and_counted(capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings())
    structlog.get_logger("t").info("odd", value=_HostileList(canary), other=_Hostile(canary))
    out = capsys.readouterr()
    assert canary not in out.out + out.err
    record = json.loads(out.out)
    assert record["value"] == "[unreadable: _HostileList]"
    assert record[UNREADABLE_VALUES] == 1
    assert record["other"] == "<_Hostile>"  # Not a container: its type, never its repr.


def test_uncaught_exception_messages_never_reach_stderr() -> None:
    """A child process raises with a canary in the message, in the main thread and in a thread."""
    canary = _canary()
    script = textwrap.dedent(
        f"""
        import threading
        from driftwatch_core.log_config import configure_logging, install_exception_hooks
        from driftwatch_core.settings import Settings
        configure_logging(Settings())
        install_exception_hooks()
        thread = threading.Thread(target=lambda: (_ for _ in ()).throw(ValueError({canary!r})))
        thread.start(); thread.join()
        raise KeyError({canary!r})
        """
    )
    result = subprocess.run(  # noqa: S603 - this interpreter, a fixed script
        [sys.executable, "-c", script], capture_output=True, text=True, timeout=60, check=False
    )
    assert result.returncode != 0
    assert canary not in result.stdout + result.stderr
    events = [json.loads(line)["event"] for line in result.stdout.splitlines()]
    assert events == ["uncaught_thread_exception", "uncaught_exception"]
    types = [json.loads(line)["exception"][0]["type"] for line in result.stdout.splitlines()]
    assert types == ["ValueError", "KeyError"]


def test_the_asyncio_handler_logs_type_not_message(capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings())
    log_config.asyncio_exception_handler(
        None,  # type: ignore[arg-type]
        {"message": canary, "exception": RuntimeError(canary)},
    )
    [record] = _lines(capsys)
    assert canary not in json.dumps(record)
    assert record["exception"][0]["type"] == "RuntimeError"


def test_hooks_are_installed() -> None:
    install_exception_hooks()
    assert sys.excepthook is not sys.__excepthook__
    assert threading.excepthook is not threading.__excepthook__
