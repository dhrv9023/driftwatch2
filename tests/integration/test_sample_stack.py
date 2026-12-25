"""The whole sample profile with the stub provider (gates P3-1 to P3-9). Evidence kind: stub.

Question -> sample application -> API -> Redis -> worker -> PostgreSQL, and in parallel
sample application -> Collector -> Jaeger. Everything runs in containers.
"""

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from driftwatch_core.settings import load_settings
from driftwatch_ingest.keys import StreamKeys
from driftwatch_providers import StubProvider
from driftwatch_sample_rag.chunking import split_document
from driftwatch_sample_rag.config import RetrievalConfig
from driftwatch_sample_rag.corpus import load_documents
from driftwatch_sample_rag.store import PgStore, StoreUnavailable, make_engine
from sample_support import MemoryStore
from stack import PROJECT_ID, Stack

pytestmark = pytest.mark.integration

SERVICES = (
    "redis",
    "postgres",
    "migrate",
    "api",
    "worker",
    "jaeger",
    "otel-collector",
    "sample-app",
)
QUESTION = "How long does Prometheus keep samples by default?"
CANARY = "quagga-4417"
SECRET = "ghp_" + "Zx9Q" * 8  # Made up; only its shape is that of a token.
SPANS = {
    "POST /v1/ask": None,
    "retrieval": "POST /v1/ask",
    "embeddings stub-embedding": "retrieval",
    "prompt_construction": "POST /v1/ask",
    "chat stub-chat": "POST /v1/ask",
    "response_completion": "POST /v1/ask",
}


@pytest.fixture(scope="module")
def sample() -> Iterator[Stack]:
    with Stack(services=SERVICES, capture=(PROJECT_ID,)) as running:
        yield running


def _until[T](read: Callable[[], T | None], what: str, timeout: float = 40) -> T:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            value = read()
        except OSError, ValueError:
            value = None
        if value is not None:
            return value
        time.sleep(0.25)
    raise TimeoutError(what)


def _http(url: str, body: Any = None) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(  # noqa: S310 - loopback only
        url, data, {"Content-Type": "application/json"} if data else {}
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        with error:
            return error.code, json.loads(error.read())


def _ask(stack: Stack, question: str = QUESTION) -> tuple[int, Any]:
    return _http(f"http://127.0.0.1:{stack.sample_port}/v1/ask", {"question": question})


def _ready(stack: Stack) -> Any:
    return _http(f"http://127.0.0.1:{stack.sample_port}/readyz")[1]


def _rows(stack: Stack, request_id: str, expected: int = 3) -> dict[str, dict[str, Any]]:
    """The stored events of one request, by event type."""
    assert request_id.removeprefix("req-").isalnum()  # Only then it may be a part of the SQL.
    sql = (
        "SELECT coalesce(json_agg(row_to_json(o)), '[]') FROM ("  # noqa: S608
        "SELECT o.*, m.provider_name, m.model_id, m.model_version, p.prompt_id, p.prompt_version"
        " FROM request_observations o LEFT JOIN model_versions m ON m.id = o.model_version_id"
        " LEFT JOIN prompt_versions p ON p.id = o.prompt_version_id"
        f" WHERE request_id = '{request_id}') o"
    )

    def read() -> dict[str, dict[str, Any]] | None:
        rows = json.loads(stack.psql(sql))
        return {row["event_type"]: row for row in rows} if len(rows) == expected else None

    return _until(read, f"{expected} rows of {request_id}")


def _trace(stack: Stack, trace_id: str, spans: int = len(SPANS)) -> list[dict[str, Any]]:
    def read() -> list[dict[str, Any]] | None:
        data = _http(f"http://127.0.0.1:{stack.jaeger_port}/api/traces/{trace_id}")[1]["data"]
        found: list[dict[str, Any]] = data[0]["spans"] if data else []
        return found if len(found) == spans else None

    return _until(read, f"{spans} spans of the trace")


def _tags(span: dict[str, Any]) -> dict[str, Any]:
    return {tag["key"]: tag["value"] for tag in span["tags"]}


def _logs(stack: Stack) -> str:
    return stack.compose("logs", "--no-color", *(s for s in SERVICES if s != "jaeger"))


def _restart(stack: Stack, service: str) -> None:
    stack.compose("restart", "--timeout", "10", service)
    stack.up(service)


# ----- one request, from question to rows and trace


def test_the_trace_and_the_rows_describe_the_same_request(sample: Stack) -> None:
    status, body = _ask(sample)
    assert status == 200
    assert body["citations"]
    rows = _rows(sample, body["request_id"])
    spans = {span["operationName"]: span for span in _trace(sample, body["trace_id"])}

    names = {span["spanID"]: name for name, span in spans.items()}
    parents = {
        name: names[span["references"][0]["spanID"]] if span["references"] else None
        for name, span in spans.items()
    }
    assert parents == SPANS
    for event_type, name in (
        ("request", "POST /v1/ask"),
        ("retrieval", "retrieval"),
        ("model_invocation", "chat stub-chat"),
    ):
        row, tags = rows[event_type], _tags(spans[name])
        assert row["span_id"] == spans[name]["spanID"]
        assert row["trace_id"] == body["trace_id"]
        assert tags["driftwatch.request_id"] == row["request_id"] == body["request_id"]
        assert row["project_id"] == PROJECT_ID
        assert row["status"] == "success"
        # Jaeger has whole microseconds, the row has milliseconds with three decimals.
        assert float(row["duration_ms"]) == pytest.approx(spans[name]["duration"] / 1000, abs=0.002)
    chat, call = _tags(spans["chat stub-chat"]), rows["model_invocation"]
    assert call["input_tokens"] == chat["gen_ai.usage.input_tokens"] > 0
    assert call["output_tokens"] == chat["gen_ai.usage.output_tokens"] > 0
    assert call["total_tokens"] == call["input_tokens"] + call["output_tokens"]
    assert (call["provider_name"], call["model_id"]) == ("stub", "stub-chat")
    assert call["model_version"] == chat["driftwatch.model.digest"] == "stub-1"
    assert (call["prompt_id"], call["prompt_version"]) == ("sample-rag-answer", "1")
    found = rows["retrieval"]
    assert found["retrieval_config_version"] == body["retrieval_config_version"]
    assert [c["source_id"] for c in found["citations"]] == [
        p["source_id"] for p in body["retrieved"]
    ]
    assert found["attributes"]["top_k"] == 4


def test_a_failure_is_in_the_trace_and_the_rows(sample: Stack) -> None:
    """PostgreSQL is away for one question, then the events arrive when it is back."""
    assert _ask(sample)[0] == 200
    sample.compose("stop", "--timeout", "10", "postgres")
    try:
        status, body = _ask(sample)
        assert (status, body["error"]) == (503, "store_unavailable")
    finally:
        sample.up("postgres")
    rows = _rows(sample, body["request_id"], expected=2)
    assert set(rows) == {"request", "retrieval"}
    for row in rows.values():
        assert (row["status"], row["error_type"]) == ("error", "unavailable")
    spans = _trace(sample, body["trace_id"], spans=3)
    assert {_tags(s)["error.type"] for s in spans if "error.type" in _tags(s)} == {"unavailable"}
    assert _until(lambda: _ask(sample) if _ready(sample)["state"] == "ready" else None, "ready")


def test_a_restart_uses_the_index_that_is_there(sample: Stack) -> None:
    before = sample.psql("SELECT index_version, created_at FROM sample_rag.indexes")
    _restart(sample, "sample-app")
    assert _ask(sample)[0] == 200
    assert sample.psql("SELECT index_version, created_at FROM sample_rag.indexes") == before
    count = sample.psql(
        "SELECT count(*), count(DISTINCT vector_dims(embedding)) FROM sample_rag.chunks"
    )
    assert count == "137|1"


def test_the_search_equals_an_exact_calculation(
    sample: Stack, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in sample.settings_env().items():
        monkeypatch.setenv(name, value)
    settings = load_settings(env_file=None)
    provider = StubProvider()
    config = RetrievalConfig.from_settings(settings, provider.identity(provider.embedding_model))
    chunks = [
        chunk
        for document in load_documents()
        for chunk in split_document(document, config.chunk_max_chars, config.chunk_overlap_chars)
    ]
    vectors = provider.embed([chunk.text for chunk in chunks], "document").vectors
    exact = MemoryStore()
    exact.save_index(config, chunks, vectors)
    engine = make_engine(settings)
    store = PgStore(engine)
    try:
        _ask(sample)
        store.save_index(config, chunks, vectors)  # Already there: a no-op, not an error.
        for question in (QUESTION, "alerting rules", "数据", "relabel_config"):
            vector = provider.embed([question], "query").vectors[0]
            mine = store.search(config.index_version, vector, 4, -1.0)
            theirs = exact.search(config.index_version, vector, 4, -1.0)
            # pgvector stores 32-bit numbers, so equal scores may differ in the seventh digit.
            assert [p.similarity for p in mine] == pytest.approx(
                [p.similarity for p in theirs], abs=1e-5
            )
        with pytest.raises(StoreUnavailable) as raised:  # Another vector length.
            store.search(config.index_version, (1.0, 0.0), 4, 0.0)
        assert "1.0" not in str(raised.value)
    finally:
        engine.dispose()


# ----- the application does not need the platform (D13)


def test_the_collector_is_down(sample: Stack) -> None:
    sample.compose("stop", "--timeout", "5", "otel-collector")
    try:
        started = time.monotonic()
        status, body = _ask(sample)
        assert status == 200
        assert time.monotonic() - started < 5
        assert len(_rows(sample, body["request_id"])) == 3
    finally:
        sample.up("otel-collector")
    # Later spans arrive again.
    assert _trace(sample, _ask(sample)[1]["trace_id"])


def test_redis_is_down_then_restarts(sample: Stack) -> None:
    sample.compose("stop", "--timeout", "10", "redis")
    try:
        status, _ = _ask(sample)
        assert status == 200
        degraded = _until(
            lambda: r if (r := _ready(sample))["state"] == "degraded" else None, "degraded"
        )
        assert degraded["events"]["failed"] >= 3
    finally:
        sample.up("redis")
    sample.wait_for("/readyz", "ready")
    status, body = _ask(sample)
    assert status == 200
    assert len(_rows(sample, body["request_id"])) == 3


# ----- content (P3-6)


def test_captured_content_is_redacted_everywhere_and_never_traced(sample: Stack) -> None:
    question = f"{CANARY} write to someone@example.org with {SECRET}. {QUESTION}"
    status, body = _ask(sample, question)
    assert status == 200
    rows = _rows(sample, body["request_id"])
    content = rows["request"]["content"]
    assert content["input_text"].startswith(
        f"{CANARY} write to [REDACTED:email] with [REDACTED:api_key]"
    )
    assert content["output_text"] == body["answer"]
    assert len(content["retrieved_passages"]) == 4
    assert rows["retrieval"]["content"] is rows["model_invocation"]["content"] is None
    trace = json.dumps(_trace(sample, body["trace_id"]))
    assert CANARY not in trace
    assert body["answer"][:40] not in trace
    logs = _logs(sample)
    assert body["request_id"] in logs or "sample_started" in logs  # The logs were really read.
    stored = sample.psql(
        "SELECT coalesce(string_agg(o::text, ' '), '') FROM request_observations o"
    )
    assert CANARY in stored
    for text in (logs, trace, stored):
        assert SECRET not in text
        assert "someone@example.org" not in text
    assert CANARY not in logs


def test_old_content_is_cleared_and_the_row_stays(sample: Stack) -> None:
    old, new = (_ask(sample)[1]["request_id"] for _ in range(2))
    before = _rows(sample, old)["request"]
    assert before["content"] is not None
    _rows(sample, new)
    sample.psql(
        "UPDATE request_observations SET received_at = received_at - interval '31 days'"  # noqa: S608
        f" WHERE request_id = '{old}'"
    )
    _restart(sample, "worker")  # It clears at start, then hourly.

    def cleared() -> dict[str, Any] | None:
        row = _rows(sample, old)["request"]
        return row if row["content"] is None else None

    after = _until(cleared, "cleared content")
    changed = {name for name in before if before[name] != after[name]}
    assert changed == {"content", "received_at"}
    assert _rows(sample, new)["request"]["content"] is not None


def test_capture_for_another_project_leaves_this_one_off(sample: Stack) -> None:
    """The same containers with another allowlist: no text is stored, queued, traced or logged."""
    sample.capture = ("another-project",)
    sample.up("api", "worker", "sample-app")
    word = "okapi-9023"
    status, body = _ask(sample, f"{word} {QUESTION}")
    assert status == 200
    rows = _rows(sample, body["request_id"])
    assert all(row["content"] is None for row in rows.values())
    assert rows["request"]["citations"]
    assert word not in json.dumps(rows) + json.dumps(_trace(sample, body["trace_id"]))
    assert word not in _logs(sample)
    keys = StreamKeys.from_prefix("driftwatch:v1")
    for key in (keys.events, keys.dead):
        assert word not in sample.redis_cli("XRANGE", key, "-", "+")


def test_no_unfinished_or_dead_entries_are_left(sample: Stack) -> None:
    keys = StreamKeys.from_prefix("driftwatch:v1")
    assert _until(lambda: sample.redis_cli("XLEN", keys.events) == "0" or None, "an empty stream")
    assert sample.redis_cli("XLEN", keys.dead) == "0"
