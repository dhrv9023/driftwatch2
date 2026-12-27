"""The figures of the judge validation against hand-calculated values and the pre-registered rule
(JUDGE-VALIDATION.md sections 4 and 5)."""

from typing import Any

import pytest
from driftwatch_evaluations.dataset import CATEGORIES, Category
from driftwatch_evaluations.statistics import (
    MINIMUMS,
    Scored,
    balanced_accuracy,
    bootstrap,
    majority,
    report,
    wilson,
)


def _items(right_yes: int, wrong_yes: int, right_no: int, wrong_no: int) -> list[Scored]:
    kinds: list[tuple[int, Category, Category]] = [
        (right_yes, "supported", "supported"),
        (wrong_yes, "supported", "unsupported"),
        (right_no, "unsupported", "unsupported"),
        (wrong_no, "unsupported", "supported"),
    ]
    items = [(label, verdict) for count, label, verdict in kinds for _ in range(count)]
    # Spread over 25 questions, so that no question holds one kind only.
    return [Scored(f"q{n % 25}", label, verdict) for n, (label, verdict) in enumerate(items)]


@pytest.mark.parametrize(
    ("hits", "total", "low", "high"),
    [
        (80, 100, 0.7112, 0.8666),
        (0, 10, 0.0, 0.2775),
        (10, 10, 0.7225, 1.0),
        (0, 0, 0.0, 1.0),
    ],
)
def test_wilson(hits: int, total: int, low: float, high: float) -> None:
    assert wilson(hits, total) == pytest.approx((low, high), abs=1e-4)


def test_the_bootstrap_is_repeatable_and_follows_the_questions() -> None:
    # The same share, once spread evenly and once in whole questions that are right or wrong.
    even = [Scored(f"q{n % 20}", "supported", "supported" if n < 60 else None) for n in range(80)]
    lumps = [Scored(f"q{n // 4}", "supported", "supported" if n < 60 else None) for n in range(80)]

    def one(item: Scored) -> tuple[int, int]:
        return int(item.right), 1

    low_even, low_lumps = bootstrap(even, one), bootstrap(lumps, one)
    assert low_even is not None
    assert low_lumps is not None
    assert low_even == (0.75, 0.75)
    assert low_lumps[0] < wilson(60, 80)[0] < 0.75
    assert bootstrap(lumps, one) == low_lumps
    assert bootstrap([], one) is None


@pytest.mark.parametrize(
    ("verdicts", "winner"),
    [
        (["supported", "supported", "unsupported"], "supported"),
        (["supported", "unsupported", "contradicted"], None),
        ([None, None, "supported"], None),
        ([None, "supported", "supported"], "supported"),
        (["supported", "unsupported"], None),
        ([], None),
    ],
)
def test_the_majority_of_the_passes(verdicts: list[Any], winner: str | None) -> None:
    assert majority(verdicts) == winner


def test_an_item_without_a_verdict_is_wrong_in_both_classes() -> None:
    assert not Scored("q", "supported", None).right
    assert not Scored("q", "unsupported", None).right
    # Two kinds of "not supported" are the same side of the binding question.
    assert Scored("q", "unsupported", "contradicted").right


@pytest.mark.parametrize(
    ("counts", "unsure", "expected"),
    [
        ((45, 5, 45, 5), 0, "TRUSTED"),
        ((50, 0, 40, 10), 0, "TRUSTED"),
        ((50, 0, 39, 11), 0, "ADVISORY"),  # specificity 0.78
        ((34, 16, 50, 0), 0, "ADVISORY"),  # recall 0.68
        ((38, 12, 41, 9), 0, "ADVISORY"),  # accuracy 0.79
        ((45, 5, 45, 5), 15, "TRUSTED"),
        ((45, 5, 45, 5), 16, "INCONCLUSIVE"),
        ((30, 0, 49, 0), 0, "INCONCLUSIVE"),  # 79 items
        ((30, 0, 50, 0), 0, "TRUSTED"),
        ((29, 0, 71, 0), 0, "INCONCLUSIVE"),  # one class below 30
        ((0, 0, 0, 0), 0, "INCONCLUSIVE"),
    ],
)
def test_the_status_follows_the_pre_registered_rule(
    counts: tuple[int, int, int, int], unsure: int, expected: str
) -> None:
    assert report(_items(*counts), unsure)["status"] == expected


def test_a_good_point_estimate_with_a_low_bound_is_not_enough() -> None:
    # Specificity 24 of 30 = 0.80, but its Wilson bound is 0.627.
    found = report(_items(60, 0, 24, 6), 0)
    assert found["metrics"]["specificity"]["value"] == 0.8
    assert found["metrics"]["specificity"]["lower"] < 0.65
    assert found["status"] == "ADVISORY"


def test_the_minimums_are_the_registered_ones() -> None:
    assert [(m.name, m.point, m.lower) for m in MINIMUMS] == [
        ("accuracy", 0.80, 0.70),
        ("specificity", 0.80, 0.65),
        ("recall", 0.70, None),
    ]


def test_every_figure_of_the_report_by_hand() -> None:
    items = [
        Scored("a", "supported", "supported"),
        Scored("a", "supported", "contradicted"),
        Scored("b", "contradicted", "contradicted"),
        Scored("b", "contradicted", None),
        Scored("c", "unsupported", "supported"),
    ]
    found = report(items, 2)
    assert (found["labelled"], found["unsure"], found["without_verdict"]) == (5, 2, 1)
    assert found["metrics"]["accuracy"]["hits"] == 2
    assert found["metrics"]["recall"]["value"] == 0.5
    assert found["metrics"]["specificity"]["value"] == pytest.approx(1 / 3)
    assert found["four_category_accuracy"]["hits"] == 2
    assert found["confusion_matrix"]["contradicted"] == {
        "supported": 0,
        "contradicted": 1,
        "unsupported": 0,
        "insufficient_context": 0,
        "None": 1,
    }
    assert sum(sum(row.values()) for row in found["confusion_matrix"].values()) == 5
    contradicted = found["per_category"]["contradicted"]
    assert contradicted["precision"] == 0.5
    assert contradicted["recall"] == 0.5
    assert contradicted["f1"] == 0.5
    assert contradicted["specificity"] == pytest.approx(2 / 3)
    nothing = found["per_category"]["insufficient_context"]
    assert (nothing["precision"], nothing["recall"], nothing["f1"]) == (None, None, None)
    assert set(found["classes"]) == set(CATEGORIES)


def test_balanced_accuracy_needs_both_classes() -> None:
    assert balanced_accuracy(_items(3, 1, 1, 1)) == pytest.approx((0.75 + 0.5) / 2)
    assert balanced_accuracy(_items(3, 1, 0, 0)) is None
