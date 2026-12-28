"""The accept path against real Redis and PostgreSQL (ADR-0018 D3, D8, D9, D15, D17)."""

import json
from typing import Any

import pytest
from driftwatch_sdk import Client, DeliveryError, build_event
from stack import PROJECT_ID, Stack

pytestmark = pytest.mark.integration


def _event(**fields: Any) -> str:
    return build_event(project_id=PROJECT_ID, request_id="req-1", operation="chat.answer", **fields)


def test_redis_runs_with_the_planned_durability_settings(stack: Stack) -> None:
    # By name, not "*": Redis lists settings in a new order at each start, 40 of the 235 have an
    # empty value, and redis_cli() strips the output, so an empty last value was lost (CI run
    # 51798361442). "*" also returns the password.
    names = ("appendonly", "appendfsync", "maxmemory-policy", "maxmemory")
    config = stack.redis_cli("CONFIG", "GET", *names).splitlines()
    pairs = dict(zip(config[::2], config[1::2], strict=True))
    assert pairs["appendonly"] == "yes"
    assert pairs["appendfsync"] == "always"  # ADR-0018 addendum: the D9 measurement result.
    assert pairs["maxmemory-policy"] == "noeviction"
    assert pairs["maxmemory"] == str(768 * 1024 * 1024)


def test_the_migration_created_the_tables(stack: Stack) -> None:
    tables = stack.psql(
        "SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY 1"
    ).splitlines()
    assert tables == [
        "alembic_version",
        "evaluation_cases",
        "evaluation_datasets",
        "evaluation_results",
        "evaluation_runs",
        "model_versions",
        "projects",
        "prompt_versions",
        "registry_versions",
        "release_decisions",
        "release_runs",
        "request_observations",
    ]
    assert stack.psql("SELECT version_num FROM alembic_version") == "0007"


def test_an_accepted_event_is_in_the_stream_before_the_202(stack: Stack) -> None:
    before = int(stack.redis_cli("XLEN", "driftwatch:v1:events"))
    event = _event()
    with Client(stack.api, stack.token) as client:
        assert client.send(event).accepted == 1
    assert int(stack.redis_cli("XLEN", "driftwatch:v1:events")) == before + 1
    last = stack.redis_cli("XREVRANGE", "driftwatch:v1:events", "+", "-", "COUNT", "1")
    assert json.loads(event)["event_id"] in last


def test_a_wrong_token_is_refused(stack: Stack) -> None:
    with Client(stack.api, "w" * 43) as client, pytest.raises(DeliveryError) as raised:
        client.send(_event())
    assert (raised.value.code, raised.value.status) == ("unauthorized", 401)


def test_readiness_is_ready_with_both_stores_up(stack: Stack) -> None:
    stack.wait_for("/readyz", "ready")
    assert stack.get("/livez") == (200, {"state": "alive"})
