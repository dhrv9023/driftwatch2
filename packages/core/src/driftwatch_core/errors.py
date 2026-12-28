"""The stable error-code registry (gate P1-6, ADR-0017 G2, ADR-0021 D1).

``contracts/errors/v2.json`` is the source of truth. ``ErrorCode`` gives the codes static names;
a test keeps the two identical. Version 1 is released: it stays in the package, unchanged.
"""

import json
from enum import StrEnum
from functools import cache
from importlib.resources import files
from types import MappingProxyType
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ErrorCode(StrEnum):
    MALFORMED_JSON = "malformed_json"
    UNSUPPORTED_SCHEMA_VERSION = "unsupported_schema_version"
    MISSING_FIELD = "missing_field"
    INVALID_TYPE = "invalid_type"
    INVALID_VALUE = "invalid_value"
    UNKNOWN_FIELD = "unknown_field"
    CONDITIONAL_FIELD_VIOLATION = "conditional_field_violation"
    ATTRIBUTES_LIMIT_EXCEEDED = "attributes_limit_exceeded"
    CONTENT_CAPTURE_DISABLED = "content_capture_disabled"
    PAYLOAD_TOO_LARGE = "payload_too_large"
    BATCH_TOO_LARGE = "batch_too_large"
    RATE_LIMITED = "rate_limited"
    UNAUTHORIZED = "unauthorized"
    QUEUE_UNAVAILABLE = "queue_unavailable"
    BACKPRESSURE = "backpressure"
    PERSISTENCE_CONSTRAINT_VIOLATION = "persistence_constraint_violation"
    RETRIES_EXHAUSTED = "retries_exhausted"
    NOT_FOUND = "not_found"
    DATABASE_UNAVAILABLE = "database_unavailable"
    QUERY_TIMEOUT = "query_timeout"
    QUERY_BUSY = "query_busy"


class ErrorDefinition(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    code: Annotated[str, Field(pattern=r"^[a-z][a-z_]*$")]
    surface: Literal["api", "dead_letter"]
    http_status: Annotated[int, Field(ge=400, le=599)] | None
    retryable: bool
    status: Literal["active", "reserved"]
    first_phase: Annotated[int, Field(ge=1)]
    description: Annotated[str, Field(min_length=1)]

    @model_validator(mode="after")
    def _http_status_matches_surface(self) -> Self:
        if (self.http_status is None) != (self.surface == "dead_letter"):
            raise ValueError("http_status is null if and only if surface is dead_letter")
        return self


@cache
def error_registry() -> MappingProxyType[ErrorCode, ErrorDefinition]:
    """Return every error code with its definition."""
    source = files("driftwatch_core").joinpath("contracts", "errors", "v2.json")
    definitions = [
        ErrorDefinition.model_validate(entry)
        for entry in json.loads(source.read_text(encoding="utf-8"))["codes"]
    ]
    registry = {ErrorCode(definition.code): definition for definition in definitions}
    if len(registry) != len(definitions):
        raise ValueError("duplicate code in the error registry")
    return MappingProxyType(registry)
