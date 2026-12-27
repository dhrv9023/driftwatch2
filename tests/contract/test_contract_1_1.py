"""Contract 1.1 beside contract 1.0 (ADR-0021 D3 to D6): what is new, and that nothing else moved.

Every fixture of 1.0 also runs as a 1.1 event, through the schema and the typed view.
"""

import json
import subprocess
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest
from driftwatch_core import events
from driftwatch_core.errors import ErrorCode
from driftwatch_core.validation import (
    ACCEPTED_SCHEMA_VERSIONS,
    CURRENT_SCHEMA_VERSION,
    ValidationIssue,
    load_event_schema,
    validate_json_text,
    validate_object,
)
from jsonschema import Draft202012Validator
from pydantic import BaseModel, ValidationError

type Case = dict[str, Any]

FIXTURES = Path(__file__).parent / "fixtures"
OLD, NEW = load_event_schema("1.0"), load_event_schema("1.1")
ADDED = {
    "estimated_input_tokens",
    "estimated_output_tokens",
    "estimated_total_tokens",
    "billed_cost_amount",
    "billed_cost_currency",
}
# SHA-256 with LF line endings, equal to the files at the tag phase-4-complete.
RELEASED = {
    "events/1.0/event.schema.json": (
        "f65822faf2dbb4abb9adf7c9895dcdf057701ca35851090c7e9b06c1bef5727a"
    ),
    "errors/v1.json": "43a4bb7fe4afe46ddf076c1ca669cc709dea1eb848e6e811d689996ceefe5d9a",
    "events/1.1/event.schema.json": (
        "d4f2b85e59e647fd77a0b040ef1fc66e2ced687c65fe39bb1c7d66d18667456d"
    ),
    "errors/v2.json": "18461c8b2ce9f656f46db643ba8b1d04cd989282375507ca6e3f6580743beaf8",
}
TAGS = {  # The tag that released a file. Until it exists, the pinned hash decides.
    "events/1.0/event.schema.json": "phase-4-complete",
    "errors/v1.json": "phase-4-complete",
    "events/1.1/event.schema.json": "phase-5-complete",
    "errors/v2.json": "phase-5-complete",
}


def _load(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


BASE: Case = _load("base_event.json")
OLD_CASES: list[Case] = [
    case
    for case in _load("valid.json") + _load("invalid.json")
    if "schema_version" not in case.get("set", {})
    and "schema_version" not in case.get("remove", [])
]
NEW_CASES: list[Case] = [*_load("event_1_1.json")["valid"], *_load("event_1_1.json")["invalid"]]


def _event(case: Case, version: str) -> Case:
    changed = BASE | {"schema_version": version} | case.get("set", {})
    event = {k: v for k, v in changed.items() if k not in case.get("remove", [])}
    if "citations" in case:
        event["content"] = {
            "citations": [{"source_id": f"doc-{number}"} for number in range(case["citations"])]
        }
    return event


def _expected(case: Case) -> set[ValidationIssue]:
    return {
        ValidationIssue(ErrorCode(error["code"]), error["path"], error["keyword"])
        for error in case.get("errors", [])
    }


def _accepts(model: type[BaseModel], payload: object) -> bool:
    try:
        model.model_validate(payload)
    except ValidationError:
        return False
    return True


@pytest.mark.parametrize("name", RELEASED)
def test_released_files_are_unchanged(name: str) -> None:
    content = files("driftwatch_core").joinpath("contracts", *name.split("/")).read_bytes()
    assert sha256(content.replace(b"\r\n", b"\n")).hexdigest() == RELEASED[name]


def test_the_released_files_are_those_of_the_tag() -> None:
    """Skipped nowhere: without the tag, as in a shallow clone, the pinned hashes above decide."""
    root = Path(__file__).parents[2]
    for name, digest in RELEASED.items():
        path = f"{TAGS[name]}:packages/core/src/driftwatch_core/contracts/{name}"
        shown = subprocess.run(  # noqa: S603
            ["git", "show", path],  # noqa: S607
            cwd=root,
            capture_output=True,
            check=False,
        )
        if shown.returncode == 0:
            assert sha256(shown.stdout).hexdigest() == digest


def test_the_server_accepts_exactly_these_versions() -> None:
    assert set(ACCEPTED_SCHEMA_VERSIONS) == {"1.0", "1.1"}
    assert CURRENT_SCHEMA_VERSION == "1.0"  # An event without a version is checked as before.
    for version in ("1.2", "1", "1.10", "2.0", "1.1 ", ""):
        errors = validate_object(BASE | {"schema_version": version}).errors
        assert [issue.code for issue in errors] == [ErrorCode.UNSUPPORTED_SCHEMA_VERSION], version


def test_only_optional_fields_were_added() -> None:
    assert set(NEW["properties"]) - set(OLD["properties"]) == ADDED
    assert NEW["required"] == OLD["required"]
    for name, definition in OLD["properties"].items():
        if name != "schema_version":
            assert NEW["properties"][name] == definition, name
    for name, definition in OLD["$defs"].items():
        assert NEW["$defs"][name] == definition, name
    assert set(NEW["$defs"]) - set(OLD["$defs"]) == {"money_amount", "currency"}
    assert NEW["allOf"][: len(OLD["allOf"])] == OLD["allOf"]
    # Every added rule speaks only about an added field, so it cannot tighten a 1.0 event.
    for rule in NEW["allOf"][len(OLD["allOf"]) :]:
        assert set(rule["then"]["not"]["required"]) <= ADDED
    assert OLD["dependentRequired"].items() <= NEW["dependentRequired"].items()
    assert NEW["additionalProperties"] is False


def test_the_new_schema_is_valid_and_offline() -> None:
    Draft202012Validator.check_schema(NEW)
    assert NEW["$id"] == "urn:driftwatch:contracts:events:1.1"
    assert '"$ref": "#/$defs/' in json.dumps(NEW)
    assert '"$ref": "http' not in json.dumps(NEW)


@pytest.mark.parametrize("case", OLD_CASES, ids=lambda case: case["name"])
def test_every_1_0_fixture_gives_the_same_verdict_as_1_1(case: Case) -> None:
    allowlist = frozenset(case.get("capture_allowlist", []))
    for version, view in (("1.0", events.TelemetryEvent), ("1.1", events.TelemetryEventV11)):
        event = _event(case, version)
        result = validate_json_text(json.dumps(event), capture_allowlist=allowlist)
        assert set(result.errors) == _expected(case), version
        assert _accepts(view, event) is result.valid, version


@pytest.mark.parametrize("case", NEW_CASES, ids=lambda case: case["name"])
def test_the_new_fields_in_schema_and_view(case: Case) -> None:
    event = _event(case, "1.1")
    result = validate_json_text(json.dumps(event))
    assert set(result.errors) == _expected(case)
    assert _accepts(events.TelemetryEventV11, event) is result.valid


@pytest.mark.parametrize("name", sorted(ADDED))
def test_a_1_0_event_cannot_carry_a_new_field(name: str) -> None:
    value = {"billed_cost_amount": "1", "billed_cost_currency": "USD"}.get(name, 1)
    event = BASE | {name: value}
    assert {(e.code, e.path) for e in validate_object(event).errors} == {
        (ErrorCode.UNKNOWN_FIELD, "")
    }
    assert not _accepts(events.TelemetryEvent, event)


def test_a_reader_of_1_0_refuses_a_1_1_event() -> None:
    event = BASE | {"schema_version": "1.1"}
    assert not Draft202012Validator(OLD).is_valid(event)
    assert not _accepts(events.TelemetryEvent, event)
    assert not _accepts(events.TelemetryEventV11, BASE)


def test_the_view_has_the_schema_fields() -> None:
    fields = events.TelemetryEventV11.model_fields
    assert set(fields) == set(NEW["properties"])
    assert {n for n, f in fields.items() if f.is_required()} == set(NEW["required"])


def test_errors_of_new_fields_hold_no_value() -> None:
    marker = "ZZCANARYZZ"
    event = BASE | {
        "schema_version": "1.1",
        "billed_cost_amount": marker,
        "billed_cost_currency": marker,
    }
    result = validate_object(event)
    assert not result.valid
    assert marker not in repr(result)
