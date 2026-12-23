"""Shared test set-up. Helper modules are imported by name (pytest runs in importlib mode)."""

import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

HERE = Path(__file__).parent
for helpers in ("unit", "integration"):
    sys.path.insert(0, str(HERE / helpers))

from stack import Stack  # noqa: E402


@pytest.fixture(scope="session")
def stack() -> Iterator[Stack]:
    """One Compose stack for the whole integration session."""
    with Stack() as running:
        yield running


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    """On GitHub Actions, name each failed test in an annotation, which anyone can read.

    The job log itself needs admin rights to download. The annotation carries the test id and
    pytest's one-line reason, never captured output.
    """
    if os.environ.get("GITHUB_ACTIONS") != "true" or not report.failed:
        return
    crash = getattr(report.longrepr, "reprcrash", None)
    reason = str(getattr(crash, "message", "failed"))[:400]
    text = f"{report.when}: {reason}"
    escaped = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    stream = sys.__stdout__ or sys.stdout
    stream.write(f"::error title={report.nodeid}::{escaped}\n")


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Write the proof scenarios' records, when the run asked for them (``poe proof``)."""
    proof = sys.modules.get("proof")
    if proof is not None:
        proof.write_results()
