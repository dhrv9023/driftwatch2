"""Evaluation runs in PostgreSQL and through the API (gates P5-2, P5-8; ADR-0021 D14 to D16)."""

import hashlib
import json
import secrets
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import build_dataset
import httpx
import pytest
from driftwatch_cli import evaluation, main
from driftwatch_cli.main import Exit
from driftwatch_core.settings import load_settings
from driftwatch_evaluations.files import text_hash
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.evaluations import EvaluationWriter, WriteFailed
from driftwatch_ingest.queries import MAX_RESULTS, MAX_RUNS
from driftwatch_providers import StubProvider
from driftwatch_sample_rag.chunkset import CHUNKING_ID
from proof import until
from stack import PROJECT_ID, Stack

pytestmark = pytest.mark.integration

OTHER = "other-project"
OTHER_TOKEN = secrets.token_urlsafe(32)
FULL = "project-with-many-runs"  # Of its own, so that OTHER stays empty in every order.
FULL_TOKEN = secrets.token_urlsafe(32)
DATASET = str(build_dataset.FOLDER)


@pytest.fixture(scope="module")
def served() -> Iterator[Stack]:
    stack = Stack(extra={"DW_QUERY_RATE_LIMIT_PER_SECOND": "1000"})
    hashes = {
        PROJECT_ID: hashlib.sha256(stack.token.encode()).hexdigest(),
        OTHER: hashlib.sha256(OTHER_TOKEN.encode()).hexdigest(),
        FULL: hashlib.sha256(FULL_TOKEN.encode()).hexdigest(),
    }
    stack.extra["DRIFTWATCH_PROJECT_TOKEN_HASHES"] = json.dumps(hashes)
    with stack:
        yield stack


@pytest.fixture
def writer(served: Stack, connected: None) -> Iterator[EvaluationWriter]:
    engine = make_engine(load_settings(env_file=None))
    yield EvaluationWriter(engine)
    engine.dispose()


@pytest.fixture
def connected(served: Stack, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    for name, value in served.settings_env().items():
        monkeypatch.setenv(name, value)


def _get(stack: Stack, path: str, token: str | None = None) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token or stack.token}"}
    return httpx.get(stack.api + path, headers=headers, timeout=20)


def _run(*arguments: str) -> tuple[int, dict[str, Any]]:
    code = main.main(["eval", "run", "--dataset", DATASET, "--store", *arguments])
    record: dict[str, Any] = json.loads(Path("evaluation-run.json").read_text(encoding="utf-8"))
    return code, record


def _made(project: str = PROJECT_ID, *, cases: int = 1, **changes: Any) -> dict[str, Any]:
    dataset = {"id": "d", "version": "1", "chunking_id": CHUNKING_ID, "split": "development"}
    return {
        "run_id": str(uuid.uuid4()),
        "project_id": project,
        "dataset": dataset | {"sha256": text_hash("d")},
        "kind": "fixture",
        "started_at": "2026-12-27T10:00:00.000+00:00",
        "repeats": 1,
        "expected_results": cases,
        "target": {},
        "judge": {"state": "off"},
        "evaluators": [{"name": "e", "version": "1", "advisory": False}],
        "configuration_sha256": text_hash("c"),
    } | changes


def _result(case_id: str, **changes: Any) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "repeat": 1,
        "evaluator": "e",
        "version": "1",
        "state": "ok",
        "numerator": 1,
        "denominator": 2,
        "advisory": False,
        "reason": None,
        "details": {},
    } | changes


def test_the_api_gives_the_same_figures_as_the_record(
    served: Stack, connected: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DRIFTWATCH_JUDGE_MODEL", "any")
    code, record = _run("--repeats", "2")
    assert code == Exit.GOOD
    answer = _get(served, f"/v1/evaluations/{record['run_id']}")
    assert answer.status_code == 200
    body = answer.json()
    same = ("run_id", "kind", "state", "repeats", "expected_results", "target", "judge")
    for name in (*same, "configuration_sha256", "results_sha256", "summary"):
        assert body["run"][name] == record[name], name
    assert body["run"]["judge"]["status"] == "ADVISORY"
    assert body["truncated"] is False

    def ordered(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(rows, key=lambda r: (r["repeat"], r["case_id"], r["evaluator"]))

    assert ordered(body["results"]) == ordered(record["results"])
    listed = _get(served, "/v1/evaluations").json()["runs"]
    assert next(run for run in listed if run["run_id"] == record["run_id"]) == body["run"]


def test_another_project_sees_nothing(served: Stack, writer: EvaluationWriter) -> None:
    run = _made()
    writer.begin(run, ["c1"])
    foreign = _get(served, f"/v1/evaluations/{run['run_id']}", OTHER_TOKEN)
    unknown = _get(served, f"/v1/evaluations/{uuid.uuid4()}", OTHER_TOKEN)
    assert foreign.status_code == unknown.status_code == 404
    assert foreign.json() == unknown.json()
    assert _get(served, "/v1/evaluations", OTHER_TOKEN).json()["runs"] == []


def test_a_killed_run_stays_visible_with_what_it_had(
    served: Stack, writer: EvaluationWriter
) -> None:
    run = _made(cases=4)
    writer.begin(run, ["c1", "c2", "c3", "c4"])
    writer.add(run["run_id"], _result("c1"))
    writer.add(run["run_id"], _result("c2", state="not_applicable", numerator=0, denominator=0))
    found = _get(served, f"/v1/evaluations/{run['run_id']}").json()["run"]
    line = found["summary"][0]
    assert found["state"] == "running"
    assert found["finished_at"] is found["results_sha256"] is None
    # Two results are missing and count as 0; only the one that does not apply is left out.
    assert (line["missing"], line["applicable"], line["score"]) == (2, 3, round(0.5 / 3, 6))
    assert line["score_of_complete"] == 0.5


def test_no_result_is_written_twice_or_out_of_range(writer: EvaluationWriter) -> None:
    run = _made()
    writer.begin(run, ["c1"])
    writer.add(run["run_id"], _result("c1"))
    for bad in (
        _result("c1"),
        _result("c2", numerator=3),
        _result("c2", numerator=-1),
        _result("c2", state="fine"),
    ):
        with pytest.raises(WriteFailed) as failed:
            writer.add(run["run_id"], bad)
        assert str(failed.value) == "IntegrityError"
    with pytest.raises(WriteFailed):
        writer.begin(run, ["c1"])


def test_the_answers_are_bounded(served: Stack, writer: EvaluationWriter) -> None:
    """At the limit nothing is cut; one more, and the answer says that it is not complete."""
    run = _made(FULL, cases=MAX_RESULTS + 1, started_at="2026-12-28T10:00:00+00:00")
    writer.begin(run, ["c1"])
    served.psql(
        "INSERT INTO evaluation_results SELECT "  # noqa: S608 - ids made here
        f"'{run['run_id']}', 'c' || n, 1, 'e', '1', 'ok', 1, 2, false, NULL, '{{}}'"
        f" FROM generate_series(1, {MAX_RESULTS}) n"
    )
    path = f"/v1/evaluations/{run['run_id']}"
    for truncated in (False, True):
        body = _get(served, path, FULL_TOKEN).json()
        assert (len(body["results"]), body["truncated"]) == (MAX_RESULTS, truncated)
        # The figures cover every result, also the ones that are not shown.
        assert body["run"]["summary"][0]["ok"] == MAX_RESULTS + truncated
        if not truncated:
            writer.add(run["run_id"], _result("last"))
    for _ in range(MAX_RUNS - 1):
        writer.begin(_made(FULL), ["c1"])
    body = _get(served, "/v1/evaluations", FULL_TOKEN).json()
    assert (len(body["runs"]), body["truncated"]) == (MAX_RUNS, False)
    assert body["runs"][0]["run_id"] == run["run_id"]  # The newest comes first.
    writer.begin(_made(FULL), ["c1"])
    body = _get(served, "/v1/evaluations", FULL_TOKEN).json()
    assert (len(body["runs"]), body["truncated"]) == (MAX_RUNS, True)


@pytest.mark.parametrize("captured", [True, False])
def test_no_text_reaches_any_channel(
    served: Stack,
    connected: None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    captured: bool,
) -> None:
    """Marker words in a question, an answer, a fact and a claim (AR-5, D14). Also with the project
    on the capture allowlist: evaluation stores no text at all."""
    marks = {name: f"zq{secrets.token_hex(8)}" for name in ("question", "answer", "fact")}
    case = {
        "case_id": "c1",
        "question": f"What does {marks['question']} do in Prometheus?",
        "status": "draft",
        "provenance": "constructed",
        "expected_documents": ["prom/storage"],
        "reference_answer": f"It is {marks['fact']}.",
        "required_facts": [[marks["fact"]]],
    }
    line = json.dumps(case) + "\n"
    files = {"name": "c.jsonl", "kind": "cases", "split": "development", "count": 1}
    dataset = {
        "format": "driftwatch-dataset/1",
        "dataset_id": "marked",
        "version": "1",
        "chunking_id": CHUNKING_ID,
        "provenance": {"made": "constructed"},
        "files": [files | {"sha256": text_hash(line)}],
    }
    Path("marked").mkdir()
    Path("marked/c.jsonl").write_text(line, encoding="utf-8", newline="\n")
    Path("marked/dataset.json").write_text(json.dumps(dataset), encoding="utf-8")
    reply = json.dumps({"answer": f"The {marks['answer']} keeps blocks on disk.", "citations": []})
    monkeypatch.setattr(evaluation, "make_provider", lambda _: StubProvider(answer=reply))
    monkeypatch.setenv("DRIFTWATCH_JUDGE_MODEL", "any")
    monkeypatch.setenv("DRIFTWATCH_LOG_LEVEL", "DEBUG")
    if captured:
        monkeypatch.setenv("DRIFTWATCH_CAPTURE_ALLOWLIST", json.dumps([PROJECT_ID]))
    assert main.main(["eval", "run", "--dataset", "marked", "--store"]) == Exit.GOOD
    record = Path("evaluation-run.json").read_text(encoding="utf-8")
    run = json.loads(record)
    grounded = next(r for r in run["results"] if r["evaluator"] == "groundedness_lexical")
    assert grounded["state"] == "ok"  # The marked claim really went through the evaluators.
    said = capsys.readouterr()
    channels = {
        "record": record,
        "output": said.out + said.err,
        "database": served.compose(
            *("exec", "-T", "postgres", "pg_dump", "-U", "driftwatch", "-d", "driftwatch")
        ),
        "queue": served.redis_cli("KEYS", "*"),
        "api": _get(served, f"/v1/evaluations/{run['run_id']}").text
        + _get(served, "/v1/evaluations").text,
        "logs": served.compose("logs", "--no-color"),
    }
    assert run["run_id"] in channels["database"]
    for name, text in channels.items():
        found = [kind for kind, mark in marks.items() if mark in text]
        assert found == [], name


def test_a_database_that_stops_during_a_run_is_reported_and_loses_nothing_written(
    served: Stack, connected: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Last in this file: it stops the database and starts it again."""
    before = int(served.psql("SELECT count(*) FROM evaluation_results"))
    real, calls = EvaluationWriter.add, []

    def add(self: EvaluationWriter, run_id: str, result: Any) -> None:
        calls.append(run_id)
        if len(calls) == 8:
            served.compose("stop", "--timeout", "20", "postgres")
        real(self, run_id, result)

    monkeypatch.setattr(EvaluationWriter, "add", add)
    try:
        assert main.main(["eval", "run", "--dataset", DATASET, "--store"]) == Exit.NOT_READY
    finally:
        # The health check of the container: the API's readiness can still be the one from before.
        served.up("postgres")
    until(lambda: _get(served, "/v1/evaluations").status_code == 200, timeout=60, what="the API")
    assert int(served.psql("SELECT count(*) FROM evaluation_results")) == before + 7
    found = _get(served, f"/v1/evaluations/{calls[0]}").json()["run"]
    assert (found["state"], sum(line["missing"] for line in found["summary"])) == ("running", 68)
