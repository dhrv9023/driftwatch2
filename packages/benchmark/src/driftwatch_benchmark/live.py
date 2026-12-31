"""The timetable of a live session and what makes it invalid (PREREGISTRATION section 9).

Pure code: the session itself is ``scripts/benchmark_live.py``. All faults of a split share one
baseline and follow each other in blocks; a block is one run in the records.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Final

from driftwatch_benchmark.records import Reason, planned, run_seed
from driftwatch_benchmark.schema import Scenario, Split

ALIGN_S: Final = 600  # Blocks begin where a window of every detector begins.
WARM_UP: Final = timedelta(minutes=2)
MAX_GAP_S: Final = 120.0
BASELINE: Final[dict[Split, timedelta]] = {
    "calibration": timedelta(minutes=10),
    "held_out": timedelta(minutes=20),
}
QUIET: Final = timedelta(minutes=30)  # The held-out block without a fault.
BLOCK: Final[dict[Split, timedelta]] = {
    "calibration": timedelta(minutes=20),
    "held_out": timedelta(minutes=30),
}
CLEAN: Final = timedelta(minutes=10)  # At the begin of every block with a fault.
DELAY_S: Final = (60, 240)  # Held-out only: the start is drawn between the two, after CLEAN.


@dataclass(frozen=True, slots=True)
class Block:
    scenario: Scenario
    level: float | str | None
    expected: bool
    repeat: int
    seed: str
    start: datetime
    end: datetime
    fault_start: datetime | None

    def faulty(self, moment: datetime) -> bool:
        return self.fault_start is not None and self.fault_start <= moment < self.end


@dataclass(frozen=True, slots=True)
class Course:
    baseline_start: datetime
    baseline_end: datetime
    blocks: tuple[Block, ...]

    @property
    def end(self) -> datetime:
        return self.blocks[-1].end


def aligned(moment: datetime) -> datetime:
    """The first multiple of ten minutes that is not before ``moment``."""
    return datetime.fromtimestamp(-(-moment.timestamp() // ALIGN_S) * ALIGN_S, UTC)


def course(scenarios: Sequence[Scenario], split: Split, now: datetime) -> Course:
    """The scenarios in their order, which is the order of their priority. A calibration has no
    block without a fault: each of its blocks begins with ten healthy minutes."""
    begin = aligned(now + WARM_UP)
    at = begin + BASELINE[split]
    blocks = []
    for scenario in scenarios:
        if split == "calibration" and scenario.fault is None:
            continue
        for level, expected, repeat in planned(scenario, split):
            shown = float(level) if isinstance(level, int | float) else level
            seed = run_seed(scenario.seed, split, scenario, shown, repeat)
            length, start = QUIET, None
            if scenario.fault is not None:
                length, start = BLOCK[split], at + CLEAN
                if split == "held_out":
                    chance = random.Random(f"{seed}:start")  # noqa: S311 - not a secret
                    start += timedelta(seconds=chance.randint(*DELAY_S))
            blocks.append(Block(scenario, shown, expected, repeat, seed, at, at + length, start))
            at += length
    return Course(begin, begin + BASELINE[split], tuple(blocks))


def reasons(
    *, longest_gap_s: float, on_mains: bool, foreign_model: bool, same_digests: bool,
    services_up: bool,
) -> list[Reason]:  # fmt: skip
    """Why a session does not count. No detection is looked at."""
    found: list[tuple[Reason, bool]] = [
        ("computer_slept", longest_gap_s > MAX_GAP_S),
        ("mains_lost", not on_mains),
        ("foreign_model", foreign_model),
        ("model_changed", not same_digests),
        ("service_failed", not services_up),
    ]
    return [name for name, wrong in found if wrong]


LEAST_MEMORY_MB: Final = 4096.0
LEAST_DISK_GB: Final = 10.0
MOST_LOAD: Final = 0.15


def not_ready(
    *, memory_mb: float, disk_gb: float, load: float, on_mains: bool, containers: int, models: int,
) -> list[str]:  # fmt: skip
    """The rule for the start of a part. An empty list: it may start."""
    found = [
        ("less than 4 GB of memory free", memory_mb < LEAST_MEMORY_MB),
        ("less than 10 GB of disk free", disk_gb < LEAST_DISK_GB),
        ("mean processor load above 15 %", load > MOST_LOAD),
        ("not on mains power", not on_mains),
        ("a container is running", containers > 0),
        ("a model is loaded", models > 0),
    ]
    return [text for text, wrong in found if wrong]
