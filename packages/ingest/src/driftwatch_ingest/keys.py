"""Redis key names, all derived from one prefix (ADR-0018 D8)."""

from dataclasses import dataclass
from typing import Self

GROUP = "workers"
# Not a valid project_id (it must start with a letter or digit), so it cannot collide with one.
LOCAL_PROJECT = "_local"


@dataclass(frozen=True, slots=True)
class StreamKeys:
    """Every Redis key the API and the worker use."""

    events: str
    dead: str
    stats: str
    attempts: str
    rate_prefix: str

    @classmethod
    def from_prefix(cls, prefix: str) -> Self:
        return cls(
            events=f"{prefix}:events",
            dead=f"{prefix}:events:dead",
            stats=f"{prefix}:stats",
            attempts=f"{prefix}:attempts",
            rate_prefix=f"{prefix}:rate",
        )

    def rate(self, project: str, second: int) -> str:
        """The counter for one project in one wall-clock second."""
        return f"{self.rate_prefix}:{project}:{second}"
