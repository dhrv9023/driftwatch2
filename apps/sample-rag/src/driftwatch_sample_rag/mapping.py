"""From OpenTelemetry attribute names to DriftWatch event fields (gate P3-9, ADR-0019 D11, D12).

This is the only module that knows the names of the GenAI semantic conventions. They still have
the status "Development", so they are pinned: open-telemetry/semantic-conventions-genai v0.1.0.
A contract test compares the names below with those of that release.
"""

from collections.abc import Mapping
from typing import Any, Final

CONVENTIONS_VERSION: Final = "0.1.0"
CONVENTIONS_COMMIT: Final = "d0e74ba6c48bcc4ded473b1828a8212f06b23753"

OPERATION: Final = "gen_ai.operation.name"
PROVIDER: Final = "gen_ai.provider.name"
REQUEST_MODEL: Final = "gen_ai.request.model"
MAX_TOKENS: Final = "gen_ai.request.max_tokens"
FINISH_REASONS: Final = "gen_ai.response.finish_reasons"
INPUT_TOKENS: Final = "gen_ai.usage.input_tokens"
OUTPUT_TOKENS: Final = "gen_ai.usage.output_tokens"
OUTPUT_TYPE: Final = "gen_ai.output.type"
PROMPT_NAME: Final = "gen_ai.prompt.name"
PROMPT_VERSION: Final = "gen_ai.prompt.version"
DIMENSIONS: Final = "gen_ai.embeddings.dimension.count"
TOP_K: Final = "gen_ai.retrieval.top_k"
GENAI_NAMES: Final = frozenset(
    {
        OPERATION,
        PROVIDER,
        REQUEST_MODEL,
        MAX_TOKENS,
        FINISH_REASONS,
        INPUT_TOKENS,
        OUTPUT_TOKENS,
        OUTPUT_TYPE,
        PROMPT_NAME,
        PROMPT_VERSION,
        DIMENSIONS,
        TOP_K,
    }
)
# From the general conventions, all stable.
ERROR_TYPE: Final = "error.type"
HTTP_METHOD: Final = "http.request.method"
HTTP_ROUTE: Final = "http.route"
HTTP_STATUS: Final = "http.response.status_code"
# Our own names, for what the conventions do not cover.
REQUEST_ID: Final = "driftwatch.request_id"
MODEL_DIGEST: Final = "driftwatch.model.digest"
RETRIEVAL_CONFIG: Final = "driftwatch.retrieval.config_version"
PASSAGES: Final = "driftwatch.retrieval.passages_returned"
BEST_SIMILARITY: Final = "driftwatch.retrieval.best_similarity"
UNKNOWN_CITATIONS: Final = "driftwatch.answer.unknown_citations"
OWN_NAMES: Final = frozenset(
    {
        REQUEST_ID,
        MODEL_DIGEST,
        RETRIEVAL_CONFIG,
        PASSAGES,
        BEST_SIMILARITY,
        UNKNOWN_CITATIONS,
    }
)
ALLOWED: Final = GENAI_NAMES | OWN_NAMES | {ERROR_TYPE, HTTP_METHOD, HTTP_ROUTE, HTTP_STATUS}

# Attribute name to contract field.
_FIELDS: Final = {
    PROVIDER: "provider_name",
    REQUEST_MODEL: "model_id",
    MODEL_DIGEST: "model_version",
    PROMPT_NAME: "prompt_id",
    PROMPT_VERSION: "prompt_version",
    RETRIEVAL_CONFIG: "retrieval_config_version",
    INPUT_TOKENS: "input_tokens",
    OUTPUT_TOKENS: "output_tokens",
    ERROR_TYPE: "error_type",
}
# Attribute name to a key of the event's free ``attributes``: contract 1.0 has no field for these.
_ATTRIBUTES: Final = {
    TOP_K: "top_k",
    PASSAGES: "passages_returned",
    BEST_SIMILARITY: "best_similarity",
    UNKNOWN_CITATIONS: "unknown_citations",
}


def event_fields(attributes: Mapping[str, Any]) -> dict[str, Any]:
    """Contract fields for one finished span. What is not known is left out, never set to zero."""
    fields = {field: attributes[name] for name, field in _FIELDS.items() if name in attributes}
    error = fields.get("error_type")
    if error is not None:
        fields["status"] = "timeout" if error == "timeout" else "error"
    if "input_tokens" in fields and "output_tokens" in fields:
        fields["total_tokens"] = fields["input_tokens"] + fields["output_tokens"]
    extra = {key: attributes[name] for name, key in _ATTRIBUTES.items() if name in attributes}
    reasons = attributes.get(FINISH_REASONS)
    if reasons:
        extra["finish_reason"] = str(reasons[0])[:256]
    if extra:
        fields["attributes"] = extra
    return fields
