"""The whole sample profile with the stub provider (gates P3-1 to P3-9). Evidence kind: stub.

Question -> sample application -> API -> Redis -> worker -> PostgreSQL, and in parallel
sample application -> Collector -> Jaeger. Everything runs in containers.
"""

import json
import time
from collections.abc import Iterator
from typing import Any

import pytest
from driftwatch_core.settings import load_settings
from driftwatch_ingest.keys import StreamKeys
from driftwatch_providers import StubProvider
from driftwatch_sample_rag.chunking import split_document
from driftwatch_sample_rag.config import RetrievalConfig
from driftwatch_sample_rag.corpus import load_documents
from driftwatch_sample_rag.store import PgStore, StoreUnavailable, make_engine
from sample_client import (
    QUESTION,
    SAMPLE_SERVICES,
    SPANS,
    ask,
    read_logs,
    ready,
    restart,
    rows_of,
    tags_of,
    trace_of,
    until,
)
from sample_support import MemoryStore
from stack import PROJECT_ID, Stack

pytestmark = pytest.mark.integration

CANARY = "quagga-4417"
SECRET = "ghp_" + "Zx9Q" * 8  # Made up; only its shape is that of a token.


@pytest.fixture(scope="module")
def sample() -> Iterator[Stack]:
    with Stack(services=SAMPLE_SERVICES, capture=(PROJECT_ID,)) as running:
        yield running


# ----- one request, from question to rows and trace


def test_the_trace_and_the_rows_describe_the_same_request(sample: Stack) -> None:
    status, body = ask(sample)
    assert status == 200, body
    assert body["citations"]
    rows = rows_of(sample, body["request_id"])
    spans = {span["operationName"]: span for span in trace_of(sample, body["trace_id"])}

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
        row, tags = rows[event_type], tags_of(spans[name])
        assert row["span_id"] == spans[name]["spanID"]
        assert row["trace_id"] == body["trace_id"]
        assert tags["driftwatch.request_id"] == row["request_id"] == body["request_id"]
        assert row["project_id"] == PROJECT_ID
        assert row["status"] == "success"
        # Jaeger has whole microseconds, the row has milliseconds with three decimals.
        assert float(row["duration_ms"]) == pytest.approx(spans[name]["duration"] / 1000, abs=0.002)
    chat, call = tags_of(spans["chat stub-chat"]), rows["model_invocation"]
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
    assert ask(sample)[0] == 200
    sample.compose("stop", "--timeout", "10", "postgres")
    try:
        status, body = ask(sample)
        assert (status, body["error"]) == (503, "store_unavailable")
    finally:
        sample.up("postgres")
    rows = rows_of(sample, body["request_id"], expected=2)
    assert set(rows) == {"request", "retrieval"}
    for row in rows.values():
        assert (row["status"], row["error_type"]) == ("error", "unavailable")
    spans = trace_of(sample, body["trace_id"], spans=3)
    assert {tags_of(s)["error.type"] for s in spans if "error.type" in tags_of(s)} == {
        "unavailable"
    }
    assert until(lambda: ask(sample) if ready(sample)["state"] == "ready" else None, "ready")


def test_a_restart_uses_the_index_that_is_there(sample: Stack) -> None:
    before = sample.psql("SELECT index_version, created_at FROM sample_rag.indexes")
    restart(sample, "sample-app")
    assert ask(sample)[0] == 200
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
        ask(sample)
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
        status, body = ask(sample)
        assert status == 200, body
        assert time.monotonic() - started < 5
        assert len(rows_of(sample, body["request_id"])) == 3
    finally:
        sample.up("otel-collector")
    # Later spans arrive again.
    assert trace_of(sample, ask(sample)[1]["trace_id"])


def test_redis_is_down_then_restarts(sample: Stack) -> None:
    sample.compose("stop", "--timeout", "10", "redis")
    try:
        status, body = ask(sample)
        assert status == 200, body
        degraded = until(
            lambda: r if (r := ready(sample))["state"] == "degraded" else None, "degraded"
        )
        assert degraded["events"]["failed"] >= 3
    finally:
        sample.up("redis")
    sample.wait_for("/readyz", "ready")
    status, body = ask(sample)
    assert status == 200, body
    assert len(rows_of(sample, body["request_id"])) == 3


# ----- content (P3-6)


def test_captured_content_is_redacted_everywhere_and_never_traced(sample: Stack) -> None:
    question = f"{CANARY} write to someone@example.org with {SECRET}. {QUESTION}"
    status, body = ask(sample, question)
    assert status == 200, body
    rows = rows_of(sample, body["request_id"])
    content = rows["request"]["content"]
    assert content["input_text"].startswith(
        f"{CANARY} write to [REDACTED:email] with [REDACTED:api_key]"
    )
    assert content["output_text"] == body["answer"]
    assert len(content["retrieved_passages"]) == 4
    assert rows["retrieval"]["content"] is rows["model_invocation"]["content"] is None
    trace = json.dumps(trace_of(sample, body["trace_id"]))
    assert CANARY not in trace
    assert body["answer"][:40] not in trace
    logs = read_logs(sample)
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
    old, new = (ask(sample)[1]["request_id"] for _ in range(2))
    before = rows_of(sample, old)["request"]
    assert before["content"] is not None
    rows_of(sample, new)
    sample.psql(
        "UPDATE request_observations SET received_at = received_at - interval '31 days'"  # noqa: S608
        f" WHERE request_id = '{old}'"
    )
    restart(sample, "worker")  # It clears at start, then hourly.

    def cleared() -> dict[str, Any] | None:
        row = rows_of(sample, old)["request"]
        return row if row["content"] is None else None

    after = until(cleared, "cleared content")
    changed = {name for name in before if before[name] != after[name]}
    assert changed == {"content", "received_at"}
    assert rows_of(sample, new)["request"]["content"] is not None


def test_capture_for_another_project_leaves_this_one_off(sample: Stack) -> None:
    """The same containers with another allowlist: no text is stored, queued, traced or logged."""
    allowed = sample.capture
    sample.capture = ("another-project",)
    try:
        sample.up("api", "worker", "sample-app")
        word = "okapi-9023"
        status, body = ask(sample, f"{word} {QUESTION}")
        assert status == 200, body
        rows = rows_of(sample, body["request_id"])
        assert all(row["content"] is None for row in rows.values())
        assert rows["request"]["citations"]
        assert word not in json.dumps(rows) + json.dumps(trace_of(sample, body["trace_id"]))
        assert word not in read_logs(sample)
        keys = StreamKeys.from_prefix("driftwatch:v1")
        for key in (keys.events, keys.dead):
            assert word not in sample.redis_cli("XRANGE", key, "-", "+")
    finally:  # The tests share the stack, and their order is not fixed.
        sample.capture = allowed
        sample.up("api", "worker", "sample-app")


def test_no_unfinished_or_dead_entries_are_left(sample: Stack) -> None:
    keys = StreamKeys.from_prefix("driftwatch:v1")
    assert until(lambda: sample.redis_cli("XLEN", keys.events) == "0" or None, "an empty stream")
    assert sample.redis_cli("XLEN", keys.dead) == "0"


def test_content_over_the_event_limit_is_left_out_and_the_event_is_stored(sample: Stack) -> None:
    """ADR-0020 B11 in running containers: the observation is kept, none of its text is."""
    sample.extra["DW_MAX_EVENT_BYTES"] = "2048"
    try:
        sample.up("api", "worker", "sample-app")
        word = "tapir-3391"
        status, body = ask(sample, f"{word} {QUESTION}")
        assert status == 200, body
        row = rows_of(sample, body["request_id"])["request"]
        assert row["content"] is None
        assert row["attributes"]["content_omitted"] is True
        assert row["citations"]
        assert "content_omitted" in read_logs(sample)
        assert word not in json.dumps(row) + read_logs(sample)
    finally:
        del sample.extra["DW_MAX_EVENT_BYTES"]
        sample.up("api", "worker", "sample-app")
