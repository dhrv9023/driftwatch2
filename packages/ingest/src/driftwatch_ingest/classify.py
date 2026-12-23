"""The failure-classification table (ADR-0015, ADR-0018 D12).

Documented in docs/phase-2/failure-classification.md.

Every exception the worker sees while storing an event falls into one class. Only MESSAGE
failures spend the event's retry budget. An OUTAGE (the database or Redis cannot be reached) and
a CONFLICT (a deadlock or serialization failure) never do, so an outage cannot dead-letter a
healthy event.
"""

import enum
from typing import Final

import psycopg
import psycopg.errors
import redis.exceptions
import sqlalchemy.exc


class Kind(enum.Enum):
    OUTAGE = "outage"  # Wait for the store to come back; no attempt is spent.
    CONFLICT = "conflict"  # Retry soon; no attempt is spent.
    DUPLICATE = "duplicate"  # The event is already stored: success.
    CONSTRAINT = "constraint"  # Spends an attempt; then persistence_constraint_violation.
    OTHER = "other"  # Spends an attempt; then retries_exhausted.


# SQLSTATE classes and codes (PostgreSQL appendix A).
_OUTAGE_STATES: Final = frozenset({"57P01", "57P02", "57P03"})
_OUTAGE_CLASSES: Final = frozenset({"08"})
_CONFLICT_STATES: Final = frozenset({"40001", "40P01"})
_EVENT_ID_CONSTRAINT: Final = "uq_request_observations_event_id"


def classify(error: BaseException) -> Kind:
    if isinstance(error, sqlalchemy.exc.DBAPIError):
        if error.connection_invalidated:
            return Kind.OUTAGE
        return classify(error.orig) if error.orig is not None else Kind.OTHER
    if isinstance(error, sqlalchemy.exc.TimeoutError):  # The pool could not give a connection.
        return Kind.OUTAGE
    if isinstance(error, redis.exceptions.ConnectionError | redis.exceptions.TimeoutError):
        return Kind.OUTAGE
    if isinstance(error, psycopg.Error):
        return _classify_postgres(error)
    if isinstance(error, ConnectionError | TimeoutError):
        return Kind.OUTAGE
    return Kind.OTHER


def _classify_postgres(error: psycopg.Error) -> Kind:
    state = error.sqlstate or ""
    if state in _OUTAGE_STATES or state[:2] in _OUTAGE_CLASSES:
        return Kind.OUTAGE
    if state in _CONFLICT_STATES:
        return Kind.CONFLICT
    if isinstance(error, psycopg.errors.UniqueViolation):
        constraint = error.diag.constraint_name if error.diag else None
        return Kind.DUPLICATE if constraint == _EVENT_ID_CONSTRAINT else Kind.CONSTRAINT
    if isinstance(error, psycopg.IntegrityError | psycopg.DataError | psycopg.ProgrammingError):
        return Kind.CONSTRAINT
    # No SQLSTATE: the connection failed before the server answered (refused, reset, timeout).
    if isinstance(error, psycopg.OperationalError | psycopg.InterfaceError):
        return Kind.OUTAGE
    return Kind.OTHER
