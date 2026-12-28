"""Which events belong to a sample (A6-D13). Anybody with the ids can repeat it."""

import hashlib
from typing import Final

_DIGITS: Final = 8


def rank(seed: str, event_id: str) -> str:
    """The order of the events. The SQL of the store calculates the same."""
    return hashlib.sha256(f"{seed}:{event_id}".encode()).hexdigest()


def threshold(rate: float) -> str:
    """An event is in the sample if its rank is below this text."""
    if rate >= 1:
        return "g"  # Behind every hexadecimal digit.
    return f"{int(rate * 16**_DIGITS):0{_DIGITS}x}"


def sampled(seed: str, event_id: str, rate: float) -> bool:
    return rank(seed, event_id) < threshold(rate)
