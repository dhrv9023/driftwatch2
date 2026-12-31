"""Intervals from the standard library only (P7-D18; docs/benchmark-methodology.md section 7)."""

import math
import random
from collections.abc import Callable, Sequence
from typing import Final

LEVEL: Final = 0.95
RESAMPLES: Final = 10_000
SEED: Final = 20270101
Interval = tuple[float, float]


def _cdf(hits: int, trials: int, rate: float) -> float:
    """P(at most ``hits``) of a binomial distribution."""
    if hits < 0:
        return 0.0
    if hits >= trials or rate <= 0:
        return 1.0
    if rate >= 1:
        return 0.0
    whole = math.lgamma(trials + 1)
    return math.fsum(
        math.exp(
            whole
            - math.lgamma(k + 1)
            - math.lgamma(trials - k + 1)
            + k * math.log(rate)
            + (trials - k) * math.log1p(-rate)
        )
        for k in range(hits + 1)
    )


def _solve(falls_below: Callable[[float], bool]) -> float:
    low, high = 0.0, 1.0
    for _ in range(80):
        middle = (low + high) / 2
        if falls_below(middle):
            high = middle
        else:
            low = middle
    return (low + high) / 2


def exact(hits: int, trials: int) -> Interval | None:
    """The two-sided Clopper-Pearson interval of a share; None without a trial."""
    if trials == 0:
        return None
    if not 0 <= hits <= trials:
        raise ValueError("hits must be between 0 and the number of trials")
    tail = (1 - LEVEL) / 2
    low = 0.0 if hits == 0 else _solve(lambda p: 1 - _cdf(hits - 1, trials, p) > tail)
    high = 1.0 if hits == trials else _solve(lambda p: _cdf(hits, trials, p) < tail)
    return low, high


def median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def median_interval(values: Sequence[float]) -> Interval | None:
    """From order statistics, at least 95 %. None for fewer than 6 values: there is none then."""
    ordered, n = sorted(values), len(values)
    if n < 6:
        return None
    tail = (1 - LEVEL) / 2
    k = max(k for k in range(n // 2) if _cdf(k, n, 0.5) <= tail)
    return ordered[k], ordered[n - 1 - k]


def bootstrap(pairs: Sequence[tuple[int, int]]) -> Interval | None:
    """The percentile interval of sum(n) / sum(d) when whole runs are drawn again.

    ``pairs`` has one (n, d) for each run. A drawn set without a denominator has no value and is
    left out. None for fewer than 2 runs, or if there is no value at all.
    """
    if len(pairs) < 2 or not any(d for _, d in pairs):
        return None
    chance = random.Random(SEED)  # noqa: S311 - resampling, not a secret
    values = []
    for _ in range(RESAMPLES):
        drawn = chance.choices(pairs, k=len(pairs))
        below = sum(d for _, d in drawn)
        if below:
            values.append(sum(n for n, _ in drawn) / below)
    values.sort()
    cut = (1 - LEVEL) / 2 * len(values)
    return values[math.floor(cut)], values[min(len(values) - 1, math.ceil(len(values) - cut) - 1)]
