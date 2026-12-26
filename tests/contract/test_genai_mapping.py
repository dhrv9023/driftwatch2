"""The OpenTelemetry mapping against the pinned conventions and contract 1.0 (P3-3, P3-9)."""

import json
import re
import tomllib
from pathlib import Path
from typing import Any, get_args

import pytest
from driftwatch_core.events import ErrorType
from driftwatch_core.validation import validate_json_text
from driftwatch_sample_rag import mapping
from driftwatch_sdk import build_event

ROOT = Path(__file__).parents[2]
PINNED = json.loads(
    (Path(__file__).parent / "fixtures" / "genai_attributes_v0.1.0.json").read_text("utf-8")
)
CHAT: dict[str, Any] = {
    mapping.OPERATION: "chat",
    mapping.PROVIDER: "ollama",
    mapping.REQUEST_MODEL: "granite4:3b",
    mapping.MODEL_DIGEST: "8" * 64,
    mapping.PROMPT_NAME: "sample-rag-answer",
    mapping.PROMPT_VERSION: "1",
    mapping.INPUT_TOKENS: 900,
    mapping.OUTPUT_TOKENS: 40,
    mapping.FINISH_REASONS: ("stop",),
}


def test_every_genai_name_exists_in_the_pinned_release() -> None:
    assert (PINNED["release"], PINNED["commit"]) == (
        f"v{mapping.CONVENTIONS_VERSION}",
        mapping.CONVENTIONS_COMMIT,
    )
    assert set(PINNED["attributes"]) >= mapping.GENAI_NAMES


def test_no_allowed_name_can_carry_content() -> None:
    """The conventions' opt-in content attributes are not in the mapping (P3-6)."""
    content = {
        "gen_ai.input.messages",
        "gen_ai.output.messages",
        "gen_ai.system_instructions",
        "gen_ai.retrieval.query.text",
        "gen_ai.retrieval.documents",
    }
    assert content <= set(PINNED["attributes"])  # The names are current, so the check means it.
    assert not content & mapping.ALLOWED


def test_the_collector_passes_exactly_what_the_application_may_send() -> None:
    text = (ROOT / "infra" / "otel-collector.yaml").read_text("utf-8")
    found = re.search(r'span\.attributes, "([^"]+)"', text)
    assert found is not None
    allowed = re.compile(found.group(1).replace("\\\\", "\\"))
    assert all(allowed.search(name) for name in mapping.ALLOWED)
    others = set(PINNED["attributes"]) - mapping.GENAI_NAMES
    passed = {name for name in others if allowed.search(name)}
    # Plain settings and names, none of which is text from a user or a model.
    assert passed <= {
        "gen_ai.request.temperature",
        "gen_ai.request.seed",
        "gen_ai.response.model",
    }
    assert not allowed.search("exception.message")


def test_the_collector_removes_texts_that_could_quote_content() -> None:
    """Phase 3 audit F6: without these lines a status or exception text would reach Jaeger."""
    text = (ROOT / "infra" / "otel-collector.yaml").read_text("utf-8")
    lines = [line.strip() for line in text.splitlines()]
    assert '- set(span.status.message, "")' in lines
    assert '- keep_matching_keys(spanevent.attributes, "^exception\\\\.type$")' in lines
    assert "error_mode: propagate" in lines  # A failing statement must not let a span pass.
    pipeline = text[text.index("pipelines:") :]
    assert "processors: [memory_limiter, transform, batch]" in pipeline
    assert pipeline.count("receivers:") == 1  # No second way around the filter.


def test_the_versions_are_locked() -> None:
    lock = tomllib.loads((ROOT / "uv.lock").read_text("utf-8"))
    versions = {p["name"]: p["version"] for p in lock["package"]}
    assert versions["opentelemetry-api"] == versions["opentelemetry-sdk"] == "1.46.2"
    assert versions["opentelemetry-exporter-otlp-json-http"] == "0.67b2"


def test_a_model_call_maps_to_the_contract_fields() -> None:
    assert mapping.event_fields(CHAT) == {
        "provider_name": "ollama",
        "model_id": "granite4:3b",
        "model_version": "8" * 64,
        "prompt_id": "sample-rag-answer",
        "prompt_version": "1",
        "input_tokens": 900,
        "output_tokens": 40,
        "total_tokens": 940,
        "attributes": {"finish_reason": "stop"},
    }


def test_a_retrieval_maps_its_settings_to_attributes() -> None:
    fields = mapping.event_fields(
        {
            mapping.TOP_K: 4,
            mapping.PASSAGES: 3,
            mapping.BEST_SIMILARITY: 0.81,
            mapping.RETRIEVAL_CONFIG: "rc1-0",
        }
    )
    assert fields == {
        "retrieval_config_version": "rc1-0",
        "attributes": {"top_k": 4, "passages_returned": 3, "best_similarity": 0.81},
    }


@pytest.mark.parametrize("missing", [mapping.INPUT_TOKENS, mapping.OUTPUT_TOKENS])
def test_an_unknown_count_stays_unknown(missing: str) -> None:
    fields = mapping.event_fields({k: v for k, v in CHAT.items() if k != missing})
    assert "total_tokens" not in fields
    assert len({"input_tokens", "output_tokens"} & set(fields)) == 1


@pytest.mark.parametrize("kind", get_args(ErrorType))
def test_every_error_kind_gives_a_valid_error_event(kind: str) -> None:
    fields = mapping.event_fields(CHAT | {mapping.ERROR_TYPE: kind})
    assert fields["error_type"] == kind
    assert fields["status"] == ("timeout" if kind == "timeout" else "error")
    text = build_event(
        project_id="sample-rag",
        request_id="req-1",
        operation="rag.generate",
        event_type="model_invocation",
        trace_id="a" * 32,
        span_id="b" * 16,
        **fields,
    )
    assert validate_json_text(text).valid
