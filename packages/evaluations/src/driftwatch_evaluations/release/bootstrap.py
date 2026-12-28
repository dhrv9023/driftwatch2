"""Uncertainty of paired differences (gate P6-7, P6-D11), and the exact bounds of a rate.

The cases are resampled, not the repeats: repeats of one case are not independent evidence. Each
rule draws from a stream of its own, named by the seed and the rule, so that adding a rule does
not change the interval of another one. ``random`` gives the same numbers for a seed on every
system and in every process.
"""

import math
import random
from collections.abc import Callable, Sequence

Interval = tuple[float, float]


def percentile(ordered: Sequence[float], share: float) -> float:
    """Linear interpolation between the two nearest values of a sorted sequence."""
    place = share * (len(ordered) - 1)
    low = math.floor(place)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (place - low)


def _interval(drawn: list[float], level: float) -> Interval:
    drawn.sort()
    tail = (1 - level) / 2
    return percentile(drawn, tail), percentile(drawn, 1 - tail)


def _stream(seed: int, name: str) -> random.Random:
    return random.Random(f"{seed}:{name}")  # noqa: S311 - statistics, not security


def mean_interval(
    values: Sequence[float], *, level: float, resamples: int, seed: int, name: str
) -> Interval:
    """Percentile interval of the mean over cases."""
    draw, count = _stream(seed, name), len(values)
    return _interval(
        [math.fsum(draw.choices(values, k=count)) / count for _ in range(resamples)], level
    )


def paired_intervals(
    pairs: Sequence[tuple[Sequence[float], Sequence[float]]],
    figures: Callable[[list[float], list[float]], Sequence[float]],
    *,
    level: float,
    resamples: int,
    seed: int,
    name: str,
) -> list[Interval]:
    """Intervals of ``figures(baseline, candidate)``, where a case brings all its values of both
    arms along. Both lists arrive sorted."""
    draw, count = _stream(seed, name), len(pairs)
    drawn: list[list[float]] = []
    for _ in range(resamples):
        chosen = draw.choices(pairs, k=count)
        one = sorted([value for pair in chosen for value in pair[0]])
        two = sorted([value for pair in chosen for value in pair[1]])
        drawn.append(list(figures(one, two)))
    return [_interval([row[n] for row in drawn], level) for n in range(len(drawn[0]))]


def _at_most(hits: int, total: int, rate: float) -> float:
    """The probability of at most ``hits`` in ``total`` independent trials."""
    return math.fsum(
        math.comb(total, k) * rate**k * (1 - rate) ** (total - k) for k in range(hits + 1)
    )


def _solve(high_at: Callable[[float], bool]) -> float:
    low, high = 0.0, 1.0
    for _ in range(100):
        middle = (low + high) / 2
        if high_at(middle):
            high = middle
        else:
            low = middle
    return (low + high) / 2


def rate_bounds(hits: int, total: int, confidence: float = 0.95) -> Interval:
    """The exact (Clopper-Pearson) lower and upper bounds, each one-sided at ``confidence``."""
    if not 0 <= hits <= total or total == 0:
        raise ValueError("a rate needs trials")
    miss = 1 - confidence
    upper = 1.0 if hits == total else _solve(lambda rate: _at_most(hits, total, rate) < miss)
    lower = 0.0 if hits == 0 else _solve(lambda rate: 1 - _at_most(hits - 1, total, rate) > miss)
    return lower, upper
