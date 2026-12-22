"""Shared test set-up. Helper modules are imported by name (pytest runs in importlib mode)."""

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
