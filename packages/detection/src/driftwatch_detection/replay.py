"""The injection of Phase 6A (A6-D27): recorded observations again, changed by a known amount.

For tests, the sweep and the proof. The runner never calls it. It is not the scenario schema or
the runner of Phase 7.
"""

import random
from collections.abc import Sequence
from datetime import datetime, timedelta

from driftwatch_detection.detectors import Measured, Point


def scaled(values: Sequence[float], factor: float) -> list[float]:
    """Durations or token counts, times a factor."""
    return [value * factor for value in values]


def ungrounded(scores: Sequence[float], share: float, seed: str) -> list[float]:
    """A share of the scores becomes 0, chosen with the seed."""
    chosen = random.Random(seed).sample(range(len(scores)), round(share * len(scores)))  # noqa: S311 - a simulation
    lost = set(chosen)
    return [0.0 if place in lost else score for place, score in enumerate(scores)]


def spread(values: Sequence[float], start: datetime, length: timedelta) -> Measured:
    """The values as observations at equal distances over a period."""
    points = tuple(
        Point(value, start + length * number / len(values), f"e{number:05}", f"r{number:05}")
        for number, value in enumerate(values)
    )
    return Measured(len(points), len(points), points)
