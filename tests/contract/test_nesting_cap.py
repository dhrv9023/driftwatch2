"""The explicit nesting cap (ADR-0018 D20): the answer no longer depends on the Python build."""

import json
from pathlib import Path

import pytest
from driftwatch_core.errors import ErrorCode
from driftwatch_core.validation import MAX_NESTING_DEPTH, validate_json_text

BASE = json.loads((Path(__file__).parent / "fixtures" / "base_event.json").read_text("utf-8"))


def _with_depth(depth: int) -> str:
    """The base event plus one field whose value nests to ``depth`` levels in total."""
    inner = "[" * (depth - 1) + "]" * (depth - 1)  # The event object itself is level 1.
    return json.dumps(BASE)[:-1] + f',"deep":{inner}}}'


def _codes(text: str) -> set[ErrorCode]:
    return {issue.code for issue in validate_json_text(text).errors}


def test_the_cap_is_thirty_two() -> None:
    assert MAX_NESTING_DEPTH == 32


def test_at_the_cap_the_text_is_parsed() -> None:
    assert _codes(_with_depth(32)) == {ErrorCode.UNKNOWN_FIELD}


@pytest.mark.parametrize("depth", [33, 500, 5_000])
def test_over_the_cap_is_malformed_json(depth: int) -> None:
    assert _codes(_with_depth(depth)) == {ErrorCode.MALFORMED_JSON}


def test_brackets_inside_strings_are_not_counted() -> None:
    event = BASE | {"attributes": {"note": "[" * 100 + '\\"{' * 50}}
    assert validate_json_text(json.dumps(event)).valid


def test_the_valid_base_event_is_unaffected() -> None:
    assert validate_json_text(json.dumps(BASE)).valid
