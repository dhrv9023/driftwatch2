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
from driftwatch_api.query import _MARGIN_S
from driftwatch_core.settings import Settings, load_settings
from driftwatch_ingest import queries
from driftwatch_ingest.connections import make_engine, make_owner_engine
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
        self.owner: Engine = make_owner_engine(settings)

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
        for name, value in stack.owner_env().items():
            patch.setenv(name, value)
        served = Api(stack, load_settings(env_file=None))
        yield served
        served.engine.dispose()
        served.owner.dispose()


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


def _call(at: datetime, duration: float | None, **changes: Any) -> dict[str, Any]:
    made = _made(
        at,
        event_type="model_invocation",
        provider_name="ollama",
        model_id="m",
        input_tokens=3,
        output_tokens=4,
        **changes,
    )
    return made if duration is None else made | {"duration_ms": duration}


def _total(values: list[float | None]) -> int | None:
    """The documented rule, written again: a sum is known only if every event has the number."""
    known = [value for value in values if value is not None]
    return round(sum(known)) if known and len(known) == len(values) else None


@pytest.mark.parametrize(
    ("day", "durations"),
    [
        (20, []),
        (21, [12.5]),
        (22, [None]),
        (23, [10.0] * 20 + [20.0]),
        (24, [float(n) for n in range(1, 41)]),
        (25, [float(n) for n in range(1, 41)] + [None]),
        (26, [None] * 5),
        (27, [100.0, None]),
    ],
    ids=["empty", "single", "single missing", "ties", "all", "one of many", "none", "half"],
)
def test_a_missing_duration_makes_the_local_time_unknown(
    api: Api, day: int, durations: list[float | None]
) -> None:
    """D25: in the summary and in the detail, null and never a part shown as the whole."""
    at, request = T0 + timedelta(days=day), f"r-{secrets.token_hex(6)}"
    made = [
        _call(at + timedelta(seconds=n), value, request_id=request)
        for n, value in enumerate(durations)
    ]
    api.store(*made)
    groups = api.get("/v1/summary", **_window(at, at + timedelta(hours=1))).json()["groups"]
    detail = api.get(f"/v1/requests/{request}")
    if not durations:
        assert (groups, detail.status_code) == ([], 404)
        return
    known = [value for value in durations if value is not None]
    (group,) = groups
    assert group["events"] == len(durations)
    assert group["local_compute_ms"] == _total(durations)
    assert group["duration_ms"] == {
        "p50": _disc(known, 0.5) if known else None,
        "p95": _disc(known, 0.95) if known else None,
        "p99": _disc(known, 0.99) if known else None,
        "max": max(known, default=None),
        "events_without_value": len(durations) - len(known),
    }
    assert group["input_tokens"]["value"] == 3 * len(durations)
    body = detail.json()
    assert body["local_compute_ms"] == _total(durations)
    assert [item["duration_ms"] for item in body["events"]] == durations
    assert '"local_compute_ms":null' in detail.text or None not in durations


def test_122_events_of_one_request_have_no_partial_totals(api: Api) -> None:
    """The case of the closing audit (F2): 120 calls of 10 ms, and a request event at each end."""
    at, request = T0 + timedelta(days=30), f"r-{secrets.token_hex(6)}"
    ends = [
        _made(at + timedelta(seconds=n), request_id=request, event_type="request", duration_ms=5)
        for n in (0, 200)
    ]
    calls = [_call(at + timedelta(seconds=n), 10, request_id=request) for n in range(1, 121)]
    api.store(*ends, *calls)
    body = api.get(f"/v1/requests/{request}").json()
    assert (body["truncated"], len(body["events"])) == (True, 100)
    assert (body["local_compute_ms"], body["duration_ms"]) == (None, None)
    assert body["cost"]["amount"] is None
    assert [part["value"] for part in body["usage"].values()] == [None] * 3
    # The summary reads every event, so its sum is complete.
    groups = api.get("/v1/summary", **_window(at, at + timedelta(hours=1))).json()["groups"]
    times = {group["event_type"]: group["local_compute_ms"] for group in groups}
    assert times == {"model_invocation": 1200, "request": None}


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


def _running_queries(api: Api) -> int:
    """Statements of the query API that PostgreSQL works on now. The worker writes, so a statement
    that reads the table is not the worker's. PostgreSQL shows only the first 1,024 characters,
    which do not reach the table name of the long statements."""
    statement = """
        SELECT count(*) FROM pg_stat_activity
        WHERE datname = current_database() AND pid <> pg_backend_pid() AND state = 'active'
            AND query ~ '^\\s*(SELECT|WITH)'
            AND (query LIKE '%request_observations%' OR query LIKE '%percentile_disc%')
    """
    with api.engine.connect() as connection:
        return int(connection.scalar(text(statement)) or 0)


def _wait_for_queries(api: Api, expected: int, seconds: float) -> int:
    deadline = time.monotonic() + seconds
    while (found := _running_queries(api)) != expected and time.monotonic() < deadline:
        time.sleep(0.05)
    return found


def test_a_locked_table_ends_in_a_time_out(api: Api) -> None:
    """The statement timeout ends the query; ingestion does not notice (S4, S5).

    The API gives up by itself ``_MARGIN_S`` (2 s) after the statement timeout, with the same
    answer. So the answer must come before that: three quarters of the margin are left for a slow
    machine, and 0.5 s separate the limit from the API's own deadline. PostgreSQL must also have
    ended the statements, while the table is still locked. Only the owner may take such a lock.
    """
    limit = api.settings.query_timeout_ms / 1000 + 0.75 * _MARGIN_S
    with api.owner.connect() as connection, connection.begin():
        connection.execute(text("LOCK TABLE request_observations IN ACCESS EXCLUSIVE MODE"))
        found: list[httpx.Response] = []
        askers = [
            threading.Thread(target=lambda path=path: found.append(api.get(path))) for path in PATHS
        ]
        for asker in askers:
            asker.start()
        assert _wait_for_queries(api, len(PATHS), 2) == len(PATHS)  # The probe does see them.
        assert _accepts_events(api)
        for asker in askers:
            asker.join()
        still_running = _wait_for_queries(api, 0, 1)
    slowest = max(answer.elapsed.total_seconds() for answer in found)
    assert {_failure(answer) for answer in found} == {(503, "query_timeout", "1")}
    assert (slowest < limit, still_running) == (True, 0), f"slowest {slowest:.2f} s of {limit} s"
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


# ----- contract 1.1 (ADR-0021 D2 to D5)


def _sent(api: Api, *events: dict[str, Any]) -> httpx.Response:
    return httpx.post(
        api.stack.api + "/v1/events/batch",
        content="\n".join(map(json.dumps, events)),
        headers={
            "Authorization": f"Bearer {api.stack.token}",
            "Content-Type": "application/x-ndjson",
        },
        timeout=20,
    )


def test_both_versions_in_one_batch_are_queued(api: Api) -> None:
    """And a version that nobody knows is refused without holding up the others."""
    at = T0 + timedelta(days=40)
    new = _made(at, schema_version="1.1", estimated_input_tokens=5)
    answer = _sent(api, _made(at), new, _made(at, schema_version="1.2"), new | {"x": 1}).json()
    assert [item["state"] for item in answer["results"]] == ["queued"] * 2 + ["rejected"] * 2
    codes = [item["errors"][0]["code"] for item in answer["results"][2:]]
    assert codes == ["unsupported_schema_version", "unknown_field"]


FORMS: list[tuple[dict[str, Any], int | None, str]] = [
    ({"total_tokens": 9, "input_tokens": 1, "output_tokens": 1}, 9, "measured"),
    ({"input_tokens": 4, "output_tokens": 4, "estimated_total_tokens": 7}, 8, "estimated"),
    ({"input_tokens": 4, "estimated_total_tokens": 7}, 7, "estimated"),
    ({"input_tokens": 4, "estimated_output_tokens": 3}, 7, "estimated"),
    ({"estimated_input_tokens": 4, "estimated_output_tokens": 3}, 7, "estimated"),
    ({"input_tokens": 4}, None, "unknown"),
    ({"estimated_output_tokens": 4}, None, "unknown"),
]


@pytest.mark.parametrize(("fields", "total", "state"), FORMS)
def test_summary_and_detail_agree_on_estimated_counts(
    api: Api, fields: dict[str, Any], total: int | None, state: str
) -> None:
    """The summary adds in SQL and the detail in Python, by one documented rule."""
    request = f"r-{secrets.token_hex(6)}"
    at = T0 + timedelta(days=50, hours=FORMS.index((fields, total, state)))
    made = {"event_type": "model_invocation", "provider_name": "ollama", "model_id": "m"}
    api.store(_made(at, schema_version="1.1", request_id=request, **made, **fields))
    window = _window(at, at + timedelta(minutes=1))
    (group,) = api.get("/v1/summary", **window).json()["groups"]
    detail = api.get(f"/v1/requests/{request}").json()
    for name in ("input_tokens", "output_tokens", "total_tokens"):
        assert group[name] == detail["usage"][name], name
    assert (group["total_tokens"]["value"], group["total_tokens"]["state"]) == (total, state)
    (point,) = api.get("/v1/timeseries", event_type="model_invocation", **window).json()["points"]
    assert point["input_tokens"] == group["input_tokens"]


def test_the_billed_cost_in_summary_and_detail(api: Api) -> None:
    at = T0 + timedelta(days=60)
    paid = {"event_type": "model_invocation", "provider_name": "paid", "schema_version": "1.1"}

    def cost(number: int, *amounts: tuple[str, str] | None) -> tuple[Any, Any]:
        """The cost of the same calls, once from the summary and once from the detail."""
        request, start = f"r-{secrets.token_hex(6)}", at + timedelta(hours=number)
        api.store(
            *(
                _made(start, request_id=request, model_id="m", **paid)
                | ({"billed_cost_amount": part[0], "billed_cost_currency": part[1]} if part else {})
                for part in amounts
            )
        )
        window = _window(start, start + timedelta(minutes=1))
        found = api.get("/v1/summary", **window).json()["cost_by_event_type"]["model_invocation"]
        return found, api.get(f"/v1/requests/{request}").json()["cost"]

    largest = "9" * 12 + "." + "9" * 12
    for number, amounts, amount, state, basis in (
        (0, [("0.1", "USD"), ("0.2", "USD")], "0.3", "measured", "provider_billed"),
        (
            1,
            [(largest, "EUR"), (largest, "EUR")],
            "1999999999999.999999999998",
            "measured",
            "provider_billed",
        ),
        (2, [("0.1", "USD"), ("0.2", "EUR")], None, "unknown", "mixed_currencies"),
        (3, [("0.1", "USD"), None], None, "unknown", "no_price_entry"),
    ):
        summary, detail = cost(number, *amounts)
        assert summary == detail
        assert (summary["amount"], summary["state"], summary["basis"]) == (amount, state, basis)


def test_a_new_row_without_content_holds_sql_null(api: Api) -> None:
    """Not the JSON value null (Phase 4 closing audit F6; ADR-0020 B1)."""
    ids = []
    forms: list[dict[str, Any]] = [{}, {"content": {}}, {"content": {"input_text": None}}]
    for content in forms:
        made = _made(T0 + timedelta(days=70), **content)
        api.store(made)
        ids.append(made["event_id"])
    names = ",".join(f"'{name}'" for name in ids)
    where = f"FROM request_observations WHERE event_id IN ({names})"
    assert api.stack.psql(f"SELECT count(*) {where} AND content IS NULL") == "3"
    kept = _made(T0 + timedelta(days=70), content={"input_text": ""})
    api.store(kept)
    found = api.stack.psql(
        "SELECT content::text FROM request_observations"  # noqa: S608 - an id made here
        f" WHERE event_id = '{kept['event_id']}'"
    )
    assert json.loads(found) == {"input_text": ""}
