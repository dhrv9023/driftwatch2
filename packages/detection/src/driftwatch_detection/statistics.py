"""The figures of the detectors, from the standard library only (A6-D11)."""

import math
from collections.abc import Sequence
from typing import Final, Literal

PLACES: Final = 9  # Rounded before a comparison: 0.67 - 0.47 is not 0.2 in binary.


def median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return ordered[middle - 1] / 2 + ordered[middle] / 2  # Halved first: no overflow.


def percentile(values: Sequence[float], share: float) -> float:
    """The smallest value that at least ``share`` of the values do not exceed."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def mean(values: Sequence[float]) -> float:
    return math.fsum(values) / len(values)


def rank_test(
    window: Sequence[float], baseline: Sequence[float], side: Literal["higher", "lower"]
) -> float:
    """One-sided p-value of the Mann-Whitney test: normal approximation, ties, continuity.

    Small if the values of the window tend to lie on ``side`` of the baseline's. 1.0 if all
    values are equal: nothing speaks for a difference.
    """
    n, m = len(window), len(baseline)
    total = n + m
    merged = sorted([(value, True) for value in window] + [(value, False) for value in baseline])
    ranks, ties, start = 0.0, 0, 0
    while start < total:
        end = start
        while end < total and merged[end][0] == merged[start][0]:
            end += 1
        size = end - start
        ranks += (start + 1 + end) / 2 * sum(mine for _, mine in merged[start:end])
        ties += size**3 - size
        start = end
    u = ranks - n * (n + 1) / 2
    spread = n * m / 12 * ((total + 1) - ties / (total * (total - 1)))
    if spread <= 0:
        return 1.0
    distance = u - n * m / 2 if side == "higher" else n * m / 2 - u
    return math.erfc((distance - 0.5) / math.sqrt(2 * spread)) / 2


def upper_bound(hits: int, trials: int, level: float = 0.95) -> float:
    """The exact (Clopper-Pearson) one-sided upper bound of a rate."""
    if not 0 <= hits <= trials or trials == 0:
        raise ValueError("hits must be between 0 and a positive number of trials")
    if hits == trials:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(100):
        middle = (low + high) / 2
        # P(at most ``hits``) falls while the rate grows.
        if _at_most(hits, trials, middle) > 1 - level:
            low = middle
        else:
            high = middle
    return high


def _at_most(hits: int, trials: int, rate: float) -> float:
    if rate in (0.0, 1.0):
        return 1.0 if rate == 0.0 else 0.0
    return math.fsum(
        math.exp(
            math.lgamma(trials + 1)
            - math.lgamma(k + 1)
            - math.lgamma(trials - k + 1)
            + k * math.log(rate)
            + (trials - k) * math.log1p(-rate)
        )
        for k in range(hits + 1)
    )
