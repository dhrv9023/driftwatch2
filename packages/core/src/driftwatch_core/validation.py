"""Validate events against the versioned JSON Schema at the trust boundary.

Results never contain a submitted value or an unknown key name, so they are safe to log and to
return. ``jsonschema`` messages quote the input and are therefore discarded.
"""

import json
import math
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from importlib.resources import files
from typing import Any, Final

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from jsonschema.protocols import Validator
from jsonschema.validators import extend

from driftwatch_core.errors import ErrorCode

# An event that names no version is checked against this one, so its errors stay the same.
CURRENT_SCHEMA_VERSION: Final = "1.0"
# 1.1 adds optional fields only (ADR-0021 D3 to D5).
ACCEPTED_SCHEMA_VERSIONS: Final = frozenset({"1.0", "1.1"})

# Citations carry identifiers only and are not content (ADR-0017 addendum A3).
CONTENT_FIELDS: Final = ("input_text", "output_text", "retrieved_passages", "documents")

_MAX_ATTRIBUTE_KEY_LENGTH: Final = 64
# The contract needs at most 4 levels. An explicit cap makes the answer independent of the
# Python build's recursion limit (ADR-0018 D20).
MAX_NESTING_DEPTH: Final = 32

# Tag characters lie outside the Basic Multilingual Plane, so the schema's pattern cannot name them
# in a way that every regular-expression dialect reads alike (ADR-0017 A7).
_TAG_CHARACTERS: Final = re.compile("[\U000e0000-\U000e007f]")
_SOURCE_ID_LISTS: Final = ("citations", "retrieved_passages", "documents")

type _Schema = dict[str, Any]


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """One problem. ``keyword`` is None for a rule that JSON Schema cannot express."""

    code: ErrorCode
    path: str
    keyword: str | None = None


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """The verdict, with issues sorted by path, then code."""

    errors: tuple[ValidationIssue, ...] = ()

    @property
    def valid(self) -> bool:
        return not self.errors


class NotJsonError(ValueError, TypeError):
    """validate_object was given something that no JSON parser produces: a programmer error."""


class _DuplicateKeyError(ValueError):
    """An object in the JSON text repeats a key."""


def validate_json_text(
    data: bytes | bytearray | str, *, capture_allowlist: frozenset[str] = frozenset()
) -> ValidationResult:
    """Parse and validate one untrusted event. This is the trust boundary.

    ``data`` is bytes or bytearray, which must be UTF-8 without a byte order mark, or str.
    Any other type is a programmer error and raises TypeError.
    ``capture_allowlist`` holds the project_ids whose content may be accepted.
    """
    if not isinstance(data, bytes | bytearray | str):
        raise TypeError("data must be bytes, bytearray or str")
    try:
        # json.loads would guess the encoding of bytes; only UTF-8 is accepted.
        text = data if isinstance(data, str) else data.decode("utf-8")
        if _too_deep(text):
            return _single(ErrorCode.MALFORMED_JSON)
        # json.loads itself rejects a leading byte order mark.
        payload = json.loads(text, object_pairs_hook=_unique_object, parse_int=_parse_int)
    except UnicodeDecodeError, json.JSONDecodeError, _DuplicateKeyError, RecursionError:
        return _single(ErrorCode.MALFORMED_JSON)
    return validate_object(payload, capture_allowlist=capture_allowlist)


def _too_deep(text: str) -> bool:
    """True if arrays and objects nest deeper than MAX_NESTING_DEPTH, found before parsing.

    One pass over the text, in time proportional to its length. A bracket inside a string
    literal is not counted. A string that never closes is not a string: its quote is ignored and
    the brackets after it are counted (text that is not valid JSON may be counted loosely;
    json.loads rejects it afterwards in any case). An earlier version removed strings with a
    regular expression that rescanned from every quote of an unterminated string, which took
    seconds for a 32 KB input (ADR-0018 addendum 2026-12-23).
    """
    depth = 0
    in_string = False
    escaped = False
    opened_at = depth_at_open = 0
    for position, char in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
            opened_at, depth_at_open = position + 1, depth
        elif char in "[{":
            depth += 1
            if depth > MAX_NESTING_DEPTH:
                return True
        elif char in "]}":
            depth -= 1
    if not in_string:
        return False
    # The last string never closed. Every quote after its opening quote is unterminated too,
    # so the rest of the text counts as plain text, brackets included.
    depth = depth_at_open
    for char in text[opened_at:]:
        if char in "[{":
            depth += 1
            if depth > MAX_NESTING_DEPTH:
                return True
        elif char in "]}":
            depth -= 1
    return False


def validate_object(
    payload: object, *, capture_allowlist: frozenset[str] = frozenset()
) -> ValidationResult:
    """Validate an already-parsed JSON value, for tests and internal use.

    It cannot detect duplicate keys, because parsing has already discarded them. Use
    ``validate_json_text`` for untrusted input. Raises NotJsonError, a ValueError, if an object
    key is not a string or an object or array contains itself; no JSON parser produces either.
    """
    if not isinstance(payload, dict):
        return _single(ErrorCode.INVALID_TYPE, keyword="type")
    _require_json_shape(payload)

    version = payload.get("schema_version", CURRENT_SCHEMA_VERSION)
    if not isinstance(version, str):
        version = CURRENT_SCHEMA_VERSION  # The schema then reports the wrong type.
    elif version not in ACCEPTED_SCHEMA_VERSIONS:
        return _single(ErrorCode.UNSUPPORTED_SCHEMA_VERSION, "/schema_version")

    try:
        issues = _structural_issues(payload, load_event_schema(version), _event_validator(version))
        issues |= _tag_character_issues(payload)
    except RecursionError:
        return _single(ErrorCode.MALFORMED_JSON)
    if not issues:
        issues = _capture_issues(payload, capture_allowlist)
    return ValidationResult(
        tuple(sorted(issues, key=lambda issue: (issue.path, issue.code, issue.keyword or "")))
    )


def has_tag_characters(value: str) -> bool:
    """A rule on ``source_id`` that the schema cannot express portably."""
    return _TAG_CHARACTERS.search(value) is not None


@cache
def load_event_schema(version: str) -> _Schema:
    """Return the packaged event schema. Treat the result as read-only."""
    source = files("driftwatch_core").joinpath("contracts", "events", version, "event.schema.json")
    schema: _Schema = json.loads(source.read_text(encoding="utf-8"))
    return schema


def parse_utc_timestamp(value: str) -> datetime:
    """Parse an ``occurred_at`` value. Raises ValueError for an impossible date."""
    return datetime.fromisoformat(value)


def _single(code: ErrorCode, path: str = "", keyword: str | None = None) -> ValidationResult:
    return ValidationResult((ValidationIssue(code, path, keyword),))


def _require_json_shape(payload: object) -> None:
    """Reject a structure that contains itself, or a non-string key. Iterative and linear."""
    open_now: set[int] = set()  # Containers on the current path.
    finished: set[int] = set()  # A container reached twice is shared, not a cycle.
    stack: list[tuple[object, bool]] = [(payload, False)]
    while stack:
        value, leaving = stack.pop()
        if leaving:
            open_now.discard(id(value))
            finished.add(id(value))
            continue
        if not isinstance(value, dict | list) or id(value) in finished:
            continue
        if id(value) in open_now:
            raise NotJsonError("the payload contains itself")
        if isinstance(value, dict):
            if not all(isinstance(key, str) for key in value):
                raise NotJsonError("object keys must be strings")
            members = list(value.values())
        else:
            members = value
        open_now.add(id(value))
        stack.append((value, True))
        stack.extend((member, False) for member in members)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise _DuplicateKeyError
    return result


def _parse_int(digits: str) -> int | float:
    try:
        return int(digits)
    except ValueError:  # Longer than Python's integer conversion limit: an overflow.
        return math.inf


def _structural_issues(
    payload: dict[str, Any], schema: _Schema, validator: Validator
) -> set[ValidationIssue]:
    unrepresentable = set(_unrepresentable_values(payload, schema))
    issues = {ValidationIssue(ErrorCode.INVALID_VALUE, path) for path, _ in unrepresentable}
    # An unrepresentable value is reported once, not again as a broken type or pattern.
    reported = {path for path, exact in unrepresentable if exact}

    errors = [
        (_pointer(schema, error.absolute_path), error) for error in validator.iter_errors(payload)
    ]
    wrong_type = {path for path, error in errors if error.validator == "type"}
    for path, error in errors:
        if path in reported:
            continue
        if path in wrong_type and error.validator in {"const", "enum"}:
            continue
        issues.update(_translate(path, error))
    return issues


def _translate(path: str, error: ValidationError) -> Iterator[ValidationIssue]:
    keyword = str(error.validator)
    instance: Any = error.instance
    conditional = "then" in error.schema_path or keyword == "dependentRequired"

    if conditional or keyword == "required":
        code = ErrorCode.CONDITIONAL_FIELD_VIOLATION if conditional else ErrorCode.MISSING_FIELD
        for name in _fields_at_fault(keyword, error.validator_value, instance):
            yield ValidationIssue(code, f"{path}/{name}", keyword)
    elif keyword == "additionalProperties":
        yield ValidationIssue(ErrorCode.UNKNOWN_FIELD, path, keyword)
    elif keyword == "type":
        yield ValidationIssue(ErrorCode.INVALID_TYPE, path, keyword)
    elif path == "/attributes" and keyword in {"maxProperties", "maxLength"}:
        yield ValidationIssue(ErrorCode.ATTRIBUTES_LIMIT_EXCEEDED, path, keyword)
    elif "propertyNames" in error.schema_path and len(instance) > _MAX_ATTRIBUTE_KEY_LENGTH:
        return  # maxLength reports a key that is too long; its pattern is not a second fault.
    else:
        yield ValidationIssue(ErrorCode.INVALID_VALUE, path, keyword)


def _fields_at_fault(keyword: str, rule: Any, instance: dict[str, Any]) -> list[str]:
    """Name the fields a presence rule is about. The names come from the schema, not the input."""
    if keyword == "required":
        return [name for name in rule if name not in instance]
    if keyword == "dependentRequired":
        return [
            name
            for present, needed in rule.items()
            if present in instance
            for name in needed
            if name not in instance
        ]
    if keyword == "not":
        return list(rule["required"])
    raise NotImplementedError(f"no translation for the conditional keyword {keyword!r}")


def _tag_character_issues(payload: dict[str, Any]) -> set[ValidationIssue]:
    content = payload.get("content")
    if not isinstance(content, dict):
        return set()  # The schema reports the wrong type.
    issues: set[ValidationIssue] = set()
    for name in _SOURCE_ID_LISTS:
        items = content.get(name)
        if not isinstance(items, list):
            continue
        for index, item in enumerate(items):
            source_id = item.get("source_id") if isinstance(item, dict) else None
            if isinstance(source_id, str) and has_tag_characters(source_id):
                path = f"/content/{name}/{index}/source_id"
                issues.add(ValidationIssue(ErrorCode.INVALID_VALUE, path))
    return issues


def _capture_issues(
    payload: dict[str, Any], capture_allowlist: frozenset[str]
) -> set[ValidationIssue]:
    if payload["project_id"] in capture_allowlist:
        return set()
    content = payload.get("content", {})
    return {
        ValidationIssue(ErrorCode.CONTENT_CAPTURE_DISABLED, f"/content/{name}")
        for name in CONTENT_FIELDS
        if content.get(name) is not None
    }


def _child(schema: _Schema, node: _Schema | None, step: str | int) -> _Schema | None:
    """Follow one path step through the schema, or return None where it names no known field."""
    if node is None:
        return None
    child: _Schema | None = (
        node.get("items") if isinstance(step, int) else node.get("properties", {}).get(step)
    )
    if child is not None and "$ref" in child:
        child = schema["$defs"][child["$ref"].removeprefix("#/$defs/")]
    return child


def _pointer(schema: _Schema, path: Iterable[str | int]) -> str:
    """Build a JSON Pointer that stops before the first name the schema does not define."""
    pointer = ""
    node: _Schema | None = schema
    for step in path:
        node = _child(schema, node, step)
        if node is None:
            break
        pointer += f"/{step}"
    return pointer


def _unrepresentable_values(payload: dict[str, Any], schema: _Schema) -> Iterator[tuple[str, bool]]:
    """Find non-finite or overflowing numbers, and strings that cannot be encoded as UTF-8.

    Yields the pointer and whether it names the value itself rather than a parent. Iterative, so
    that nesting depth cannot exhaust the stack.
    """
    stack: list[tuple[Any, str, _Schema | None]] = [(payload, "", schema)]
    while stack:
        value, pointer, node = stack.pop()
        if isinstance(value, dict):
            for key, member in value.items():
                if not _is_representable(key):
                    yield pointer, False
                child = _child(schema, node, key)
                stack.append((member, pointer if child is None else f"{pointer}/{key}", child))
        elif isinstance(value, list):
            for index, member in enumerate(value):
                child = _child(schema, node, index)
                stack.append((member, pointer if child is None else f"{pointer}/{index}", child))
        elif not _is_representable(value):
            yield pointer, node is not None


def _is_representable(value: object) -> bool:
    if isinstance(value, str):
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            return False
    elif isinstance(value, int | float):
        try:
            return math.isfinite(value)
        except OverflowError:  # An integer too large for a double.
            return False
    return True


_FORMATS: Final = FormatChecker(formats=())


@_FORMATS.checks("date-time", raises=ValueError)
def _is_real_date_time(value: object) -> bool:
    if isinstance(value, str):
        parse_utc_timestamp(value)
    return True


def _pattern(_: Validator, pattern: str, instance: object, __: _Schema) -> Iterator[Any]:
    """Match as ECMA-262 does. Python's ``$`` would also accept a trailing newline."""
    if isinstance(instance, str) and not re.search(re.sub(r"\$$", r"\\Z", pattern), instance):
        yield ValidationError("pattern mismatch")


# types-jsonschema leaves ``extend`` untyped.
_ContractValidator: Final[type[Validator]] = extend(  # type: ignore[no-untyped-call]
    Draft202012Validator, {"pattern": _pattern}
)


@cache
def _event_validator(version: str) -> Validator:
    schema = load_event_schema(version)
    _ContractValidator.check_schema(schema)
    return _ContractValidator(schema, format_checker=_FORMATS)
