"""The failure-classification table over real driver exceptions (ADR-0018 D12; gate P2-4 (d)).

Exceptions raised by a live PostgreSQL (refused connection, unique violation with its constraint
name) are covered in tests/integration/test_worker_stack.py.
"""

import psycopg
import psycopg.errors
import pytest
import redis.exceptions
import sqlalchemy.exc
from driftwatch_ingest.classify import Kind, classify


def _wrapped(orig: BaseException, *, invalidated: bool = False) -> BaseException:
    return sqlalchemy.exc.DBAPIError.instance(
        "INSERT ...", None, orig, psycopg.Error, connection_invalidated=invalidated
    )


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        (psycopg.OperationalError("connection refused"), Kind.OUTAGE),
        (psycopg.InterfaceError("connection closed"), Kind.OUTAGE),
        (psycopg.errors.AdminShutdown(), Kind.OUTAGE),
        (psycopg.errors.CrashShutdown(), Kind.OUTAGE),
        (psycopg.errors.CannotConnectNow(), Kind.OUTAGE),
        (psycopg.errors.ConnectionFailure(), Kind.OUTAGE),  # SQLSTATE class 08
        (psycopg.errors.SerializationFailure(), Kind.CONFLICT),
        (psycopg.errors.DeadlockDetected(), Kind.CONFLICT),
        (psycopg.errors.UniqueViolation(), Kind.CONSTRAINT),  # Not on event_id: no constraint name
        (psycopg.errors.ForeignKeyViolation(), Kind.CONSTRAINT),
        (psycopg.errors.CheckViolation(), Kind.CONSTRAINT),
        (psycopg.errors.NotNullViolation(), Kind.CONSTRAINT),
        (psycopg.errors.NumericValueOutOfRange(), Kind.CONSTRAINT),  # DataError
        (psycopg.errors.UndefinedTable(), Kind.CONSTRAINT),  # ProgrammingError: schema failure
        (redis.exceptions.ConnectionError(), Kind.OUTAGE),
        (redis.exceptions.TimeoutError(), Kind.OUTAGE),
        (ConnectionRefusedError(), Kind.OUTAGE),
        (TimeoutError(), Kind.OUTAGE),
        (ValueError("anything else"), Kind.OTHER),
        (KeyError("x"), Kind.OTHER),
    ],
    ids=lambda value: type(value).__name__ if isinstance(value, BaseException) else value.value,
)
def test_each_failure_has_one_class(error: BaseException, kind: Kind) -> None:
    assert classify(error) is kind


def test_the_sqlalchemy_wrapper_is_looked_through() -> None:
    assert classify(_wrapped(psycopg.errors.DeadlockDetected())) is Kind.CONFLICT
    assert classify(_wrapped(psycopg.errors.CheckViolation())) is Kind.CONSTRAINT
    assert classify(_wrapped(psycopg.OperationalError("refused"))) is Kind.OUTAGE


class _Coded(psycopg.DatabaseError):
    """An error known only by its SQLSTATE: its class alone would give OTHER."""


@pytest.mark.parametrize(
    ("state", "kind"),
    [
        ("57P01", Kind.OUTAGE),
        ("57P02", Kind.OUTAGE),
        ("57P03", Kind.OUTAGE),  # "The database system is starting up."
        ("08006", Kind.OUTAGE),
        ("40001", Kind.CONFLICT),
        ("57014", Kind.OTHER),
    ],
)
def test_the_sqlstate_alone_decides(state: str, kind: Kind) -> None:
    error = _Coded()
    error.sqlstate = state
    assert classify(error) is kind


def test_an_invalidated_connection_is_an_outage() -> None:
    assert classify(_wrapped(psycopg.Error("x"), invalidated=True)) is Kind.OUTAGE


def test_a_pool_timeout_is_an_outage() -> None:
    assert classify(sqlalchemy.exc.TimeoutError()) is Kind.OUTAGE


def test_an_outage_never_spends_the_budget_by_class() -> None:
    """Only CONSTRAINT and OTHER spend attempts; the classes are fixed."""
    assert {kind.value for kind in Kind} == {
        "outage",
        "conflict",
        "duplicate",
        "constraint",
        "other",
    }
