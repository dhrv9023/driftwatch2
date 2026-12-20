"""The event contract: one fixture set run through the JSON Schema validator and the typed views.

Fixtures are changes to ``base_event.json``. ``boundary.json`` covers the rules that only the
validator can check, so it is not part of the parity test.
"""

import json
import secrets
import subprocess
import sys
from collections.abc import Iterable
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from typing import Any, get_args

import pytest
from driftwatch_core import events
from driftwatch_core.errors import ErrorCode, error_registry
from driftwatch_core.validation import (
    ACCEPTED_SCHEMA_VERSIONS,
    CONTENT_FIELDS,
    ValidationIssue,
    ValidationResult,
    load_event_schema,
    validate_json_text,
    validate_object,
)
from jsonschema import Draft202012Validator
from pydantic import BaseModel, ValidationError

type Case = dict[str, Any]

FIXTURES = Path(__file__).parent / "fixtures"
SCHEMA = load_event_schema("1.0")


def _load(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


BASE: Case = _load("base_event.json")
VALID: list[Case] = _load("valid.json")
INVALID: list[Case] = _load("invalid.json")
BOUNDARY: list[Case] = _load("boundary.json")


def _event(case: Case) -> Case:
    removed = case.get("remove", [])
    event = {k: v for k, v in (BASE | case.get("set", {})).items() if k not in removed}
    if "citations" in case:  # A count, so that the fixture need not list every entry.
        cited = [{"source_id": f"doc-{number}"} for number in range(case["citations"])]
        event["content"] = {"citations": cited}
    return event


def _body(case: Case) -> bytes | str:
    if "text" in case:
        return str(case["text"])
    if "hex" in case:
        return bytes.fromhex(case["hex"])
    text = json.dumps(_event(case))
    if "member" not in case:
        return text
    # "@@" stands for an integer with the given number of digits.
    member = case["member"].replace("@@", "9" * case.get("digits", 0))
    return f"{text[:-1]},{member}}}"


def _validate(case: Case) -> ValidationResult:
    allowlist = frozenset(case.get("capture_allowlist", []))
    return validate_json_text(_body(case), capture_allowlist=allowlist)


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


def _ids(cases: Iterable[Case]) -> list[str]:
    return [case["name"] for case in cases]


@pytest.mark.parametrize("case", VALID + INVALID, ids=_ids(VALID + INVALID))
def test_schema_and_typed_view_agree(case: Case) -> None:
    result = _validate(case)
    assert set(result.errors) == _expected(case)
    assert _accepts(events.TelemetryEvent, _event(case)) is result.valid


@pytest.mark.parametrize("case", BOUNDARY, ids=_ids(BOUNDARY))
def test_boundary_rules(case: Case) -> None:
    result = _validate(case)
    assert not result.valid
    assert set(result.errors) == _expected(case)


def test_every_active_code_and_no_reserved_code_is_produced_by_a_fixture() -> None:
    produced = {issue.code for case in INVALID + BOUNDARY for issue in _validate(case).errors}
    active = {code for code, entry in error_registry().items() if entry.status == "active"}
    assert produced == active


def test_empty_object_reports_every_required_field_in_order() -> None:
    result = validate_json_text("{}")
    assert [issue.path for issue in result.errors] == sorted(f"/{n}" for n in SCHEMA["required"])
    assert {issue.code for issue in result.errors} == {ErrorCode.MISSING_FIELD}


def test_errors_are_sorted_by_path_then_code() -> None:
    payload = BASE | {"operation": "Bad", "extra": 1, "attributes": {"k": None, "K": 1}}
    errors = validate_object(payload).errors
    assert [(issue.path, issue.code) for issue in errors] == [
        ("", ErrorCode.UNKNOWN_FIELD),
        ("/attributes", ErrorCode.INVALID_TYPE),
        ("/attributes", ErrorCode.INVALID_VALUE),
        ("/operation", ErrorCode.INVALID_VALUE),
    ]
    reordered = dict(reversed(payload.items()))
    assert validate_object(reordered).errors == errors


@pytest.mark.parametrize("depth", [500, 5_000, 200_000])
def test_deep_nesting_is_reported_and_never_raises(depth: int) -> None:
    nested = "[" * depth + "]" * depth
    body = json.dumps(BASE)[:-1] + f',"deep":{nested}}}'
    codes = {issue.code for issue in validate_json_text(body).errors}
    # Below the interpreter's limit the field is merely unknown.
    assert codes in ({ErrorCode.MALFORMED_JSON}, {ErrorCode.UNKNOWN_FIELD})
    if depth == 200_000:
        assert codes == {ErrorCode.MALFORMED_JSON}


@pytest.mark.parametrize(
    ("field", "code"),
    [
        ("operation", ErrorCode.MALFORMED_JSON),  # jsonschema recurses into a known field.
        ("deep", ErrorCode.UNKNOWN_FIELD),  # It never looks inside an unknown one.
    ],
)
def test_deeply_nested_object_never_raises(field: str, code: ErrorCode) -> None:
    nested: Any = "leaf"
    for _ in range(200_000):
        nested = [nested]
    assert [issue.code for issue in validate_object(BASE | {field: nested}).errors] == [code]


def test_non_string_key_is_a_programmer_error() -> None:
    with pytest.raises(TypeError):
        validate_object(BASE | {"attributes": {1: "a"}})


# Input types (audit F7).


def _as_bytes(case: Case) -> bytes:
    body = _body(case)
    return body if isinstance(body, bytes) else body.encode("utf-8")


ALL_CASES = VALID + INVALID + BOUNDARY


@pytest.mark.parametrize("case", ALL_CASES, ids=_ids(ALL_CASES))
def test_bytearray_is_treated_like_bytes(case: Case) -> None:
    allowlist = frozenset(case.get("capture_allowlist", []))
    data = _as_bytes(case)
    assert validate_json_text(bytearray(data), capture_allowlist=allowlist) == validate_json_text(
        data, capture_allowlist=allowlist
    )


@pytest.mark.parametrize("encoding", ["utf-16", "utf-32", "utf-8-sig", "utf-16-le", "utf-32-be"])
def test_bytearray_and_bytes_refuse_other_encodings(encoding: str) -> None:
    data = json.dumps(BASE).encode(encoding)
    for body in (data, bytearray(data)):
        assert [issue.code for issue in validate_json_text(body).errors] == [
            ErrorCode.MALFORMED_JSON
        ]


@pytest.mark.parametrize("data", [None, 1, ["{}"], memoryview(b"{}")], ids=type)
def test_other_types_are_a_programmer_error(data: Any) -> None:
    with pytest.raises(TypeError, match="bytes, bytearray or str"):
        validate_json_text(data)


# Already-parsed values that no JSON parser produces (audit F14).


def test_a_non_string_key_is_a_value_error_too() -> None:
    for payload in (BASE | {"attributes": {1: "a"}}, BASE | {"deep": [[{None: 1}]]}):
        with pytest.raises(ValueError, match="keys must be strings"):
            validate_object(payload)


@pytest.mark.parametrize(
    "build",
    [
        "d = {}; d['a'] = d",
        "d = {}; d['a'] = d; d['b'] = d",
        "l = []; l.append(l); d = {'a': l}",
        "x = {}; d = {'attributes': {'k': [x]}}; x['back'] = d",
    ],
)
def test_a_structure_that_refers_to_itself_is_refused(build: str) -> None:
    """Run in a child process with a time limit, so that a regression cannot hang the suite."""
    code = (
        "from driftwatch_core.validation import validate_object\n"
        f"{build}\n"
        "try:\n    validate_object(d)\n"
        "except ValueError:\n    print('refused')\n"
    )
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=15, check=False
    )
    assert done.stdout.strip() == "refused", done.stderr[-500:]


def test_a_shared_object_is_not_a_cycle() -> None:
    shared = {"source_id": "d"}
    assert validate_object(BASE | {"content": {"citations": [shared, shared]}}).valid


# source_id characters (audit F5): the validator and the views must agree on every code point.


# The owner's list (ADR-0017 A6 and A7), written out here independently of the schema.
EXCLUDED_RANGES = [
    (0x0000, 0x0020),
    (0x007F, 0x009F),
    (0x00A0, 0x00A0),
    (0x00AD, 0x00AD),
    (0x1680, 0x1680),
    (0x180E, 0x180E),
    (0x2000, 0x200F),
    (0x2028, 0x202F),
    (0x205F, 0x2064),
    (0x2066, 0x206F),
    (0x3000, 0x3000),
    (0xFEFF, 0xFEFF),
    (0xE0000, 0xE007F),
]
TAGS = range(0xE0000, 0xE0080)


def _excluded(code_point: int) -> bool:
    listed = any(first <= code_point <= last for first, last in EXCLUDED_RANGES)
    return listed or chr(code_point).isspace()


CODE_POINTS = [n for n in range(0x110000) if not 0xD800 <= n <= 0xDFFF]


def test_every_excluded_code_point_is_refused_by_both() -> None:
    excluded = [n for n in CODE_POINTS if _excluded(n)]
    assert len(excluded) > 50
    for code_point in excluded:
        source_id = f"a{chr(code_point)}b"
        result = validate_object(BASE | {"content": {"citations": [{"source_id": source_id}]}})
        keyword = None if code_point in TAGS else "pattern"  # Boundary-only rule (A7).
        assert [issue.keyword for issue in result.errors] == [keyword], hex(code_point)
        assert not _accepts(events.Citation, {"source_id": source_id}), hex(code_point)


def test_every_other_code_point_is_accepted_by_both() -> None:
    allowed = "".join(chr(n) for n in CODE_POINTS if not _excluded(n))
    identifiers = [allowed[i : i + 128] for i in range(0, len(allowed), 128)]
    for start in range(0, len(identifiers), 256):
        cited = [{"source_id": value} for value in identifiers[start : start + 256]]
        assert validate_object(BASE | {"content": {"citations": cited}}).valid
        assert _accepts(events.Content, {"citations": cited})


def test_tag_characters_are_refused_only_at_the_boundary() -> None:
    """A schema-only consumer must add this rule itself (ADR-0017 A7)."""
    event = BASE | {"content": {"citations": [{"source_id": f"a{chr(0xE0041)}b"}]}}
    assert Draft202012Validator(SCHEMA).is_valid(event)
    assert not validate_object(event).valid


# Privacy: nothing that was submitted may come back in a result.


def _canary() -> str:
    return "canary" + secrets.token_hex(12)


def test_results_never_contain_submitted_values_or_unknown_names() -> None:
    canary = _canary()
    # Longer than any string limit, and not a legal attribute, so that every payload is invalid.
    payloads: list[Case] = [BASE | {name: canary * 10} for name in SCHEMA["properties"]]
    payloads += [BASE | {name: {canary: [canary]}} for name in SCHEMA["properties"]]
    payloads += [
        BASE | {canary: canary},
        BASE | {canary: {canary: float("nan")}},
        BASE | {canary: "\ud800"},
        BASE | {"attributes": {canary.upper(): canary}},
        BASE | {"attributes": {canary: [canary]}},
        BASE | {"attributes": {canary: canary * 20}},
        BASE | {"content": {"input_text": canary}},
        BASE | {"content": {"documents": [{"source_id": "d", "text": canary, canary: canary}]}},
    ]
    for payload in payloads:
        result = validate_object(payload)
        assert not result.valid
        assert canary not in repr(result).lower()


def test_malformed_text_is_not_quoted() -> None:
    canary = _canary()
    assert canary not in repr(validate_json_text(f'{{"{canary}": {canary}'))


def test_typed_view_errors_hide_the_input() -> None:
    canary = _canary()
    with pytest.raises(ValidationError) as caught:
        events.TelemetryEvent.model_validate(BASE | {"operation": canary.upper()})
    assert canary.upper() not in str(caught.value)


# Content capture (G5, ADR-0001).


def test_capture_is_decided_only_by_the_allowlist() -> None:
    payload = BASE | {"content": {name: None for name in CONTENT_FIELDS} | {"input_text": "a"}}
    assert not validate_object(payload).valid
    assert not validate_object(payload, capture_allowlist=frozenset({"another-project"})).valid
    assert validate_object(payload, capture_allowlist=frozenset({BASE["project_id"]})).valid


def test_capture_is_checked_only_after_the_structure() -> None:
    payload = BASE | {"content": {"input_text": "a"}, "extra": 1}
    assert {issue.code for issue in validate_object(payload).errors} == {ErrorCode.UNKNOWN_FIELD}


# The schema file and the typed views.


def _objects(node: Any) -> Iterable[Case]:
    if isinstance(node, dict):
        if node.get("type") == "object":
            yield node
        for child in node.values():
            yield from _objects(child)
    elif isinstance(node, list):
        for child in node:
            yield from _objects(child)


def _keyword_values(node: Any, keyword: str) -> Iterable[str]:
    if isinstance(node, dict):
        for key, child in node.items():
            if key == keyword and isinstance(child, str):
                yield child
            yield from _keyword_values(child, keyword)
    elif isinstance(node, list):
        for child in node:
            yield from _keyword_values(child, keyword)


def test_schema_is_valid_closed_and_offline() -> None:
    Draft202012Validator.check_schema(SCHEMA)
    assert {SCHEMA["properties"]["schema_version"]["const"]} == ACCEPTED_SCHEMA_VERSIONS
    # attributes is a map: its values are constrained instead of its names being listed.
    open_objects = [node for node in _objects(SCHEMA) if node["additionalProperties"] is not False]
    assert open_objects == [SCHEMA["$defs"]["attributes"]]
    assert all(ref.startswith("#/$defs/") for ref in _keyword_values(SCHEMA, "$ref"))
    patterns = list(_keyword_values(SCHEMA, "pattern"))
    assert patterns
    assert all(pattern[0] == "^" and pattern[-1] == "$" for pattern in patterns)


def test_released_schema_is_unchanged() -> None:
    """A released version is never edited (ADR-0017 D7). Line endings are ignored.

    1.0 was changed twice before its release, to bound identifiers (ADR-0017, A6 and A7). The
    earlier digests began 71d35a88 and 3cf3bc03.
    """
    source = files("driftwatch_core").joinpath("contracts/events/1.0/event.schema.json")
    content = source.read_bytes()
    assert not content.startswith(b"\xef\xbb\xbf")
    digest = sha256(content.replace(b"\r\n", b"\n")).hexdigest()
    assert digest == "f65822faf2dbb4abb9adf7c9895dcdf057701ca35851090c7e9b06c1bef5727a"


@pytest.mark.parametrize(
    ("definition", "model"),
    [
        (SCHEMA, events.TelemetryEvent),
        (SCHEMA["$defs"]["content"], events.Content),
        (SCHEMA["$defs"]["passage"], events.Passage),
        (SCHEMA["$defs"]["citation"], events.Citation),
        (SCHEMA["$defs"]["project"], events.Project),
        (SCHEMA["$defs"]["model_reference"], events.ModelReference),
        (SCHEMA["$defs"]["prompt_reference"], events.PromptReference),
    ],
    ids=lambda value: value.__name__ if isinstance(value, type) else "",
)
def test_views_have_the_schema_fields(definition: Case, model: type[BaseModel]) -> None:
    fields = model.model_fields
    assert set(fields) == set(definition["properties"])
    assert {n for n, f in fields.items() if f.is_required()} == set(definition.get("required", []))


@pytest.mark.parametrize(
    ("field", "literal"),
    [
        ("event_type", events.EventType),
        ("environment", events.Environment),
        ("status", events.Status),
        ("error_type", events.ErrorType),
    ],
)
def test_views_have_the_schema_enums(field: str, literal: Any) -> None:
    assert list(get_args(literal)) == SCHEMA["properties"][field]["enum"]


@pytest.mark.parametrize(
    ("name", "model"),
    [
        ("project", events.Project),
        ("model_reference", events.ModelReference),
        ("prompt_reference", events.PromptReference),
    ],
)
def test_reference_views_agree_with_their_definitions(name: str, model: type[BaseModel]) -> None:
    validator = Draft202012Validator(
        {"$ref": f"#/$defs/{name}", "$defs": SCHEMA["$defs"]}  # The definition on its own.
    )
    payloads: list[Case] = [{}, {"extra": "a"}]
    for field in SCHEMA["$defs"][name]["properties"]:
        payloads += [{field: value} for value in ("a", "", "a" * 128, "a" * 129, None, 1, True)]
    verdicts = [validator.is_valid(payload) for payload in payloads]
    assert [_accepts(model, payload) for payload in payloads] == verdicts
    assert set(verdicts) == {True, False}


def test_event_exposes_its_references() -> None:
    full = next(case for case in VALID if case["name"] == "full")
    event = events.TelemetryEvent.model_validate(_event(full))
    assert event.project.project_id == "sample-rag"
    assert event.model == events.ModelReference(
        provider_name="ollama", model_id="qwen2.5:3b", model_version="sha256:357c53fb659c"
    )
    assert event.prompt == events.PromptReference(prompt_id="answer", prompt_version="3")
    assert event.attributes == full["set"]["attributes"]
    assert event.occurred_at.utcoffset() is not None
