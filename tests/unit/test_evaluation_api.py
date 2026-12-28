"""The answers of the evaluation endpoints without a database (gates P5-3 and P5-8, ADR-0021 D16).

Tokens, projects, methods, limits and errors are the ones of every query endpoint and are tested
together with them in ``test_query_api``; the statements run in ``test_evaluation_store``.
"""

from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx
import pytest
from accept_support import BASE, TOKEN, Client, FakeQueue, make_settings, run
from driftwatch_ingest.queries import MAX_RESULTS, MAX_RUNS
from test_query_api import RUN_ID, FakeReader

PROJECT = BASE["project_id"]
EVALUATORS = [
    {"name": "groundedness_lexical", "version": "1", "advisory": False},
    {"name": "groundedness_judge", "version": "1", "advisory": True},
]


def stored(**changes: Any) -> dict[str, Any]:
    """A row in the form that the statement returns."""
    row = {
        "run_id": UUID(RUN_ID),
        "split": "development",
        "kind": "stub",
        "state": "completed",
        "started_at": datetime(2026, 1, 1, 12, tzinfo=UTC),
        "finished_at": datetime(2026, 1, 1, 13, tzinfo=UTC),
        "repeats": 1,
        "expected_results": 8,
        "target": {"model": "m"},
        "judge": {"state": "on", "status": "ADVISORY"},
        "evaluators": EVALUATORS,
        "configuration_sha256": "c" * 64,
        "results_sha256": "r" * 64,
        "dataset_sha256": "d" * 64,
        "dataset_id": "d",
        "dataset_version": "1",
        "chunking_id": "ck1-x",
        "figures": [
            {
                "evaluator": "groundedness_lexical",
                "stored": 3,
                "ok": 1,
                "incomplete": 1,
                "extraction_failed": 0,
                "not_applicable": 1,
                "numerator": 1,
                "denominator": 2,
                "value_sum": 0.5,
            }
        ],
        "results": [result()],
    }
    return row | changes


def result(**changes: Any) -> dict[str, Any]:
    row = {
        "case_id": "q01",
        "repeat": 1,
        "evaluator": "groundedness_lexical",
        "version": "1",
        "state": "ok",
        "numerator": 1,
        "denominator": 2,
        "advisory": False,
        "reason": None,
        "details": {"claims": []},
    }
    return row | changes


@pytest.fixture
def get(monkeypatch: pytest.MonkeyPatch) -> Any:
    def _get(reader: FakeReader, path: str) -> httpx.Response:
        settings = make_settings(monkeypatch)

        async def go() -> httpx.Response:
            async with Client(settings, FakeQueue(), reader=reader) as client:
                return await client.send("GET", path, token=TOKEN)

        return run(go)

    return _get


def test_missing_and_incomplete_results_stay_in_the_denominator(get: Any) -> None:
    body = get(FakeReader([stored()]), f"/v1/evaluations/{RUN_ID}").json()
    lexical, judge = body["run"]["summary"]
    # Four are owed: one is good, one incomplete, one missing; one does not apply.
    assert (lexical["expected"], lexical["missing"], lexical["applicable"]) == (4, 1, 3)
    assert (lexical["score"], lexical["score_of_complete"]) == (round(0.5 / 3, 6), 0.5)
    # An evaluator without any stored result is shown, with nothing achieved.
    assert (judge["missing"], judge["score"], judge["score_of_complete"]) == (4, 0.0, None)


def test_the_advisory_flag_is_shown_for_run_and_result(get: Any) -> None:
    judged = result(evaluator="groundedness_judge", advisory=True)
    row = stored(results=[result(), judged])
    body = get(FakeReader([row]), f"/v1/evaluations/{RUN_ID}").json()
    assert [line["advisory"] for line in body["run"]["summary"]] == [False, True]
    assert [line["advisory"] for line in body["results"]] == [False, True]
    assert body["run"]["judge"]["status"] == "ADVISORY"
    listed = get(FakeReader([row]), "/v1/evaluations").json()["runs"][0]
    assert listed == body["run"]


@pytest.mark.parametrize(
    ("state", "numerator", "denominator", "value"),
    [("ok", 1, 4, 0.25), ("ok", 0, 0, None), ("incomplete", 1, 4, None)],
)
def test_only_a_complete_result_has_a_value(
    get: Any, state: str, numerator: int, denominator: int, value: float | None
) -> None:
    row = result(state=state, numerator=numerator, denominator=denominator)
    body = get(FakeReader([stored(results=[row])]), f"/v1/evaluations/{RUN_ID}").json()
    assert body["results"][0]["value"] == value


@pytest.mark.parametrize("extra", [-1, 0, 1])
def test_the_answers_are_cut_and_say_so(get: Any, extra: int) -> None:
    listed = get(FakeReader([stored()] * (MAX_RUNS + extra)), "/v1/evaluations").json()
    assert (len(listed["runs"]), listed["truncated"]) == (MAX_RUNS + min(extra, 0), extra > 0)
    many = stored(results=[result()] * (MAX_RESULTS + extra))
    shown = get(FakeReader([many]), f"/v1/evaluations/{RUN_ID}").json()
    assert (len(shown["results"]), shown["truncated"]) == (MAX_RESULTS + min(extra, 0), extra > 0)


@pytest.mark.parametrize(
    "wanted",
    [
        "x",
        RUN_ID.upper(),
        RUN_ID.replace("-", ""),
        f"{{{RUN_ID}}}",
        f"urn:uuid:{RUN_ID}",
        RUN_ID + "\n",
        RUN_ID + "0",
        "' OR 1=1 --",
        "\x00",
        "\u0660" * 36,
    ],
)
def test_only_the_usual_form_of_an_id_is_read(get: Any, wanted: str) -> None:
    reader = FakeReader([stored()])
    answer = get(reader, f"/v1/evaluations/{quote(wanted, safe='')}")
    assert answer.status_code == 422
    assert answer.json()["errors"][0] == {
        "code": "invalid_value",
        "path": "/run_id",
        "keyword": None,
    }
    assert reader.calls == []


def test_a_project_without_a_run_gets_an_empty_list(get: Any) -> None:
    body = get(FakeReader(), "/v1/evaluations").json()
    assert (body["project_id"], body["runs"], body["truncated"]) == (PROJECT, [], False)
