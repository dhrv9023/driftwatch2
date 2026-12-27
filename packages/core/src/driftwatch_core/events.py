"""Typed, read-only views of payloads that ``driftwatch_core.validation`` has already accepted.

The JSON Schema is the source of truth: string and number limits are read from its ``$defs``, and
a parity test runs every shared fixture through both. Duplicate keys, encoding, non-finite numbers,
the accepted versions and the capture allowlist are checked only by the validator.
"""

import re
from datetime import datetime
from typing import Annotated, Any, Final, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    model_validator,
)

from driftwatch_core.validation import (
    CURRENT_SCHEMA_VERSION,
    has_tag_characters,
    load_event_schema,
    parse_utc_timestamp,
)

_DEFS: Final[dict[str, dict[str, Any]]] = load_event_schema(CURRENT_SCHEMA_VERSION)["$defs"]
_DEFS_1_1: Final[dict[str, dict[str, Any]]] = load_event_schema("1.1")["$defs"]


def _string(definition: dict[str, Any]) -> Any:
    return Field(
        pattern=definition.get("pattern"),
        min_length=definition.get("minLength"),
        max_length=definition.get("maxLength"),
    )


def _not_null(value: object) -> object:
    if value is None:
        raise ValueError("null is not allowed; omit the field instead")
    return value


def _not_all_zeros(value: object) -> object:
    if isinstance(value, str) and value and not value.strip("0"):
        raise ValueError("an all-zero identifier is not valid")
    return value


def _no_tag_characters(value: str) -> str:
    if has_tag_characters(value):
        raise ValueError("tag characters are not allowed")
    return value


def _timestamp(value: object) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(_DEFS["utc_timestamp"]["pattern"], value):
        raise ValueError("not a UTC timestamp in the contract's form")
    return parse_utc_timestamp(value)


def _integral(value: object) -> object:
    """JSON Schema counts 1.0 as an integer; strict Pydantic does not."""
    return int(value) if isinstance(value, float) and value.is_integer() else value


EventId = Annotated[str, _string(_DEFS["event_id"])]
Identifier = Annotated[str, _string(_DEFS["identifier"])]
Operation = Annotated[str, _string(_DEFS["operation"])]
TraceId = Annotated[str, _string(_DEFS["trace_id"]), BeforeValidator(_not_all_zeros)]
SpanId = Annotated[str, _string(_DEFS["span_id"]), BeforeValidator(_not_all_zeros)]
Name = Annotated[str, _string(_DEFS["nullable_name"])]
SourceId = Annotated[str, _string(_DEFS["source_id"]), AfterValidator(_no_tag_characters)]
UtcTimestamp = Annotated[datetime, BeforeValidator(_timestamp)]
TokenCount = Annotated[int, Field(ge=_DEFS["token_count"]["minimum"]), BeforeValidator(_integral)]
MoneyAmount = Annotated[str, _string(_DEFS_1_1["money_amount"])]
Currency = Annotated[str, _string(_DEFS_1_1["currency"])]

AttributeKey = Annotated[str, _string(_DEFS["attributes"]["propertyNames"])]
AttributeText = Annotated[str, _string(_DEFS["attributes"]["additionalProperties"])]
Attributes = Annotated[
    dict[AttributeKey, bool | int | float | AttributeText],
    Field(max_length=_DEFS["attributes"]["maxProperties"]),
]

EventType = Literal["request", "retrieval", "model_invocation", "tool_call", "evaluation"]
Environment = Literal["development", "test", "production"]
Status = Literal["success", "error", "timeout", "cancelled"]
ErrorType = Literal[
    "timeout", "unavailable", "model_not_installed", "invalid_request", "internal", "other"
]

# The field may be omitted, but an explicit null is rejected.
_OMITTABLE: Final = BeforeValidator(_not_null)


class _View(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        protected_namespaces=(),
    )


class Project(_View):
    project_id: Identifier


class ModelReference(_View):
    """ADR-0010 identity: provider, tag (``model_id``) and digest (``model_version``)."""

    provider_name: Name | None = None
    model_id: Name | None = None
    model_version: Name | None = None


class PromptReference(_View):
    prompt_id: Name | None = None
    prompt_version: Name | None = None


class Passage(_View):
    source_id: SourceId
    text: str


class Citation(_View):
    source_id: SourceId


_Citations = Annotated[
    list[Citation],
    Field(max_length=_DEFS["content"]["properties"]["citations"]["maxItems"]),
]


class Content(_View):
    input_text: str | None = None
    output_text: str | None = None
    retrieved_passages: list[Passage] | None = None
    documents: list[Passage] | None = None
    citations: Annotated[_Citations | None, _OMITTABLE] = None


class _EventFields(_View):
    """What every accepted version of the event has."""

    event_id: EventId
    event_type: EventType
    occurred_at: UtcTimestamp
    project_id: Identifier
    request_id: Identifier
    environment: Environment
    operation: Operation
    status: Status
    error_type: Annotated[ErrorType | None, _OMITTABLE] = None
    trace_id: Annotated[TraceId | None, _OMITTABLE] = None
    span_id: Annotated[SpanId | None, _OMITTABLE] = None
    parent_span_id: SpanId | None = None
    provider_name: Name | None = None
    model_id: Name | None = None
    model_version: Name | None = None
    prompt_id: Name | None = None
    prompt_version: Name | None = None
    retrieval_config_version: Name | None = None
    duration_ms: Annotated[float, Field(ge=0)] | None = None
    input_tokens: TokenCount | None = None
    output_tokens: TokenCount | None = None
    total_tokens: TokenCount | None = None
    attributes: Annotated[Attributes | None, _OMITTABLE] = None
    content: Annotated[Content | None, _OMITTABLE] = None

    @model_validator(mode="after")
    def _conditional_fields(self) -> Self:
        if self.status in {"error", "timeout"} and self.error_type is None:
            raise ValueError("error_type is required for this status")
        if self.status == "success" and self.error_type is not None:
            raise ValueError("error_type is not allowed for this status")
        if self.span_id is not None and self.trace_id is None:
            raise ValueError("span_id requires trace_id")
        if self.parent_span_id is not None and self.span_id is None:
            raise ValueError("parent_span_id requires span_id")
        return self

    @property
    def project(self) -> Project:
        return Project(project_id=self.project_id)

    @property
    def model(self) -> ModelReference:
        return ModelReference(
            provider_name=self.provider_name,
            model_id=self.model_id,
            model_version=self.model_version,
        )

    @property
    def prompt(self) -> PromptReference:
        return PromptReference(prompt_id=self.prompt_id, prompt_version=self.prompt_version)


class TelemetryEvent(_EventFields):
    """An event of contract 1.0."""

    schema_version: Literal["1.0"]


class TelemetryEventV11(_EventFields):
    """An event of contract 1.1. An estimate never stands beside a measured count of its kind."""

    schema_version: Literal["1.1"]
    estimated_input_tokens: TokenCount | None = None
    estimated_output_tokens: TokenCount | None = None
    estimated_total_tokens: TokenCount | None = None
    billed_cost_amount: Annotated[MoneyAmount | None, _OMITTABLE] = None
    billed_cost_currency: Annotated[Currency | None, _OMITTABLE] = None

    @model_validator(mode="after")
    def _added_rules(self) -> Self:
        for kind in ("input", "output", "total"):
            estimate = f"estimated_{kind}_tokens"
            if getattr(self, f"{kind}_tokens") is not None and estimate in self.model_fields_set:
                raise ValueError("an estimate is not allowed beside a measured count")
        if (self.billed_cost_amount is None) != (self.billed_cost_currency is None):
            raise ValueError("a billed cost needs both its amount and its currency")
        return self
