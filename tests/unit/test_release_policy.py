"""The policy file (gate P6-3, P6-D19): what it says, and what is refused."""

import json
from pathlib import Path
from typing import Any

import pytest
from driftwatch_evaluations.files import Refused
from driftwatch_evaluations.release.policy import MAX_POLICY_BYTES, load_policy
from release_support import policy

EXAMPLE = Path(__file__).parents[2] / "release" / "policies" / "sample-rag-1.json"
QUALITY = {"metric": "quality", "max_regression": 0.1}


def test_the_example_policy_has_the_pre_registered_values() -> None:
    content = load_policy(EXAMPLE).content
    assert (content.min_repeats, content.min_cases, content.max_failure_rate) == (3, 30, 0.05)
    assert (content.interval_level, content.resamples, content.seed) == (0.95, 10_000, 20261228)
    assert [(q.metric, q.max_regression, q.min_value) for q in content.quality] == [
        ("groundedness_lexical", 0.15, 0.3),
        ("citation_support", 0.15, None),
        ("answer_relevance", 0.15, None),
    ]
    assert content.cost is not None
    assert content.latency is not None
    assert content.cost.max_per_request == "0.01"
    assert (content.latency.max_p95_ratio, content.latency.max_p95_ms) == (1.5, 5000)
    assert content.missing_cost == "fail"


@pytest.mark.parametrize(
    "changes",
    [
        {"extra": 1},
        {"format": "driftwatch-policy/2"},
        {"policy_id": "a b"},
        {"version": 1},
        {"quality": []},
        {"quality": [{"metric": "quality"}]},
        {"quality": [QUALITY, QUALITY]},
        {"quality": [QUALITY | {"max_regresion": 0.1}]},
        {"quality": [QUALITY | {"metric": f"m{n}"} for n in range(21)]},
        {"cost": {}},
        {"cost": {"max_per_request": 0.01}},
        {"cost": {"max_per_request": "-1"}},
        {"cost": {"max_per_request": "1e3"}},
        {"cost": {"max_per_request": "0.02", "max_per_batch": "0.01"}},
        {"latency": {}},
        {"latency": {"max_p95_ratio": "1.5"}},
        {"missing_cost": "zero"},
        {"min_repeats": None},
        {"resamples": True},
        {"max_failure_rate": float("nan")},
        {"interval_level": float("inf")},
    ],
)
def test_a_policy_that_is_unclear_is_refused(changes: dict[str, Any]) -> None:
    with pytest.raises(Refused) as refusal:
        policy(**changes)
    assert "a b" not in str(refusal.value)


@pytest.mark.parametrize(
    ("name", "good", "bad"),
    [
        ("min_repeats", (1, 2, 9, 10), (0, 11)),
        ("min_cases", (2, 3, 199, 200), (1, 201)),
        ("max_failure_rate", (0.0, 0.01, 0.49, 0.5), (-0.01, 0.51)),
        ("interval_level", (0.8, 0.81, 0.98, 0.99), (0.79, 0.991)),
        ("resamples", (1000, 1001, 19_999, 20_000), (999, 20_001)),
        ("seed", (0, 1, 2**31 - 1), (-1, 2**31)),
    ],
)
def test_the_range_of_each_number(
    name: str, good: tuple[float, ...], bad: tuple[float, ...]
) -> None:
    for value in good:
        assert getattr(policy(**{name: value}).content, name) == value
    for value in bad:
        with pytest.raises(Refused, match=name):
            policy(**{name: value})


@pytest.mark.parametrize(
    ("part", "name", "good", "bad"),
    [
        ("quality", "max_regression", (0.0, 1.0), (-0.01, 1.01)),
        ("quality", "min_value", (0.0, 1.0), (-0.01, 1.01)),
        ("latency", "max_p95_ratio", (1.0, 1.01, 100.0), (0.99, 100.1)),
        ("latency", "max_p95_ms", (0.1, 3_600_000.0), (0.0, 3_600_000.1)),
    ],
)
def test_the_range_of_each_threshold(
    part: str, name: str, good: tuple[float, ...], bad: tuple[float, ...]
) -> None:
    def made(value: float) -> dict[str, Any]:
        rule = {name: value}
        return {part: [{"metric": "m"} | rule] if part == "quality" else rule}

    for value in good:
        policy(**made(value))
    for value in bad:
        with pytest.raises(Refused, match=name):
            policy(**made(value))


def test_the_hash_is_of_the_meaning_and_not_of_the_layout(tmp_path: Path) -> None:
    value = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    other = tmp_path / "p.json"
    text = json.dumps(dict(reversed(value.items())), indent=3)
    other.write_bytes(text.replace("\n", "\r\n").encode())
    assert load_policy(other).sha256 == load_policy(EXAMPLE).sha256
    other.write_text(json.dumps(value | {"seed": 1}), encoding="utf-8")
    assert load_policy(other).sha256 != load_policy(EXAMPLE).sha256


def test_a_repeated_key_and_a_file_that_is_too_large_are_refused(tmp_path: Path) -> None:
    path = tmp_path / "p.json"
    path.write_text('{"format":"driftwatch-policy/1","format":"x"}', encoding="utf-8")
    with pytest.raises(Refused, match="not valid JSON"):
        load_policy(path)
    path.write_text(" " * (MAX_POLICY_BYTES + 1), encoding="utf-8")
    with pytest.raises(Refused, match="larger than"):
        load_policy(path)
