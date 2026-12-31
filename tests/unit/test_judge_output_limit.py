"""The length limit of the judge's output, at its edge (P5-F12). The judge itself is not run."""

import json

import pytest
from driftwatch_evaluations.evaluators import Passage
from driftwatch_evaluations.judge import MAX_OUTPUT_CHARS, parse

PASSAGES = [Passage("doc#1", "doc", "text")]


def _output(length: int) -> str:
    """A valid verdict, filled with blanks to exactly ``length`` characters."""
    text = json.dumps({"verdict": "supported", "evidence": ["doc#1"]})
    return text + " " * (length - len(text))


@pytest.mark.parametrize(
    ("length", "verdict", "failure"),
    [
        (MAX_OUTPUT_CHARS - 1, "supported", None),
        (MAX_OUTPUT_CHARS, "supported", None),
        (MAX_OUTPUT_CHARS + 1, None, "malformed"),
    ],
)
def test_judge_output_is_accepted_up_to_its_limit(
    length: int, verdict: str | None, failure: str | None
) -> None:
    output = _output(length)
    assert len(output) == length
    found = parse(output, PASSAGES)
    assert (found.verdict, found.failure) == (verdict, failure)
