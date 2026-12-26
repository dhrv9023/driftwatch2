"""Keys, the stream entry codec and the table definitions (ADR-0018 D8, D15)."""

from datetime import UTC, datetime
from typing import Any

import pytest
from driftwatch_core.validation import load_event_schema
from driftwatch_ingest import store
from driftwatch_ingest.codec import Entry, MalformedEntry, QueuedEvent, decode, encode
from driftwatch_ingest.keys import GROUP, LOCAL_PROJECT, StreamKeys
from driftwatch_ingest.reconcile import Counts

SCHEMA = load_event_schema("1.0")


def test_every_key_comes_from_the_prefix() -> None:
    keys = StreamKeys.from_prefix("driftwatch:v1")
    assert (keys.events, keys.dead, keys.stats, keys.attempts) == (
        "driftwatch:v1:events",
        "driftwatch:v1:events:dead",
        "driftwatch:v1:stats",
        "driftwatch:v1:attempts",
    )
    assert keys.rate("demo", 7) == "driftwatch:v1:rate:demo:7"
    assert GROUP == "workers"


def test_the_local_project_cannot_be_a_real_project_id() -> None:
    import re

    assert not re.fullmatch(SCHEMA["$defs"]["identifier"]["pattern"], LOCAL_PROJECT)


def test_an_entry_round_trips() -> None:
    moment = datetime(2026, 12, 22, 10, 0, 0, 123456, tzinfo=UTC)
    fields = encode(QueuedEvent("abc", moment, '{"x":1}'))
    assert fields == {
        "v": "1",
        "event_id": "abc",
        "received_at": "2026-12-22T10:00:00.123456Z",
        "event": '{"x":1}',
    }
    assert decode("1-0", fields) == Entry("1-0", "abc", moment, '{"x":1}')


@pytest.mark.parametrize(
    "fields",
    [
        {"v": "2", "event_id": "a", "received_at": "2026-12-22T10:00:00Z", "event": "{}"},
        {"v": "1", "event_id": "a", "event": "{}"},
        {
            "v": "1",
            "event_id": "a",
            "received_at": "yesterday",
            "event": "{}",
        },
        {"v": "1", "event_id": "a", "received_at": "2026-12-22T10:00:00Z", "event": "{}", "x": ""},
    ],
)
def test_a_malformed_entry_is_refused_without_its_values(fields: dict[str, str]) -> None:
    with pytest.raises(MalformedEntry) as raised:
        decode("1-0", fields)
    assert "yesterday" not in str(raised.value)


@pytest.mark.parametrize(
    ("values", "field"),
    [
        (store.EVENT_TYPES, "event_type"),
        (store.STATUSES, "status"),
        (store.ENVIRONMENTS, "environment"),
    ],
)
def test_the_table_checks_allow_exactly_the_contract_values(
    values: tuple[str, ...], field: str
) -> None:
    assert list(values) == SCHEMA["properties"][field]["enum"]


def test_the_event_id_is_unique_in_the_table() -> None:
    names = {c.name for c in store.request_observations.constraints}
    assert "uq_request_observations_event_id" in names


def test_redis_clients_fail_fast_with_one_retry_and_no_backoff() -> None:
    """The library default of 10 retries made an accept wait ~20 s with Redis gone (scenario 05)."""
    from driftwatch_core.settings import Settings
    from driftwatch_ingest.connections import REDIS_RETRIES, make_async_redis, make_redis
    from pydantic import SecretStr
    from redis.backoff import NoBackoff

    settings = Settings(redis_password=SecretStr("not-a-real-secret"))
    for client in (make_redis(settings), make_async_redis(settings)):
        policy = client.get_retry()
        assert policy is not None
        assert policy.get_retries() == REDIS_RETRIES == 1
        assert isinstance(policy._backoff, NoBackoff)


def test_a_ci_annotation_escapes_a_node_id() -> None:
    """GitHub drops an ::error command whose title holds an unescaped '::' (CI run 51355196412)."""
    from ci_annotation import annotation

    line = annotation("tests/x.py::test_y[a,b]", "call: assert 1 == 2\nmore")
    # The leading newline: after pytest's progress dots GitHub ignored it (run 51779021479).
    assert line == "\n::error title=tests/x.py%3A%3Atest_y[a%2Cb]::call: assert 1 == 2%0Amore\n"
    assert line.count("::") == 2


# ----- reconciliation (ADR-0018 D16; ADR-0020 B9)


@pytest.mark.parametrize(
    ("changes", "balanced"),
    [
        ({}, True),
        ({"dead_letter_stream": 1}, False),  # An entry was removed by hand (audit F11).
        ({"dead_letter_stream": 3}, False),
        ({"in_stream": 3}, False),
        ({"rows": None}, True),
    ],
)
def test_balanced_counts_the_dead_letters_that_are_there(
    changes: dict[str, Any], balanced: bool
) -> None:
    counts: dict[str, Any] = {
        "accepted": 20,
        "in_stream": 4,
        "pending": 1,
        "persisted": 11,
        "duplicates_ignored": 3,
        "dead_lettered": 2,
        "dead_letter_stream": 2,
        "rows": 11,
    }
    found = Counts(**(counts | changes))
    assert found.balanced is balanced
    assert found.as_dict()["balanced"] is balanced
