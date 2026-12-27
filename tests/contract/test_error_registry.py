import json
from http import HTTPStatus
from importlib.resources import files

import pytest
from driftwatch_core.errors import ErrorCode, ErrorDefinition, error_registry
from pydantic import ValidationError

# The approved list (ADR-0017 G2): code -> (surface, HTTP status, retryable, status, first phase).
APPROVED: dict[str, tuple[str, int | None, bool, str, int]] = {
    "malformed_json": ("api", 400, False, "active", 1),
    "unsupported_schema_version": ("api", 422, False, "active", 1),
    "missing_field": ("api", 422, False, "active", 1),
    "invalid_type": ("api", 422, False, "active", 1),
    "invalid_value": ("api", 422, False, "active", 1),
    "unknown_field": ("api", 422, False, "active", 1),
    "conditional_field_violation": ("api", 422, False, "active", 1),
    "attributes_limit_exceeded": ("api", 422, False, "active", 1),
    "content_capture_disabled": ("api", 422, False, "active", 1),
    "payload_too_large": ("api", 413, False, "active", 2),
    "batch_too_large": ("api", 413, False, "active", 2),
    "rate_limited": ("api", 429, True, "active", 2),
    "unauthorized": ("api", 401, False, "active", 2),
    "queue_unavailable": ("api", 503, True, "active", 2),
    "backpressure": ("api", 503, True, "active", 2),
    "persistence_constraint_violation": ("dead_letter", None, False, "active", 2),
    "retries_exhausted": ("dead_letter", None, False, "active", 2),
    # ADR-0021 D1: the names that the query API of Phase 4 already returned.
    "not_found": ("api", 404, False, "active", 4),
    "database_unavailable": ("api", 503, True, "active", 4),
    "query_timeout": ("api", 503, True, "active", 4),
    "query_busy": ("api", 503, True, "active", 4),
}


def test_registry_is_exactly_the_approved_list() -> None:
    actual = {
        code.value: (e.surface, e.http_status, e.retryable, e.status, e.first_phase)
        for code, e in error_registry().items()
    }
    assert actual == APPROVED


def test_codes_are_unique_and_all_have_a_name() -> None:
    source = files("driftwatch_core").joinpath("contracts/errors/v2.json")
    document = json.loads(source.read_text(encoding="utf-8"))
    codes = [entry["code"] for entry in document["codes"]]
    assert document["version"] == 2
    assert len(codes) == len(set(codes))
    assert codes == [code.value for code in ErrorCode]


def test_no_released_code_was_renamed_or_given_another_meaning() -> None:
    folder = files("driftwatch_core").joinpath("contracts/errors")
    old, new = (
        {e["code"]: e for e in json.loads(folder.joinpath(name).read_text("utf-8"))["codes"]}
        for name in ("v1.json", "v2.json")
    )
    for code, entry in old.items():
        # Only the note that something produces the code has moved, from reserved to active.
        assert new[code] == entry | {"status": "active"}
    assert set(new) - set(old) == {
        "not_found",
        "database_unavailable",
        "query_timeout",
        "query_busy",
    }


def test_http_status_is_null_only_for_dead_letter_codes() -> None:
    for entry in error_registry().values():
        assert (entry.http_status is None) == (entry.surface == "dead_letter")
        assert entry.http_status is None or HTTPStatus(entry.http_status) >= 400


@pytest.mark.parametrize(("surface", "http_status"), [("api", None), ("dead_letter", 500)])
def test_surface_and_http_status_cannot_disagree(surface: str, http_status: int | None) -> None:
    entry = error_registry()[ErrorCode.INVALID_TYPE].model_dump()
    with pytest.raises(ValidationError):
        ErrorDefinition.model_validate(entry | {"surface": surface, "http_status": http_status})


@pytest.mark.parametrize("field", list(ErrorDefinition.model_fields))
def test_every_field_is_required(field: str) -> None:
    entry = error_registry()[ErrorCode.INVALID_TYPE].model_dump()
    del entry[field]
    with pytest.raises(ValidationError):
        ErrorDefinition.model_validate(entry)
