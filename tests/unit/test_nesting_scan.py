"""The nesting-depth scan runs in linear time and answers as the regex it replaced (F2).

The closing audit found that the regular expression that removed string literals before the
bracket count rescanned from every quote of an unterminated string: 32 KB took 4 s, 64 KB 16 s,
and the check runs on the event loop. The scanner now makes one pass.
"""

import itertools
import json
import random
import re
import time
from typing import Final

import pytest
from driftwatch_core.validation import MAX_NESTING_DEPTH, _too_deep, validate_json_text

# REFERENCE ONLY: the previous implementation, kept to prove that the new scanner answers the
# same on every input. It is super-linear and must never be used outside this file.
_OLD_JSON_STRING: Final = re.compile(r'"(?:[^"\\]|\\.)*"', re.DOTALL)
_OLD_BRACKET: Final = re.compile(r"[\[\]{}]")


def _reference_too_deep(text: str) -> bool:
    depth = 0
    for bracket in _OLD_BRACKET.finditer(_OLD_JSON_STRING.sub("", text)):
        depth += 1 if bracket.group() in "[{" else -1
        if depth > MAX_NESTING_DEPTH:
            return True
    return False


def test_every_short_string_over_a_small_alphabet_answers_as_before(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exhaustive: all texts of up to 8 characters over five, with the cap lowered to 2 levels."""
    monkeypatch.setattr("driftwatch_core.validation.MAX_NESTING_DEPTH", 2)
    monkeypatch.setitem(globals(), "MAX_NESTING_DEPTH", 2)  # The reference reads this module's.
    for length in range(9):
        for chars in itertools.product('"\\[]x', repeat=length):
            text = "".join(chars)
            assert _too_deep(text) == _reference_too_deep(text), text


def test_random_texts_with_real_depth_answer_as_before() -> None:
    rng = random.Random(20261223)  # noqa: S311 - a fixed seed for a repeatable test
    alphabet = ['"', "\\", "[", "]", "{", "}", "x", " ", "\n", "\u00e9", "\U0001f600", ":", ","]
    weights = [3, 2, 6, 3, 6, 3, 2, 1, 1, 1, 1, 1, 1]
    for _ in range(4000):
        text = "".join(rng.choices(alphabet, weights, k=rng.randint(0, 120)))
        assert _too_deep(text) == _reference_too_deep(text), text
        deep = "[" * rng.randint(30, 36) + text
        assert _too_deep(deep) == _reference_too_deep(deep), deep


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("[" * 32, False),
        ("[" * 33, True),
        ('{"a": "' + "[" * 40 + '"}', False),  # brackets inside a string are text
        ('"[' + "[" * 40, True),  # a string that never closes: its brackets count
        ('{"a": "' + "\\" * 5, False),  # trailing backslash inside an open string
        ('"\\"' + "[" * 40, True),  # an escaped quote does not close the string
        ('"\\\\"' + "[" * 40, True),  # an escaped backslash does; the brackets are outside
        ("\\" + "[" * 33, True),  # a backslash outside a string is plain text
        ('"é😀"' + "[" * 33, True),
    ],
)
def test_named_edge_cases(text: str, expected: bool) -> None:
    assert _too_deep(text) is expected
    assert _reference_too_deep(text) is expected


# The bounds are wide on purpose: the new scanner needs a few milliseconds for 48 KB and about
# 0.1 s for 256 KiB on a laptop. The old code needed about 9 s and about 4 minutes.
HOSTILE_48_KB_LIMIT_S: Final = 2.0
HOSTILE_256_KIB_LIMIT_S: Final = 1.0


def _hostile(size: int) -> str:
    """An unterminated string full of escaped quotes: the shape that defeated the regex."""
    text = '{"a": "' + '\\"' * ((size - 7) // 2)
    return text.ljust(size)


def test_48_kb_of_escaped_quotes_is_refused_in_well_under_two_seconds() -> None:
    text = _hostile(48 * 1024)
    started = time.perf_counter()
    result = validate_json_text(text)
    elapsed = time.perf_counter() - started
    assert not result.valid
    assert result.errors[0].code.value == "malformed_json"
    assert elapsed < HOSTILE_48_KB_LIMIT_S


def test_a_hostile_event_at_the_per_event_limit_takes_under_a_second() -> None:
    text = _hostile(262_144)
    assert len(text.encode()) == 262_144
    started = time.perf_counter()
    result = validate_json_text(text)
    elapsed = time.perf_counter() - started
    assert not result.valid
    assert elapsed < HOSTILE_256_KIB_LIMIT_S


@pytest.mark.parametrize(
    "tail",
    ['\\"', "\\", '\\\\"', '"\\"', '\u00e9\\"'],
)
def test_hostile_variants_stay_fast(tail: str) -> None:
    text = '{"a": "' + tail * (131_072 // len(tail))
    started = time.perf_counter()
    validate_json_text(text)
    assert time.perf_counter() - started < HOSTILE_256_KIB_LIMIT_S


def test_a_valid_event_is_unaffected() -> None:
    from pathlib import Path

    base = Path(__file__).parents[1] / "contract" / "fixtures" / "base_event.json"
    assert validate_json_text(base.read_text("utf-8")).valid
    deep = json.dumps({"a": [[[1]]]})
    assert not _too_deep(deep)


def test_a_batch_of_hostile_lines_is_refused_quickly_and_nothing_is_queued(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from accept_support import Client, FakeQueue, make_settings, run

    lines = [_hostile(250_000).encode() for _ in range(4)]  # 4 x 250,000 bytes < 1 MiB
    queue = FakeQueue()

    async def go() -> tuple[int, float]:
        async with Client(make_settings(monkeypatch), queue) as client:
            started = time.perf_counter()
            response = await client.post("/v1/events/batch", b"\n".join(lines))
            return response.status_code, time.perf_counter() - started

    status, elapsed = run(go)
    assert status == 400
    assert queue.entries == []
    assert elapsed < HOSTILE_256_KIB_LIMIT_S * 2
