"""Shared test set-up. Helper modules are imported by name (pytest runs in importlib mode)."""

import os
import random
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import structlog

HERE = Path(__file__).parent
for helpers in (HERE / "unit", HERE / "integration", HERE.parent / "scripts"):
    sys.path.insert(0, str(helpers))

from ci_annotation import annotation  # noqa: E402
from driftwatch_core.settings import load_settings  # noqa: E402
from driftwatch_ingest.connections import make_owner_engine  # noqa: E402
from sqlalchemy import Engine  # noqa: E402
from stack import Stack, WorkerProcess  # noqa: E402


@pytest.fixture(scope="session")
def stack() -> Iterator[Stack]:
    """One Compose stack for the whole integration session."""
    with Stack() as running:
        yield running


@pytest.fixture
def owner(stack: Stack) -> Iterator[Engine]:
    """The role that owns the tables, for what only an operator could do. No service has it."""
    with pytest.MonkeyPatch.context() as patch:
        for name, value in stack.owner_env().items():
            patch.setenv(name, value)
        built = make_owner_engine(load_settings(env_file=None))
    yield built
    built.dispose()


@pytest.fixture
def empty_queue(stack: Stack) -> None:
    """Tests that count events start with an empty queue, whatever ran before them (P5-F11)."""
    if int(stack.redis_cli("XLEN", "driftwatch:v1:events")) == 0:
        return
    worker = WorkerProcess(
        stack, retry_backoff_base_ms="100", pending_idle_ms="1000", outage_probe_interval_ms="500"
    )
    try:
        for _ in range(240):
            if int(stack.redis_cli("XLEN", "driftwatch:v1:events")) == 0:
                return
            time.sleep(0.25)
        raise TimeoutError("the entries of an earlier test were not drained")
    finally:
        worker.kill()


@pytest.fixture(autouse=True)
def _logging_as_before() -> Iterator[None]:
    """A command that a test calls sets the logging of the whole process. Without this, a later
    test that reads log lines sees none, depending on the order of the files."""
    yield
    if structlog.is_configured():
        structlog.reset_defaults()


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """DW_TEST_SEED=<n> shuffles the files, and the tests within each file (PLAN of Phase 4,
    section 8). Files stay together, because a file's stack is started once for all its tests."""
    seed = os.environ.get("DW_TEST_SEED")
    if not seed:
        return
    order = random.Random(int(seed))  # noqa: S311 - an order of tests, not a secret
    files: dict[Path, list[pytest.Item]] = {}
    for item in items:
        files.setdefault(item.path, []).append(item)
    groups = list(files.values())
    order.shuffle(groups)
    for group in groups:
        order.shuffle(group)
    items[:] = [item for group in groups for item in group]


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    """On GitHub Actions, name each failed test in an annotation, which anyone can read.

    The job log itself needs admin rights to download. The annotation carries the test id and
    pytest's one-line reason, never captured output.
    """
    if os.environ.get("GITHUB_ACTIONS") != "true" or not report.failed:
        return
    crash = getattr(report.longrepr, "reprcrash", None)
    reason = str(getattr(crash, "message", "failed"))[:400]
    stream = sys.__stdout__ or sys.stdout
    stream.write(annotation(report.nodeid, f"{report.when}: {reason}"))
    stream.flush()


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Write the proof scenarios' records, when the run asked for them (``poe proof``)."""
    proof = sys.modules.get("proof")
    if proof is not None:
        proof.write_results()
