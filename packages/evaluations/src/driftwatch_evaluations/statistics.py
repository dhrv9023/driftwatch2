"""The figures of a judge validation (docs/phase-5/JUDGE-VALIDATION.md sections 4 and 5)."""

import math
import random
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Final

from driftwatch_evaluations.dataset import CATEGORIES, Category, JudgeItem
from driftwatch_evaluations.judge import Status

Z95: Final = 1.959963984540054
DRAWS: Final = 10_000
SEED: Final = 20261227
MIN_LABELLED: Final = 80
MIN_PER_CLASS: Final = 30
MAX_UNSURE: Final = 15


@dataclass(frozen=True, slots=True)
class Scored:
    """One labelled item with the judge's verdict. No verdict counts as wrong."""

    question_id: str
    label: Category
    verdict: Category | None

    @property
    def positive(self) -> bool:
        return self.label == "supported"

    @property
    def right(self) -> bool:
        """``supported`` against the rest. Without a verdict an item is always wrong."""
        return self.verdict is not None and (self.verdict == "supported") == self.positive


@dataclass(frozen=True, slots=True)
class Minimum:
    name: str
    point: float
    lower: float | None


MINIMUMS: Final = (
    Minimum("accuracy", 0.80, 0.70),
    Minimum("specificity", 0.80, 0.65),
    Minimum("recall", 0.70, None),
)


def majority(verdicts: Sequence[Category | None]) -> Category | None:
    """The category that more than half of the passes gave, else None."""
    if not verdicts:
        return None
    best, count = Counter(verdicts).most_common(1)[0]
    return best if count * 2 > len(verdicts) else None


def wilson(hits: int, total: int) -> tuple[float, float]:
    """The 95 % Wilson interval of a share."""
    if total == 0:
        return 0.0, 1.0
    share, square = hits / total, Z95 * Z95
    middle = share + square / (2 * total)
    spread = Z95 * math.sqrt(share * (1 - share) / total + square / (4 * total * total))
    scale = 1 + square / total
    return max(0.0, (middle - spread) / scale), min(1.0, (middle + spread) / scale)


def bootstrap(
    items: Sequence[Scored], counts: Callable[[Scored], tuple[int, int]]
) -> tuple[float, float] | None:
    """Percentile interval over questions: the claims of one question share their passages.

    ``counts`` gives (hits, total) of one item. A draw in which nothing is counted is left out.
    """
    groups: dict[str, tuple[int, int]] = {}
    for item in items:
        hits, total = counts(item)
        before = groups.get(item.question_id, (0, 0))
        groups[item.question_id] = before[0] + hits, before[1] + total
    pairs = [groups[key] for key in sorted(groups)]
    if not pairs:
        return None
    draw = random.Random(SEED)  # noqa: S311 - statistics, not security
    shares = []
    for _ in range(DRAWS):
        chosen = draw.choices(pairs, k=len(pairs))
        total = sum(pair[1] for pair in chosen)
        if total:
            shares.append(sum(pair[0] for pair in chosen) / total)
    if not shares:
        return None
    shares.sort()
    return _percentile(shares, 0.025), _percentile(shares, 0.975)


def _percentile(ordered: Sequence[float], share: float) -> float:
    place = share * (len(ordered) - 1)
    low = math.floor(place)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (place - low)


def _metric(items: Sequence[Scored]) -> dict[str, Any]:
    """Accuracy, specificity and recall are all a share of right items in a part of the set."""
    hits, total = sum(item.right for item in items), len(items)
    exact = wilson(hits, total)
    drawn = bootstrap(items, lambda item: (int(item.right), 1))
    lower = min(exact[0], drawn[0]) if drawn else exact[0]
    upper = max(exact[1], drawn[1]) if drawn else exact[1]
    return {
        "hits": hits,
        "total": total,
        "value": hits / total if total else None,
        "wilson": list(exact),
        "bootstrap_over_questions": list(drawn) if drawn else None,
        "lower": lower,
        "upper": upper,
    }


def scored(items: Sequence[JudgeItem], rows: Sequence[dict[str, Any]]) -> tuple[list[Scored], int]:
    """The verdict of the majority for each labelled item, and the number of ``unsure`` ones."""
    given: dict[str, list[Category | None]] = {item.item_id: [] for item in items}
    for row in rows:
        given[row["item_id"]].append(row["verdict"])
    found, unsure = [], 0
    for item in items:
        if item.label == "unsure":
            unsure += 1
        else:
            found.append(Scored(item.question_id, item.label, majority(given[item.item_id])))
    return found, unsure


def report(items: Sequence[Scored], unsure: int) -> dict[str, Any]:
    """Every figure with its counts, and the status by the pre-registered rule."""
    negative = [item for item in items if not item.positive]
    positive = [item for item in items if item.positive]
    metrics = {
        "accuracy": _metric(items),
        "specificity": _metric(negative),
        "recall": _metric(positive),
    }
    matrix = {
        label: {
            str(verdict): sum(i.label == label and i.verdict == verdict for i in items)
            for verdict in (*CATEGORIES, None)
        }
        for label in CATEGORIES
    }
    return {
        "labelled": len(items),
        "unsure": unsure,
        "classes": {label: sum(i.label == label for i in items) for label in CATEGORIES},
        "metrics": metrics,
        "four_category_accuracy": _metric_four(items),
        "confusion_matrix": matrix,
        "per_category": {category: _per_category(items, category) for category in CATEGORIES},
        "without_verdict": sum(i.verdict is None for i in items),
        "status": status(metrics, len(items), len(positive), len(negative), unsure),
        "balanced_accuracy": balanced_accuracy(items),
    }


def balanced_accuracy(items: Sequence[Scored]) -> float | None:
    """The mean of recall and specificity; the score of the model selection."""
    parts = [[i.right for i in items if i.positive is side] for side in (True, False)]
    if not all(parts):
        return None
    return sum(sum(part) / len(part) for part in parts) / 2


def _metric_four(items: Sequence[Scored]) -> dict[str, Any]:
    hits = sum(item.verdict == item.label for item in items)
    return {
        "hits": hits,
        "total": len(items),
        "value": hits / len(items) if items else None,
        "wilson": list(wilson(hits, len(items))),
    }


def _per_category(items: Sequence[Scored], category: Category) -> dict[str, Any]:
    right = sum(i.label == category and i.verdict == category for i in items)
    said = sum(i.verdict == category for i in items)
    there = sum(i.label == category for i in items)
    others = [i for i in items if i.label != category]
    # An item without a verdict is wrong, so it does not count as a true negative.
    negatives = sum(i.verdict is not None and i.verdict != category for i in others)
    return {
        "true_positive": right,
        "said": said,
        "labelled": there,
        "precision": right / said if said else None,
        "recall": right / there if there else None,
        "f1": 2 * right / (said + there) if said + there else None,
        "specificity": negatives / len(others) if others else None,
    }


def status(
    metrics: dict[str, dict[str, Any]], labelled: int, positive: int, negative: int, unsure: int
) -> Status:
    """JUDGE-VALIDATION section 5. Too little data is checked first."""
    if labelled < MIN_LABELLED or min(positive, negative) < MIN_PER_CLASS or unsure > MAX_UNSURE:
        return "INCONCLUSIVE"
    for minimum in MINIMUMS:
        found = metrics[minimum.name]
        if found["value"] is None or found["value"] < minimum.point:
            return "ADVISORY"
        if minimum.lower is not None and found["lower"] < minimum.lower:
            return "ADVISORY"
    return "TRUSTED"
