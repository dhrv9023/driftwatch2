"""Answers cut into claims, and every reason why there are none (gate P5-4)."""

import time

import pytest
from driftwatch_evaluations.claims import abstains, extract


@pytest.mark.parametrize(
    ("answer", "claims"),
    [
        ("One thing is so. Another is not.", ["One thing is so.", "Another is not."]),
        ("No. NFS is not supported.", ["NFS is not supported."]),
        ("It keeps 3.5 GB in v2.1.0. That is all.", ["It keeps 3.5 GB in v2.1.0.", "That is all."]),
        (
            "Use a flag, e.g. the first one. Then wait.",
            ["Use a flag, e.g. the first one.", "Then wait."],
        ),
        ("Run `a b. C d` now. It ends.", ["Run `a b. C d` now.", "It ends."]),
        (
            "The steps are:\n- stop the server\n- copy the files",
            ["stop the server", "copy the files"],
        ),
        ("1. Stop it now\n2) Copy the files", ["Stop it now", "Copy the files"]),
        ("# A heading\nThe text\ngoes on here.", ["The text goes on here."]),
        ("It is kept [prom/storage#3]. Is it?", ["It is kept."]),
        ("```\ncode is no claim\n```\nThis is one.", ["This is one."]),
        ("Same here now. Same here now.", ["Same here now."]),
        (
            "Er sagte \u201eja\u201c. \u00c9t\u00e9 comme hiver!",
            ["Er sagte \u201eja\u201c.", "\u00c9t\u00e9 comme hiver!"],
        ),
        (
            "\u5b83\u4fdd\u7559\u4e09\u5929\u3002\u7136\u540e\u5220\u9664\u3002",
            ["\u5b83\u4fdd\u7559\u4e09\u5929\u3002", "\u7136\u540e\u5220\u9664\u3002"],
        ),
        ("Line ends\r\ndo not matter.", ["Line ends do not matter."]),
        ("One `odd backtick here. It still ends.", ["One `odd backtick here.", "It still ends."]),
    ],
)
def test_an_answer_becomes_its_claims(answer: str, claims: list[str]) -> None:
    extraction = extract(answer, 20)
    assert list(extraction.claims) == claims
    assert extraction.failure is None


@pytest.mark.parametrize(
    ("answer", "failure"),
    [
        ("", "empty_answer"),
        (" \n\t", "empty_answer"),
        ("SIGHUP.", "no_claim"),
        ("Is it so? Or not so?", "no_claim"),
        ("```\nonly = code\n```", "no_claim"),
        ("...", "no_claim"),
        ("x" * 20_001, "answer_too_long"),
        ("It is so 1. It is so 2. It is so 3. It is so 4.", "too_many_claims"),
    ],
)
def test_every_failure_has_a_reason_and_no_claims(answer: str, failure: str) -> None:
    extraction = extract(answer, 3)
    assert extraction.claims == ()
    assert extraction.failure == failure


def test_exactly_the_limit_is_allowed() -> None:
    assert len(extract("It is so 1. It is so 2. It is so 3.", 3).claims) == 3


@pytest.mark.parametrize(
    ("answer", "whole"),
    [
        ("The passages do not contain the answer.", True),
        ("The documents do not contain an answer to this question.", True),
        ("Sorry, the provided context doesn't mention it.", True),
        ("The passages do not mention it. It is 15 days.", False),
        ("The files do not contain comments.", False),
        ("", False),
    ],
)
def test_only_an_answer_that_says_nothing_else_abstains(answer: str, whole: bool) -> None:
    assert abstains(answer) is whole


@pytest.mark.parametrize("unit", ["`", "a. ", "[x", "e.g.", "(", "- ", "[a#1]", ".", "\n", "A.b "])
def test_hostile_text_takes_linear_time(unit: str) -> None:
    text = (unit * 20_000)[:20_000]
    began = time.perf_counter()
    extract(text, 100)
    abstains(text)
    assert time.perf_counter() - began < 1.0
