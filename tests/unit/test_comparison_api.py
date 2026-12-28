"""The comparison endpoint without a database (gate P6-14, F-46).

Tokens, projects, methods, limits and errors are the ones of every query endpoint and are tested
together with them in ``test_query_api``; storing and reading runs in ``test_release_stack``.
"""

from typing import Any

import httpx
import pytest
from accept_support import BASE, TOKEN, Client, FakeQueue, make_settings, run
from driftwatch_evaluations.release.decision import decide
from driftwatch_evaluations.release.report import json_text
from driftwatch_ingest.registry import Corrupt
from release_support import policy, saved_run
from test_query_api import RUN_ID, FakeReader

PATH = f"/v1/comparisons/{RUN_ID}"


@pytest.fixture
def get(monkeypatch: pytest.MonkeyPatch) -> Any:
    settings = make_settings(monkeypatch)

    def _get(reader: FakeReader, path: str = PATH) -> httpx.Response:
        async def go() -> httpx.Response:
            async with Client(settings, FakeQueue(), reader=reader) as client:
                return await client.send("GET", path, token=TOKEN)

        return run(go)

    return _get


def test_it_gives_the_whole_decision(get: Any) -> None:
    artifact = decide(saved_run(), policy(), None).artifact
    reader = FakeReader([{"artifact": json_text(artifact)}])
    body = get(reader).json()
    assert body == {
        "api_version": "1",
        "project_id": BASE["project_id"],
        "comparison": artifact,
    }
    shown = body["comparison"]
    assert shown["rules"][0]["interval"] == [0.0, 0.0]
    assert (shown["aa"]["status"], shown["aa"]["repeats"]) == ("PASS", 3)
    assert shown["judge"]["status"] == "ADVISORY"
    assert (shown["outcome"], shown["reasons"][0]["code"]) == ("pass", "within_policy")
    assert str(reader.calls[0][1]) == RUN_ID


def test_an_unknown_decision_is_not_found(get: Any) -> None:
    answer = get(FakeReader())
    assert (answer.status_code, answer.json()["error"]) == (404, "not_found")


@pytest.mark.parametrize(
    "wanted",
    ["x", RUN_ID.upper(), RUN_ID.replace("-", ""), f"{{{RUN_ID}}}", RUN_ID + "0", "%00", "é"],
)
def test_only_the_usual_form_of_an_id_is_taken(get: Any, wanted: str) -> None:
    reader = FakeReader()
    answer = get(reader, f"/v1/comparisons/{wanted}")
    assert answer.status_code == 422
    assert answer.json()["errors"][0]["path"] == "/decision_id"
    assert reader.calls == []


def test_a_decision_that_was_changed_is_an_error_and_not_an_answer(get: Any) -> None:
    reader = FakeReader()
    reader.error = Corrupt("a stored decision does not match its hash")
    answer = get(reader)
    assert answer.status_code == 500
    assert "hash" not in answer.text


def test_there_is_no_list(get: Any) -> None:
    assert get(FakeReader(), "/v1/comparisons").status_code == 404
