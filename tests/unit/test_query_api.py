"""The query endpoints without a database (gates P4-3, P4-7 and P4-9; ADR-0020 D10 to D20).

The rows have the form that the statements in ``driftwatch_ingest.queries`` return; the stack tests
run the statements themselves.
"""

import json
import secrets
import threading
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx
import psycopg
import psycopg.errors
import pytest
import sqlalchemy.exc
from accept_support import BASE, TOKEN, Client, FakeQueue, make_settings, run
from driftwatch_api.query import RateLimiter
from driftwatch_ingest.queries import MAX_EVENTS, MAX_GROUPS
from structlog.testing import capture_logs

PROJECT = BASE["project_id"]
T0 = datetime(2026, 1, 1, 12, tzinfo=UTC)
WINDOW = "from=2026-01-01T12:00:00Z&to=2026-01-01T13:00:00Z"
RUN_ID = "00000000-0000-4000-8000-0000000000aa"
PATHS = (
    "/v1/summary",
    "/v1/timeseries",
    "/v1/requests/r-1",
    "/v1/evaluations",
    f"/v1/evaluations/{RUN_ID}",
    f"/v1/comparisons/{RUN_ID}",
)


def figures(**changes: Any) -> dict[str, Any]:
    row = {
        "events": 4,
        "success": 3,
        "error": 1,
        "timeout": 0,
        "cancelled": 0,
        "percentiles": [10.0, 20.0, 30.0],
        "max_duration": 30.0,
        "with_duration": 4,
        "input_tokens": Decimal(40),
        "with_input": 4,
        "with_measured_input": 4,
        "output_tokens": Decimal(20),
        "with_output": 4,
        "with_measured_output": 4,
    }
    return row | changes


def group(**changes: Any) -> dict[str, Any]:
    row = figures() | {
        "event_type": "model_invocation",
        "provider": "ollama",
        "model": "m",
        "total_duration": Decimal("70.4"),
        "total_tokens": Decimal(60),
        "with_total": 4,
        "with_reported_total": 4,
        "without_usage": 0,
        "billed_events": 0,
        "billed_amount": None,
        "billed_currency": None,
        "billed_currencies": 0,
        "unbilled_input": Decimal(40),
        "unbilled_output": Decimal(20),
    }
    return row | changes


def detail(**changes: Any) -> dict[str, Any]:
    row = {
        "event_id": "00000000-0000-4000-8000-000000000001",
        "event_type": "model_invocation",
        "occurred_at": T0,
        "received_at": T0,
        "environment": "test",
        "operation": "chat",
        "status": "success",
        "error_type": None,
        "trace_id": "a" * 32,
        "span_id": "b" * 16,
        "parent_span_id": None,
        "provider": "ollama",
        "model": "m",
        "model_version": "sha",
        "prompt_id": "p",
        "prompt_version": "2",
        "retrieval_config_version": "r3",
        "duration_ms": 12.5,
        "input_tokens": 10,
        "output_tokens": 5,
        "total_tokens": None,
        "estimated_input_tokens": None,
        "estimated_output_tokens": None,
        "estimated_total_tokens": None,
        "billed_cost_amount": None,
        "billed_cost_currency": None,
        "attributes": {"k": "v", "n": 1},
        "captured": False,
        "fits": True,
        "content": None,
        "citations": None,
    }
    return row | changes


class FakeReader:
    def __init__(self, rows: Sequence[dict[str, Any]] = ()) -> None:
        self.rows = list(rows)
        self.error: Exception | None = None
        self.release = threading.Event()
        self.release.set()
        self.calls: list[tuple[Any, ...]] = []

    def _answer(self, *call: Any) -> Sequence[dict[str, Any]]:
        self.calls.append(call)
        self.release.wait(10)
        if self.error is not None:
            raise self.error
        return self.rows

    def summary(self, project: str, start: datetime, end: datetime) -> Any:
        return self._answer(project, start, end)

    def series(
        self, project: str, event_type: str, start: datetime, end: datetime, step: timedelta
    ) -> Any:
        return self._answer(project, event_type, start, end, step)

    def request(self, project: str, request: str, *, may_show_content: bool) -> Any:
        return self._answer(project, request, may_show_content)

    def evaluation_runs(self, project: str) -> Any:
        return self._answer(project)

    def release_decision(self, project: str, decision: UUID) -> Any:
        rows = self._answer(project, decision)
        return rows[0]["artifact"] if rows else None

    def evaluation_run(self, project: str, run: UUID) -> Any:
        rows = self._answer(project, run)
        return rows[0] if rows else None


@pytest.fixture
def ask(monkeypatch: pytest.MonkeyPatch) -> Callable[..., httpx.Response]:
    def _ask(
        reader: FakeReader, path: str, *, token: str | None = TOKEN, method: str = "GET", **env: str
    ) -> httpx.Response:
        settings = make_settings(monkeypatch, **env)

        async def go() -> httpx.Response:
            async with Client(settings, FakeQueue(), reader=reader) as client:
                return await client.send(method, path, token=token)

        return run(go)

    return _ask


Ask = Callable[..., httpx.Response]


# ----- who may ask


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("token", [None, "wrong", "", TOKEN + "x"])
def test_without_a_valid_token_nothing_is_read(ask: Ask, path: str, token: str | None) -> None:
    reader = FakeReader([detail()])
    answer = ask(reader, path, token=token)
    assert answer.status_code == 401
    assert answer.json()["errors"][0]["code"] == "unauthorized"
    assert reader.calls == []


@pytest.mark.parametrize("path", PATHS)
def test_the_project_is_the_one_of_the_token(ask: Ask, path: str) -> None:
    reader = FakeReader()
    ask(reader, path)
    assert [call[0] for call in reader.calls] == [PROJECT]


@pytest.mark.parametrize("path", PATHS)
def test_a_token_holder_cannot_name_a_project(ask: Ask, path: str) -> None:
    reader = FakeReader()
    answer = ask(reader, f"{path}?project_id=another")
    assert answer.status_code == 422
    assert answer.json()["errors"] == [{"code": "unknown_field", "path": "", "keyword": None}]
    assert reader.calls == []


@pytest.mark.parametrize("path", PATHS)
def test_without_authentication_the_project_must_be_named(ask: Ask, path: str) -> None:
    reader = FakeReader()
    missing = ask(reader, path, token=None, auth_mode="disabled")
    assert (missing.status_code, missing.json()["errors"][0]["code"]) == (422, "missing_field")
    bad = ask(reader, f"{path}?project_id=a%20b", token=None, auth_mode="disabled")
    assert bad.json()["errors"][0] == {
        "code": "invalid_value",
        "path": "/project_id",
        "keyword": None,
    }
    assert reader.calls == []
    ask(reader, f"{path}?project_id=named", token=None, auth_mode="disabled")
    assert reader.calls[0][0] == "named"


def test_unknown_and_foreign_requests_get_the_same_answer(ask: Ask) -> None:
    """The statement returns no row in both cases, so nothing tells them apart."""
    answer = ask(FakeReader([]), "/v1/requests/not-mine")
    assert answer.status_code == 404
    assert answer.json() == {
        "api_version": "1",
        "error": "not_found",
        "errors": [{"code": "not_found", "path": "", "keyword": None}],
    }


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH", "HEAD"])
def test_only_get_is_allowed(ask: Ask, path: str, method: str) -> None:
    reader = FakeReader([detail()])
    assert ask(reader, path, method=method).status_code == 405
    assert reader.calls == []


# ----- parameters

HOSTILE = [
    "from=yesterday",
    "from=",
    "from=2026-01-01",
    "from=2026-01-01T12:00:00",
    "from=2026-01-01T12:00:00%2B02:00",
    "from=2026-02-30T12:00:00Z",
    "from=2026-01-01T12:00:00Z%0A",
    "from=2026-01-01T12:00:00Z'%20OR%201=1--",
    "to=99999999999999999999",
    "to=-1",
    "to=0001-01-01T00:00:00Z",
    "from=2026-01-01T12:00:00Z&to=2026-01-01T12:00:00Z",
    "from=2026-01-01T13:00:00Z&to=2026-01-01T12:00:00Z",
    "from=2999-01-01T00:00:00Z",
    "from=2026-01-01T12:00:00Z&from=2026-01-01T12:00:00Z",
    "limit=10",
    "limit=-1",
    "FROM=2026-01-01T12:00:00Z",
    "=x",
    "%00=x",
    "a" * 1025,
    "from=" + "9" * 1020,
]


@pytest.mark.parametrize(
    ("length", "code"),
    [(1023, "unknown_field"), (1024, "unknown_field"), (1025, "invalid_value")],
)
def test_the_query_string_limit_is_exact(ask: Ask, length: int, code: str) -> None:
    """Up to the limit the names are read; beyond it nothing is."""
    answer = ask(FakeReader(), "/v1/summary?" + "x=".ljust(length, "a"))
    assert answer.status_code == 422
    assert answer.json()["errors"][0]["code"] == code


@pytest.mark.parametrize("query", HOSTILE)
@pytest.mark.parametrize("path", ["/v1/summary", "/v1/timeseries"])
def test_a_bad_parameter_is_refused_and_not_repeated(ask: Ask, path: str, query: str) -> None:
    reader = FakeReader()
    canary = "canary" + secrets.token_hex(8)
    for text in (query, f"{query}&{canary}={canary}"):
        with capture_logs() as logs:
            answer = ask(reader, f"{path}?{text}")
        assert answer.status_code == 422, answer.text
        assert answer.json()["errors"][0]["code"] in {"invalid_value", "unknown_field"}
        assert canary not in answer.text + json.dumps(logs)
    assert reader.calls == []


@pytest.mark.parametrize(
    "query",
    [
        "step=2m",
        "step=",
        "step=1m&step=1h",
        "step=1m;DROP",
        "event_type=requests",
        "event_type=REQUEST",
        "event_type=",
        "event_type=request&event_type=retrieval",
    ],
)
def test_step_and_type_come_from_fixed_lists(ask: Ask, query: str) -> None:
    reader = FakeReader()
    assert ask(reader, f"/v1/timeseries?{WINDOW}&{query}").status_code == 422
    assert reader.calls == []


@pytest.mark.parametrize("name", ["a b", "é", "x" * 129, "-a", "a%00", "a\n", "..%5c", "a'--"])
def test_an_id_that_the_contract_forbids_is_refused(ask: Ask, name: str) -> None:
    reader = FakeReader()
    answer = ask(reader, "/v1/requests/" + quote(name, safe="%"))
    assert answer.status_code == 422
    assert answer.json()["errors"][0]["path"] == "/request_id"
    assert reader.calls == []


def test_a_request_may_be_called_summary(ask: Ask) -> None:
    reader = FakeReader([detail()])
    assert ask(reader, "/v1/requests/summary").json()["request_id"] == "summary"
    assert ask(reader, "/v1/requests/" + "x" * 128).status_code == 200


@pytest.mark.parametrize(("seconds", "status"), [(-1, 200), (0, 200), (1, 422)])
def test_the_longest_window_is_31_days(ask: Ask, seconds: int, status: int) -> None:
    end = (T0 + timedelta(days=31, seconds=seconds)).isoformat().replace("+00:00", "Z")
    query = f"from=2026-01-01T12:00:00Z&to={end}"
    assert ask(FakeReader(), f"/v1/summary?{query}").status_code == status
    assert ask(FakeReader(), f"/v1/timeseries?{query}&step=1d").status_code == status


@pytest.mark.parametrize(("points", "status"), [(499, 200), (500, 200), (501, 422)])
def test_the_most_points_are_500(ask: Ask, points: int, status: int) -> None:
    end = (T0 + timedelta(minutes=points)).isoformat().replace("+00:00", "Z")
    answer = ask(FakeReader(), f"/v1/timeseries?from=2026-01-01T12:00:00Z&to={end}&step=1m")
    assert answer.status_code == status
    if status == 200:
        assert len(answer.json()["points"]) == points
    else:
        assert answer.json()["errors"][0]["path"] == "/step"


def test_the_default_window_is_the_last_hour(ask: Ask) -> None:
    reader = FakeReader()
    before = datetime.now(UTC)
    ask(reader, "/v1/summary")
    _, start, end = reader.calls[0]
    assert end - start == timedelta(hours=1)
    assert before <= end <= datetime.now(UTC)
    ask(reader, "/v1/summary?to=2026-01-01T12:00:00Z")
    assert reader.calls[1][1:] == (T0 - timedelta(hours=1), T0)


# ----- figures


def test_the_summary_labels_every_figure(ask: Ask) -> None:
    rows = [
        group(),
        group(event_type="request", provider="paid", without_usage=0),
        group(event_type="retrieval", provider=None, model=None, with_input=3, with_total=3),
        group(event_type="tool_call", with_reported_total=2),
    ]
    body = ask(FakeReader(rows), f"/v1/summary?{WINDOW}").json()
    local, paid, none, derived = body["groups"]
    assert (body["from"], body["to"]) == ("2026-01-01T12:00:00Z", "2026-01-01T13:00:00Z")
    assert local["statuses"] == {"success": 3, "error": 1, "timeout": 0, "cancelled": 0}
    assert local["success_rate"] == 0.75
    assert local["duration_ms"] == {
        "p50": 10.0,
        "p95": 20.0,
        "p99": 30.0,
        "max": 30.0,
        "events_without_value": 0,
    }
    assert local["input_tokens"]["state"] == "measured"
    # Zero spend and local time are separate figures (P4-4).
    assert local["cost"] == {
        "amount": "0",
        "currency": "USD",
        "state": "estimated",
        "basis": "local_no_provider_charge",
    }
    assert local["local_compute_ms"] == 70
    assert "not free" in body["pricing"]["note"]
    assert (paid["cost"]["amount"], paid["cost"]["basis"]) == (None, "no_price_entry")
    assert paid["local_compute_ms"] is None
    # One event without a count: the sum is unknown, and the known part is shown as such.
    assert none["input_tokens"] == {
        "value": None,
        "state": "unknown",
        "known": 40,
        "events_without_value": 1,
    }
    assert none["cost"]["basis"] == "no_provider"
    assert derived["total_tokens"]["state"] == "estimated"
    assert body["cost_by_event_type"]["request"]["state"] == "unknown"
    assert body["cost_by_event_type"]["model_invocation"]["amount"] == "0"
    assert body["pricing"]["catalog_version"] == "2026-12-26.1"


def test_no_count_at_all_is_unknown_and_not_zero(ask: Ask) -> None:
    empty: dict[str, Any] = {"input_tokens": None, "with_input": 0, "percentiles": None}
    row = group(**empty, max_duration=None, with_duration=0, total_duration=None)
    found = ask(FakeReader([row]), f"/v1/summary?{WINDOW}").json()["groups"][0]
    assert found["input_tokens"] == {
        "value": None,
        "state": "unknown",
        "known": None,
        "events_without_value": 4,
    }
    assert found["duration_ms"]["p50"] is None
    assert found["local_compute_ms"] is None


@pytest.mark.parametrize("extra", [-1, 0, 1])
def test_more_groups_than_the_limit_make_the_cost_unknown(ask: Ask, extra: int) -> None:
    rows = [group(model=f"m{n}") for n in range(MAX_GROUPS + extra)]
    body = ask(FakeReader(rows), f"/v1/summary?{WINDOW}").json()
    assert body["truncated"] is (extra == 1)
    assert len(body["groups"]) == min(MAX_GROUPS, MAX_GROUPS + extra)
    cost = body["cost_by_event_type"]["model_invocation"]
    assert cost["state"] == ("unknown" if extra == 1 else "estimated")


def test_empty_buckets_are_listed_without_invented_figures(ask: Ask) -> None:
    reader = FakeReader([{"bucket": T0 + timedelta(minutes=5), **figures()}])
    query = "from=2026-01-01T12:02:00Z&to=2026-01-01T12:11:00Z&step=5m"
    body = ask(reader, f"/v1/timeseries?{query}").json()
    starts = [point["start"] for point in body["points"]]
    assert starts == ["2026-01-01T12:00:00Z", "2026-01-01T12:05:00Z", "2026-01-01T12:10:00Z"]
    empty, filled, _ = body["points"]
    assert (empty["events"], filled["events"]) == (0, 4)
    assert empty["success_rate"] is None and empty["duration_ms"]["p50"] is None
    assert empty["input_tokens"] == {
        "value": None,
        "state": "unknown",
        "known": None,
        "events_without_value": 0,
    }
    assert set(empty) == set(filled)
    assert body["event_type"] == "request"  # The default, and the answer says so.


@pytest.mark.parametrize("start", ["0001-01-01T00:00:01Z", "9999-12-31T23:58:30Z"])
def test_the_ends_of_the_calendar(ask: Ask, start: str) -> None:
    end = start.replace("00:01Z", "00:59Z").replace("58:30Z", "59:59Z")
    query = f"from={start}&to={end}"
    assert ask(FakeReader(), f"/v1/summary?{query}").status_code == 200
    assert ask(FakeReader(), f"/v1/timeseries?{query}&step=1d").status_code == 200


# ----- one request


def _total(value: int | None, state: str, known: int | None, missing: int = 0) -> dict[str, Any]:
    return {"value": value, "state": state, "known": known, "events_without_value": missing}


def test_the_detail_shows_labels_usage_cost_and_trace(ask: Ask) -> None:
    rows = [
        detail(event_type="request", duration_ms=99.0, provider=None, model=None),
        detail(event_type="retrieval", input_tokens=3, output_tokens=0),
        detail(),
    ]
    body = ask(FakeReader(rows), "/v1/requests/r-1").json()
    assert (body["api_version"], body["request_id"], body["duration_ms"]) == ("1", "r-1", 99.0)
    # The calls are counted, not the request event that repeats them.
    assert body["usage"]["input_tokens"] == _total(13, "measured", 13)
    assert body["usage"]["total_tokens"] == _total(18, "estimated", 18)
    assert (body["cost"]["amount"], body["cost"]["state"]) == ("0", "estimated")
    assert body["local_compute_ms"] == 25
    assert body["traces"] == [{"trace_id": "a" * 32, "url": "unavailable"}]
    event = body["events"][2]
    labels = ("model", "model_version", "prompt_id", "prompt_version", "retrieval_config_version")
    assert [event[name] for name in labels] == ["m", "sha", "p", "2", "r3"]
    assert (event["content_state"], event["content"]) == ("none", None)


def test_the_trace_link(ask: Ask) -> None:
    url = "http://127.0.0.1:16686"
    linked = ask(FakeReader([detail()]), "/v1/requests/r", trace_ui_url=url).json()
    assert linked["traces"] == [{"trace_id": "a" * 32, "url": f"{url}/trace/{'a' * 32}"}]
    none = ask(FakeReader([detail(trace_id=None)]), "/v1/requests/r", trace_ui_url=url).json()
    assert none["traces"] == "unavailable"


def test_missing_usage_stays_unknown(ask: Ask) -> None:
    rows = [detail(), detail(output_tokens=None, provider="paid")]
    body = ask(FakeReader(rows), "/v1/requests/r").json()
    assert body["usage"]["output_tokens"] == _total(None, "unknown", 5, missing=1)
    assert body["usage"]["total_tokens"] == _total(None, "unknown", 15, missing=1)
    assert body["cost"]["state"] == "unknown"
    assert body["events"][1]["usage"]["output_tokens"] == {"value": None, "state": "unknown"}


def test_a_request_event_counts_when_there_are_no_calls(ask: Ask) -> None:
    body = ask(FakeReader([detail(event_type="request")]), "/v1/requests/r").json()
    assert body["usage"]["input_tokens"] == _total(10, "measured", 10)
    only_tool = ask(FakeReader([detail(event_type="tool_call")]), "/v1/requests/r").json()
    assert only_tool["usage"]["input_tokens"] == _total(None, "unknown", None)
    assert only_tool["cost"]["basis"] == "no_usage"
    assert only_tool["duration_ms"] is None


@pytest.mark.parametrize("extra", [-1, 0, 1])
def test_more_events_than_the_limit_make_totals_unknown(ask: Ask, extra: int) -> None:
    rows = [detail() for _ in range(MAX_EVENTS + extra)]
    body = ask(FakeReader(rows), "/v1/requests/r").json()
    assert (body["truncated"], len(body["events"])) == (extra == 1, min(100, 100 + extra))
    state = "unknown" if extra == 1 else "measured"
    assert body["usage"]["input_tokens"]["state"] == state
    assert (body["usage"]["input_tokens"]["value"] is None) is (extra == 1)


@pytest.mark.parametrize(("with_duration", "expected"), [(4, 70), (3, None), (1, None), (0, None)])
def test_a_partial_local_time_is_not_shown_as_the_whole(
    ask: Ask, with_duration: int, expected: int | None
) -> None:
    """D25, summary: four events, of which some have no duration."""
    total = Decimal("70.4") if with_duration else None
    row = group(with_duration=with_duration, total_duration=total)
    answer = ask(FakeReader([row]), f"/v1/summary?{WINDOW}")
    found = answer.json()["groups"][0]
    assert found["local_compute_ms"] == expected
    assert found["duration_ms"]["events_without_value"] == 4 - with_duration
    assert ('"local_compute_ms":null' in answer.text) is (expected is None)


def _local_time(durations: list[float | None], limit: int = MAX_EVENTS) -> int | None:
    """The documented rule, written again without the code of the API."""
    if not durations or None in durations or len(durations) > limit:
        return None
    return round(sum(value for value in durations if value is not None))


@pytest.mark.parametrize(
    "durations",
    [
        [12.5],
        [None],
        [10.0, 10.0, 10.0],
        [None, None],
        [10.0] * 99 + [None],
        [10.0] * 100,
        [10.0] * 101,
    ],
    ids=["one", "one missing", "ties", "none", "one of many", "at the limit", "over the limit"],
)
def test_the_local_time_of_a_request_is_whole_or_unknown(
    ask: Ask, durations: list[float | None]
) -> None:
    """D25, detail."""
    rows = [detail(duration_ms=value) for value in durations]
    body = ask(FakeReader(rows), "/v1/requests/r").json()
    assert body["local_compute_ms"] == _local_time(durations)


@pytest.mark.parametrize(
    ("requests", "others", "expected"),
    [(0, 1, None), (1, 0, 99.0), (1, 99, 99.0), (1, 100, None), (2, 0, None), (2, 1, None)],
)
def test_the_duration_needs_exactly_one_request_event(
    ask: Ask, requests: int, others: int, expected: float | None
) -> None:
    """With more events than are read, a second request event may be among the rest (D25)."""
    rows = [detail(event_type="request", duration_ms=99.0) for _ in range(requests)]
    rows += [detail() for _ in range(others)]
    assert ask(FakeReader(rows), "/v1/requests/r").json()["duration_ms"] == expected
    missing = [detail(event_type="request", duration_ms=None)]
    assert ask(FakeReader(missing), "/v1/requests/r").json()["duration_ms"] is None


def test_a_paid_call_neither_adds_to_the_local_time_nor_hides_it(ask: Ask) -> None:
    rows = [detail(), detail(provider="paid", duration_ms=1000.0)]
    assert ask(FakeReader(rows), "/v1/requests/r").json()["local_compute_ms"] == 12
    rows[1]["duration_ms"] = None  # Its time is no part of the sum, so the sum is still whole.
    assert ask(FakeReader(rows), "/v1/requests/r").json()["local_compute_ms"] == 12


# ----- content

ALLOWED = {"capture_allowlist": json.dumps([PROJECT])}


def _captured(text: str, **changes: Any) -> dict[str, Any]:
    content = {"input_text": text, "documents": [{"source_id": "s", "text": text}]}
    return detail(**({"captured": True, "content": content, "citations": ["s"]} | changes))


def test_content_is_shown_only_while_the_project_may_capture(ask: Ask) -> None:
    reader = FakeReader([_captured("hello")])
    shown = ask(reader, "/v1/requests/r", **ALLOWED).json()["events"][0]
    assert shown["content_state"] == "available"
    assert shown["content"]["input_text"] == "hello"
    assert reader.calls[-1][2] is True


def test_content_is_withheld_when_capture_is_off(ask: Ask) -> None:
    canary = "canary" + secrets.token_hex(8)
    # The statement sends no content in this case; even if it did, it would not be shown.
    reader = FakeReader([_captured(canary)])
    answer = ask(reader, "/v1/requests/r")
    assert canary not in answer.text
    assert answer.json()["events"][0]["content_state"] == "withheld"
    assert reader.calls[-1][2] is False
    other = ask(reader, "/v1/requests/r", capture_allowlist='["another"]')
    assert canary not in other.text


def test_content_over_the_limit_is_named_as_omitted(ask: Ask) -> None:
    reader = FakeReader([_captured("x", fits=False, content=None, citations=None)])
    event = ask(reader, "/v1/requests/r", **ALLOWED).json()["events"][0]
    assert (event["content_state"], event["content"]) == ("omitted", None)


def test_stored_text_is_redacted_again(ask: Ask) -> None:
    """Rows from before the redaction fix can hold what the old patterns missed (S9)."""
    secret = secrets.token_hex(12)
    row = _captured(f"DB_PASSWORD={secret}", attributes={"note": f"client_secret={secret}"})
    answer = ask(FakeReader([row]), "/v1/requests/r", **ALLOWED)
    assert secret not in answer.text
    assert answer.text.count("[REDACTED:credentials]") == 3


@pytest.mark.parametrize("path", PATHS)
def test_an_answer_is_not_kept_by_a_cache(ask: Ask, path: str) -> None:
    for token in (TOKEN, None):
        answer = ask(FakeReader(), path, token=token)
        assert answer.headers["cache-control"] == "no-store"
        assert answer.headers["content-type"] == "application/json"


# ----- when there is no answer


def _wrapped(error: Exception) -> Exception:
    return sqlalchemy.exc.OperationalError("SELECT 1", {}, error)


UNAVAILABLE = [
    _wrapped(psycopg.OperationalError("connection refused")),
    _wrapped(psycopg.errors.AdminShutdown()),
    _wrapped(psycopg.errors.CannotConnectNow()),
    _wrapped(psycopg.errors.TooManyConnections()),
    psycopg.errors.ConnectionTimeout(),
    ConnectionResetError(),
]


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("error", UNAVAILABLE, ids=lambda error: type(error).__name__)
def test_a_database_that_is_down_is_not_empty_data(ask: Ask, path: str, error: Exception) -> None:
    reader = FakeReader()
    reader.error = error
    answer = ask(reader, path)
    assert answer.status_code == 503
    assert answer.json() == {
        "api_version": "1",
        "error": "database_unavailable",
        "errors": [{"code": "database_unavailable", "path": "", "keyword": None}],
    }
    assert answer.headers["retry-after"] == "1"


@pytest.mark.parametrize(
    ("error", "name"),
    [
        (_wrapped(psycopg.errors.QueryCanceled()), "query_timeout"),
        (sqlalchemy.exc.TimeoutError(), "query_busy"),
    ],
)
def test_slow_and_busy_have_names_of_their_own(ask: Ask, error: Exception, name: str) -> None:
    reader = FakeReader()
    reader.error = error
    answer = ask(reader, "/v1/summary")
    assert (answer.status_code, answer.json()["error"]) == (503, name)
    assert [item["code"] for item in answer.json()["errors"]] == [name]
    assert answer.headers["retry-after"] == "1"


def test_a_defect_is_a_500_without_details(ask: Ask) -> None:
    canary = "canary" + secrets.token_hex(8)
    reader = FakeReader()
    reader.error = sqlalchemy.exc.ProgrammingError(canary, {}, psycopg.errors.UndefinedTable())
    with capture_logs() as logs:
        answer = ask(reader, "/v1/summary")
    assert (answer.status_code, answer.json()) == (500, {"error": "internal"})
    assert canary not in answer.text + json.dumps(logs)


def test_failures_are_counted_and_logs_hold_no_values(monkeypatch: pytest.MonkeyPatch) -> None:
    canary = "canary" + secrets.token_hex(8)
    reader = FakeReader()
    reader.error = _wrapped(psycopg.errors.QueryCanceled())

    async def go() -> str:
        async with Client(make_settings(monkeypatch), FakeQueue(), reader=reader) as client:
            await client.get(f"/v1/requests/{canary}", token=TOKEN)
            await client.get(f"/v1/requests/{canary}/x", token=TOKEN)
            await client.get(f"/v1/summary?{canary}=1", token=TOKEN)
            return (await client.get("/metrics")).text

    with capture_logs() as logs:
        text = run(go)
    assert canary not in text + json.dumps(logs)
    assert 'driftwatch_query_failures_total{reason="query_timeout"} 1.0' in text
    assert (
        'driftwatch_api_requests_total{endpoint="/v1/requests/{request_id}",status_class="5xx"} 1.0'
        in text
    )


# ----- limits


@pytest.mark.parametrize("limit", [1, 20])
def test_the_rate_limit_at_its_edge(limit: int) -> None:
    limiter = RateLimiter(limit)
    assert [limiter.take("a", 5) for _ in range(limit + 1)] == [True] * limit + [False]
    assert limiter.take("b", 5)  # Another project has its own.
    assert limiter.take("a", 6)
    assert len(limiter._used) == 1  # Only the current second is kept.


def test_too_many_queries_get_429(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("driftwatch_api.query_routes.time.time", lambda: 1000.0)
    reader = FakeReader()

    async def go() -> list[httpx.Response]:
        settings = make_settings(monkeypatch, query_rate_limit_per_second="2")
        async with Client(settings, FakeQueue(), reader=reader) as client:
            return [await client.get("/v1/summary", token=TOKEN) for _ in range(3)]

    answers = run(go)
    assert [answer.status_code for answer in answers] == [200, 200, 429]
    assert answers[2].json()["errors"][0]["code"] == "rate_limited"
    assert answers[2].headers["retry-after"] == "1"
    assert len(reader.calls) == 2


@pytest.mark.parametrize(
    ("postgres_up", "expected"), [(True, "query_timeout"), (False, "database_unavailable")]
)
def test_hanging_queries_leave_ingestion_alone(
    postgres_up: bool, expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Four hang; the fifth is told so; events are accepted; and all of it recovers."""
    import asyncio

    monkeypatch.setattr("driftwatch_api.query._MARGIN_S", 1.4)
    reader = FakeReader()
    reader.release.clear()

    async def go() -> None:
        settings = make_settings(monkeypatch, query_timeout_ms="100")
        client = Client(settings, FakeQueue(), reader=reader, postgres_up=postgres_up)
        async with client:
            hanging = [
                asyncio.create_task(client.get("/v1/summary", token=TOKEN)) for _ in range(4)
            ]
            await asyncio.sleep(0.1)
            began = time.monotonic()
            accepted = await client.post("/v1/events", json.dumps(BASE).encode())
            assert accepted.status_code == 202
            assert time.monotonic() - began < 0.5
            fifth = await client.get("/v1/summary", token=TOKEN)
            assert (fifth.status_code, fifth.json()["error"]) == (503, "query_busy")
            for answer in await asyncio.gather(*hanging):
                assert (answer.status_code, answer.json()["error"]) == (503, expected)
            assert len(reader.calls) == 4
            reader.release.set()
            await asyncio.sleep(0.1)
            assert (await client.get("/v1/summary", token=TOKEN)).status_code == 200

    run(go)


# ----- contract 1.1: estimated counts and the billed cost (ADR-0021 D3, D4)

ESTIMATED = {
    "input_tokens": None,
    "output_tokens": None,
    "estimated_input_tokens": 7,
    "estimated_output_tokens": 2,
}
BILLED = {"billed_cost_amount": Decimal("0.250000000000"), "billed_cost_currency": "USD"}


def test_an_estimated_count_is_never_called_measured(ask: Ask) -> None:
    body = ask(FakeReader([detail(), detail(**ESTIMATED)]), "/v1/requests/r").json()
    assert body["usage"]["input_tokens"] == _total(17, "estimated", 17)
    assert body["events"][0]["usage"]["input_tokens"] == {"value": 10, "state": "measured"}
    assert body["events"][1]["usage"] == {
        "input_tokens": {"value": 7, "state": "estimated"},
        "output_tokens": {"value": 2, "state": "estimated"},
        "total_tokens": {"value": 9, "state": "estimated"},
    }


def test_a_group_with_one_estimate_is_estimated(ask: Ask) -> None:
    row = group(with_measured_input=3, with_measured_output=4)
    found = ask(FakeReader([row]), f"/v1/summary?{WINDOW}").json()["groups"][0]
    assert found["input_tokens"] == _total(40, "estimated", 40)
    assert found["output_tokens"] == _total(20, "measured", 20)
    # D25 still holds: with a missing count there is no total, whatever the rest is.
    partial = group(with_input=3, with_measured_input=2)
    found = ask(FakeReader([partial]), f"/v1/summary?{WINDOW}").json()["groups"][0]
    assert found["input_tokens"] == _total(None, "unknown", 40, missing=1)


def test_a_billed_cost_is_measured_and_needs_no_price(ask: Ask) -> None:
    paid = detail(provider="paid", **BILLED)
    body = ask(FakeReader([paid]), "/v1/requests/r").json()
    expected = {
        "amount": "0.25",
        "currency": "USD",
        "state": "measured",
        "basis": "provider_billed",
    }
    assert body["cost"] == body["events"][0]["cost"] == expected
    # A local call beside it adds nothing, but its zero is calculated here.
    body = ask(FakeReader([paid, detail()]), "/v1/requests/r").json()
    assert body["cost"] == expected | {"state": "estimated"}
    # One call without a known cost leaves no total.
    body = ask(FakeReader([paid, detail(provider="paid")]), "/v1/requests/r").json()
    assert body["cost"]["amount"] is None
    assert body["cost"]["state"] == "unknown"


def test_currencies_are_never_added(ask: Ask) -> None:
    euro = detail(**(BILLED | {"billed_cost_currency": "EUR"}))
    body = ask(FakeReader([detail(**BILLED), euro]), "/v1/requests/r").json()
    assert (body["cost"]["amount"], body["cost"]["basis"]) == (None, "mixed_currencies")
    alone = ask(FakeReader([euro]), "/v1/requests/r").json()
    assert (alone["cost"]["amount"], alone["cost"]["currency"]) == ("0.25", "EUR")
    row = group(billed_events=4, billed_amount=Decimal(1), billed_currencies=2)
    body = ask(FakeReader([row]), f"/v1/summary?{WINDOW}").json()
    assert body["groups"][0]["cost"]["basis"] == "mixed_currencies"
    assert body["cost_by_event_type"]["model_invocation"]["amount"] is None


def test_the_cost_of_a_group_that_is_billed_in_part(ask: Ask) -> None:
    changes = {
        "billed_amount": Decimal("1.5"),
        "billed_currency": "USD",
        "billed_currencies": 1,
        "provider": "paid",
    }
    whole = group(billed_events=4, without_usage=0, **changes)
    body = ask(FakeReader([whole]), f"/v1/summary?{WINDOW}").json()
    assert body["groups"][0]["cost"]["state"] == "measured"
    assert body["cost_by_event_type"]["model_invocation"]["amount"] == "1.5"
    # Three billed events and one of a provider without a price: the part is not the whole.
    part = group(billed_events=3, **changes)
    body = ask(FakeReader([part]), f"/v1/summary?{WINDOW}").json()
    assert body["groups"][0]["cost"]["amount"] is None
    assert body["groups"][0]["cost"]["basis"] == "no_price_entry"
