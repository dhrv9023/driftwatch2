"""The query API against PostgreSQL (gates P4-7 and P4-9; ADR-0020 D10 to D19)."""

import hashlib
import json
import math
import random
import re
import secrets
import statistics
import threading
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import sqlalchemy.exc
from driftwatch_core.settings import Settings, load_settings
from driftwatch_ingest import queries
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.persist import store_event
from driftwatch_ingest.queries import Reader, make_query_engine
from proof import event
from sqlalchemy import Engine, text
from stack import PROJECT_ID, Stack

pytestmark = pytest.mark.integration

OTHER = "other-project"
OTHER_TOKEN = secrets.token_urlsafe(32)
T0 = datetime(2026, 3, 1, 10, tzinfo=UTC)


class Api:
    def __init__(self, stack: Stack, settings: Settings) -> None:
        self.stack = stack
        self.settings = settings
        self.engine: Engine = make_engine(settings)

    def get(self, path: str, *, token: str | None = None, **params: str) -> httpx.Response:
        headers = {"Authorization": f"Bearer {token or self.stack.token}"}
        return httpx.get(self.stack.api + path, params=params, headers=headers, timeout=20)

    def store(self, *events: dict[str, Any]) -> None:
        """Through the worker's own function, without the queue."""
        with self.engine.begin() as connection:
            for item in events:
                assert store_event(connection, json.dumps(item), datetime.now(UTC))


@pytest.fixture(scope="module")
def api() -> Iterator[Api]:
    stack = Stack(capture=(PROJECT_ID,), extra={"DW_QUERY_RATE_LIMIT_PER_SECOND": "1000"})
    hashes = {
        PROJECT_ID: hashlib.sha256(stack.token.encode()).hexdigest(),
        OTHER: hashlib.sha256(OTHER_TOKEN.encode()).hexdigest(),
    }
    stack.extra["DRIFTWATCH_PROJECT_TOKEN_HASHES"] = json.dumps(hashes)
    with stack, pytest.MonkeyPatch.context() as patch:
        for name, value in stack.settings_env().items():
            patch.setenv(name, value)
        served = Api(stack, load_settings(env_file=None))
        yield served
        served.engine.dispose()


def _made(at: datetime, **changes: Any) -> dict[str, Any]:
    made: dict[str, Any] = json.loads(event())
    made |= {"event_id": str(uuid.uuid4()), "occurred_at": _iso(at), "project_id": PROJECT_ID}
    for name in ("input_tokens", "output_tokens", "total_tokens", "duration_ms"):
        made.pop(name, None)
    return made | changes


def _iso(at: datetime) -> str:
    return at.isoformat().replace("+00:00", "Z")


def _window(start: datetime, end: datetime) -> dict[str, str]:
    return {"from": _iso(start), "to": _iso(end)}


def _disc(values: list[float], share: float) -> float:
    """The definition of a discrete percentile, written independently of PostgreSQL."""
    return sorted(values)[math.ceil(share * len(values)) - 1]


def test_the_figures_equal_an_independent_calculation(api: Api) -> None:
    dice = random.Random(4)  # noqa: S311 - test data
    hour = timedelta(hours=1)
    made = [
        _made(
            T0 + timedelta(seconds=dice.randrange(3600)),
            event_type="request",
            status=dice.choice(["success", "success", "error", "timeout", "cancelled"]),
            duration_ms=round(dice.uniform(1, 5000), 3),
            input_tokens=dice.randrange(1000),
            output_tokens=dice.randrange(1000),
        )
        for _ in range(400)
    ]
    for item in made:  # The contract asks for an error type when a status is an error.
        item.pop("error_type", None)
        if item["status"] in {"error", "timeout"}:
            item["error_type"] = "timeout" if item["status"] == "timeout" else "internal"
    edge = [_made(T0 - timedelta(microseconds=1)), _made(T0 + hour)]  # Just outside.
    foreign = [_made(T0, project_id=OTHER, duration_ms=10**6) for _ in range(5)]
    api.store(*made, *edge, *foreign)

    body = api.get("/v1/summary", **_window(T0, T0 + hour)).json()
    assert len(body["groups"]) == 1
    found = body["groups"][0]
    times = [item["duration_ms"] for item in made]
    assert found["events"] == 400
    assert found["statuses"]["error"] == sum(item["status"] == "error" for item in made)
    assert found["duration_ms"] == {
        "p50": _disc(times, 0.5),
        "p95": _disc(times, 0.95),
        "p99": _disc(times, 0.99),
        "max": max(times),
        "events_without_value": 0,
    }
    assert found["duration_ms"]["p50"] != statistics.mean(times)
    assert found["input_tokens"]["value"] == sum(item["input_tokens"] for item in made)

    points = api.get("/v1/timeseries", step="5m", **_window(T0, T0 + hour)).json()["points"]
    assert len(points) == 12
    for number, point in enumerate(points):
        start = T0 + number * timedelta(minutes=5)
        inside = [
            item
            for item in made
            if _iso(start) <= item["occurred_at"] < _iso(start + timedelta(minutes=5))
        ]
        assert point["start"] == _iso(start)
        assert point["events"] == len(inside)
        assert point["output_tokens"]["value"] == sum(item["output_tokens"] for item in inside)


def test_a_project_never_sees_another(api: Api) -> None:
    shared, foreign = f"r-{secrets.token_hex(6)}", f"r-{secrets.token_hex(6)}"
    at = T0 + timedelta(days=1)
    api.store(
        _made(at, request_id=shared, operation="mine"),
        _made(at, request_id=shared, operation="theirs", project_id=OTHER),
        _made(at, request_id=foreign, project_id=OTHER),
    )
    mine = api.get(f"/v1/requests/{shared}").json()
    theirs = api.get(f"/v1/requests/{shared}", token=OTHER_TOKEN).json()
    assert [item["operation"] for item in mine["events"]] == ["mine"]
    assert [item["operation"] for item in theirs["events"]] == ["theirs"]
    hidden = api.get(f"/v1/requests/{foreign}")
    absent = api.get(f"/v1/requests/r-{secrets.token_hex(6)}")
    assert (hidden.status_code, hidden.content) == (absent.status_code, absent.content)
    assert hidden.status_code == 404


def test_hostile_names_and_the_largest_numbers(api: Api) -> None:
    at = T0 + timedelta(days=2)
    name = "x'); DROP TABLE request_observations; --\u202e\u05d0"
    largest = 2**63 - 1
    usage = {"input_tokens": largest, "output_tokens": largest, "duration_ms": 1.7e308}
    model = {"event_type": "model_invocation", "provider_name": "ollama", "model_id": name}
    request = f"r-{secrets.token_hex(6)}"
    api.store(*(_made(at, request_id=request, **model, **usage) for _ in range(2)))
    group = api.get("/v1/summary", **_window(at, at + timedelta(hours=1))).json()["groups"][0]
    assert group["model"] == name
    assert group["input_tokens"]["value"] == 2 * largest
    assert group["total_tokens"] == {
        "value": 4 * largest,
        "state": "estimated",
        "known": 4 * largest,
        "events_without_value": 0,
    }
    assert group["local_compute_ms"] == 2 * int(1.7e308) or group["local_compute_ms"] > 10**308
    detail = api.get(f"/v1/requests/{request}")
    assert detail.status_code == 200
    assert detail.json()["usage"]["total_tokens"]["value"] == 4 * largest


def test_times_before_1970_fall_into_the_right_bucket(api: Api) -> None:
    at = datetime(1960, 5, 5, 5, 7, 30, tzinfo=UTC)
    api.store(_made(at, event_type="request"))
    window = _window(at - timedelta(minutes=10), at + timedelta(minutes=10))
    points = api.get("/v1/timeseries", step="5m", **window).json()["points"]
    assert [p["start"] for p in points if p["events"]] == ["1960-05-05T05:05:00Z"]


def test_an_empty_window_and_a_project_without_events(api: Api) -> None:
    window = _window(datetime(2001, 1, 1, tzinfo=UTC), datetime(2001, 1, 1, 1, tzinfo=UTC))
    body = api.get("/v1/summary", token=OTHER_TOKEN, **window).json()
    assert (body["groups"], body["truncated"], body["cost_by_event_type"]) == ([], False, {})
    points = api.get("/v1/timeseries", token=OTHER_TOKEN, **window).json()["points"]
    assert len(points) == 60 and not any(point["events"] for point in points)


@pytest.mark.parametrize(("count", "truncated"), [(99, False), (100, False), (101, True)])
def test_the_event_limit(api: Api, count: int, truncated: bool) -> None:
    request = f"r-{secrets.token_hex(6)}"
    start = T0 + timedelta(days=3)
    api.store(*(_made(start + timedelta(seconds=n), request_id=request) for n in range(count)))
    body = api.get(f"/v1/requests/{request}").json()
    assert (body["truncated"], len(body["events"])) == (truncated, min(count, 100))
    times = [item["occurred_at"] for item in body["events"]]
    assert times == sorted(times) and times[0] == _iso(start)


def test_content_beyond_one_mebibyte_is_omitted_and_other_states(api: Api) -> None:
    request = f"r-{secrets.token_hex(6)}"
    at = T0 + timedelta(days=4)
    big = {"input_text": "a b " * 60_000}
    api.store(
        *(_made(at + timedelta(seconds=n), request_id=request, content=big) for n in range(5)),
        _made(at + timedelta(seconds=9), request_id=request),
    )
    answer = api.get(f"/v1/requests/{request}")
    states = [item["content_state"] for item in answer.json()["events"]]
    assert states == ["available"] * 4 + ["omitted", "none"]
    assert len(answer.content) < 1_100_000
    # What retention cleared is gone, and the figures stay.
    with api.engine.begin() as connection:
        clear = "UPDATE request_observations SET content = NULL WHERE request_id = :request"
        connection.execute(text(clear), {"request": request})
    states = [e["content_state"] for e in api.get(f"/v1/requests/{request}").json()["events"]]
    assert states == ["none"] * 6


@pytest.mark.parametrize(("extra", "last"), [(-1, "available"), (0, "available"), (1, "omitted")])
def test_the_content_limit_is_exactly_one_mebibyte(api: Api, extra: int, last: str) -> None:
    request = f"r-{secrets.token_hex(6)}"
    empty = len('{"input_text": ""}[]')  # The two stored texts of a row, as PostgreSQL writes them.
    part = 1_048_576 // 5
    sizes = [part] * 4 + [1_048_576 - 4 * part + extra]
    api.store(
        *(
            _made(
                T0 + timedelta(days=5, seconds=number),
                request_id=request,
                content={"input_text": ("a b " * 60_000)[: size - empty]},
            )
            for number, size in enumerate(sizes)
        )
    )
    events = api.get(f"/v1/requests/{request}").json()["events"]
    assert [item["content_state"] for item in events] == ["available"] * 4 + [last]


MANY_ROWS = """
INSERT INTO projects (project_id) SELECT 'many-' || n FROM generate_series(0, 19) n;
INSERT INTO request_observations (event_id, project_id, event_type, occurred_at, received_at,
    request_id, environment, operation, status, duration_ms, input_tokens)
SELECT gen_random_uuid(), 'many-' || n % 20, 'request',
    TIMESTAMPTZ '2025-01-01 00:00:00+00' + n * interval '1 minute', now(), 'many-r-' || n / 60,
    'test', 'o', 'success', n % 977, n % 1000
FROM generate_series(0, 59999) n;
ANALYZE request_observations
"""


def test_the_queries_use_their_indexes(api: Api) -> None:
    """No new index is needed (PLAN 3.4): the plans of the real statements, on 60,000 rows."""
    api.stack.psql(MANY_ROWS)
    start = datetime(2025, 1, 20, tzinfo=UTC)
    window = {"project": "many-3", "start": start, "end": start + timedelta(hours=6)}
    plans = {}
    with api.engine.connect() as connection:
        for name, statement, values in (
            ("summary", queries._SUMMARY, window | {"limit": 101}),
            (
                "series",
                queries._SERIES,
                window | {"event_type": "request", "step": timedelta(minutes=5)},
            ),
            (
                "request",
                queries._REQUEST,
                {
                    "project": "many-3",
                    "request": "many-r-500",
                    "limit": 101,
                    "max_bytes": 1,
                    "may_show": True,
                },
            ),
        ):
            explain = text("EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF) " + statement.text)
            plans[name] = "\n".join(connection.scalars(explain, values))
    # Which of the two indexes on time is cheaper depends on the statistics; both are bounded.
    assert re.search(r"ix_request_observations_(project_)?time", plans["summary"]), plans["summary"]
    assert re.search(r"ix_request_observations_(project_)?time", plans["series"]), plans["series"]
    assert "ix_request_observations_request" in plans["request"]
    assert not any("Seq Scan on request_observations" in plan for plan in plans.values())


def test_query_connections_cannot_write(api: Api) -> None:
    engine = make_query_engine(api.settings)
    try:
        with (
            engine.connect() as connection,
            pytest.raises(sqlalchemy.exc.InternalError, match="read-only"),
        ):
            connection.execute(text("DELETE FROM request_observations"))
        assert Reader(engine).database_figures()[0] > 0
    finally:
        engine.dispose()


def _accepts_events(api: Api) -> bool:
    headers = {"Authorization": f"Bearer {api.stack.token}"}
    began = time.monotonic()
    answer = httpx.post(
        api.stack.api + "/v1/events", content=event().encode(), headers=headers, timeout=10
    )
    return answer.status_code == 202 and time.monotonic() - began < 2


def _failure(answer: httpx.Response) -> tuple[int, str, str | None]:
    return answer.status_code, answer.json().get("error", ""), answer.headers.get("retry-after")


PATHS = ("/v1/summary", "/v1/timeseries", "/v1/requests/any")


def test_a_locked_table_ends_in_a_time_out(api: Api) -> None:
    """The statement timeout ends the query; ingestion does not notice (S4, S5)."""
    with api.engine.connect() as connection, connection.begin():
        connection.execute(text("LOCK TABLE request_observations IN ACCESS EXCLUSIVE MODE"))
        found: list[httpx.Response] = []
        askers = [
            threading.Thread(target=lambda path=path: found.append(api.get(path))) for path in PATHS
        ]
        began = time.monotonic()
        for asker in askers:
            asker.start()
        time.sleep(0.5)
        assert _accepts_events(api)
        for asker in askers:
            asker.join()
        assert time.monotonic() - began < 6
    assert {_failure(answer) for answer in found} == {(503, "query_timeout", "1")}
    assert api.get("/v1/summary").status_code == 200


@pytest.mark.parametrize("fault", ["stop", "pause"])
def test_without_postgres_the_answer_is_503_and_never_empty(api: Api, fault: str) -> None:
    """P4-7. ``stop`` refuses connections; ``pause`` accepts them and never answers."""
    api.stack.compose(fault, "postgres")
    try:
        api.stack.wait_for("/readyz", "degraded")
        for path in PATHS:
            status, name, retry = _failure(api.get(path))
            assert (status, retry) == (503, "1"), path
            # Paused, four queries can hold every thread until the server answers again.
            assert name in {"database_unavailable", "query_busy"}, path
            if fault == "stop":
                assert name == "database_unavailable", path
        assert _accepts_events(api)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            shown = httpx.get(api.stack.api + "/metrics", timeout=5).text
            if "driftwatch_database_size_bytes NaN" in shown:
                break
            time.sleep(0.5)
        assert "driftwatch_database_size_bytes NaN" in shown
    finally:
        api.stack.compose("start" if fault == "stop" else "unpause", "postgres")
    api.stack.wait_for("/readyz", "ready")
    deadline = time.monotonic() + 15
    while api.get("/v1/summary").status_code != 200:  # Without a restart of the API.
        assert time.monotonic() < deadline
        time.sleep(0.5)
