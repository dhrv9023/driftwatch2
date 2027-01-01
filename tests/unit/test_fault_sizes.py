"""The exact size of every injected fault of scenarios 1 to 6 and 9 (audit finding B-5).

The values are written out here a second time, as the pre-registration fixed them before any code
(commit f563443), and are not read from the files that they check. A fault of another size would
leave every other test green and would change what each result means.
"""

import importlib
import random
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any, Final

import pytest
from benchmark_support import T0, made
from benchmark_support import scenario as example
from driftwatch_benchmark import live
from driftwatch_benchmark.schema import Scenario, load_scenario, load_set
from driftwatch_cli import benchmark_traffic as traffic
from driftwatch_cli.benchmark_faults import FaultyProvider, Switch
from driftwatch_evaluations.files import file_hash, read_text
from driftwatch_providers import ChatResult, StubProvider, Usage

ROOT: Final = Path(__file__).parents[2]
PRE_REGISTRATION: Final = ROOT / "docs" / "phase-7" / "PREREGISTRATION.md"
PRE_REGISTERED: Final = "9404ef8b1184df9cf86673216a48d3579d40603882d6e811ae86254ceff3b654"
Level = float | str

FACTORS: Final[dict[Level, bool]] = {1.1: False, 1.25: False, 1.5: True, 2.0: True, 3.0: True}
SHARES: Final[dict[Level, bool]] = {0.1: False, 0.25: False, 0.5: True, 0.75: True, 1.0: True}
GROUNDED: Final[dict[Level, bool]] = {
    0.1: False, 0.2: False, 0.3: False, 0.4: False, 0.5: True, 0.75: True,
}  # fmt: skip
DELAYS: Final[dict[Level, bool]] = {
    50.0: False, 150.0: False, 300.0: False, 450.0: True, 700.0: True, 1400.0: True,
}  # fmt: skip
PROMPTS: Final[dict[Level, bool]] = {"degraded": True, "degraded-2": True}
# Scenario -> (number in the roadmap, fault, unit, {level: meant to be found}).
Row = tuple[int, str | None, str | None, dict[Level, bool]]
VIRTUAL: Final[dict[str, Row]] = {
    "prompt-regression": (1, "prompt_regression", "prompt", PROMPTS),
    "retrieval-degradation": (2, "retrieval_degradation", "share", SHARES),
    "weaker-model-stub": (3, "weaker_model", "share", SHARES),
    "groundedness-regression": (4, "groundedness_regression", "share", GROUNDED),
    "token-increase-input": (5, "token_increase_input", "factor", FACTORS),
    "token-increase-output": (5, "token_increase_output", "factor", FACTORS),
    "latency-increase": (6, "latency_increase", "ms", DELAYS),
    "no-fault": (9, None, None, {}),
    "no-fault-synthetic": (9, None, None, {}),
}
LIVE: Final[dict[str, Row]] = {
    "live-no-fault": (9, None, None, {}),
    "live-latency-increase": (6, "latency_increase", "ms", {700.0: True}),
    "live-token-increase": (5, "token_increase", "factor", {2.0: True}),
    "live-retrieval-degradation": (2, "retrieval_degradation", "share", {1.0: True}),
    "live-prompt-regression": (1, "prompt_regression", "prompt", PROMPTS),
}
PHASE_6: Final = "docs/evidence/phase-6/"
RECORDED: Final = [
    (f"{PHASE_6}release-v2/m2-degraded-2/saved-run.json", ("baseline", "repeat")),
    (f"{PHASE_6}release-v2/m3-reworded/saved-run.json", ("baseline", "repeat")),
]
CHANGED: Final = {
    "degraded": (f"{PHASE_6}release/i2-degraded/saved-run.json", ("candidate",)),
    "degraded-2": (f"{PHASE_6}release-v2/m2-degraded-2/saved-run.json", ("candidate",)),
}
PROMPT_FILES: Final = {
    "degraded": "8e078394e1c63aacaa442297e8f76ea6a999e752de0342c30810e28340df1437",
    "degraded-2": "ce1d51d37e178057ebeb443734862aaed755205171cddecab79e8e6cd69aea61",
}


def _scenario(name: str) -> Scenario:
    return load_scenario(ROOT / "benchmarks" / "scenarios" / f"{name}-1.json")


# ----- what the scenario files say


@pytest.mark.parametrize("name", [*VIRTUAL, *LIVE])
def test_levels_are_the_pre_registered_ones(name: str) -> None:
    _, fault, unit, levels = (VIRTUAL | LIVE)[name]
    found = _scenario(name).fault
    if fault is None:
        assert found is None
        return
    assert found is not None
    assert (found.type, found.unit, found.harmful) == (fault, unit, True)
    assert [(one.level, one.expected) for one in found.levels] == list(levels.items())


@pytest.mark.parametrize("name", [*VIRTUAL, *LIVE])
def test_time_and_amount_of_traffic_are_the_pre_registered_ones(name: str) -> None:
    time = _scenario(name).timeline
    fault = (VIRTUAL | LIVE)[name][1] is not None
    if name in VIRTUAL:
        assert (time.requests_per_minute, time.baseline_s, time.watch_s) == (12, 1800, 4800)
        limits: tuple[int | None, int | None] = (1800, 2400) if fault else (None, None)
    else:
        assert (time.requests_per_minute, time.baseline_s, time.watch_s) == (30, 1200, 1800)
        limits = (660, 840) if fault else (None, None)
    assert (time.fault_earliest_s, time.fault_latest_s, time.fault_length_s) == (*limits, None)


def test_every_scenario_of_the_sets_is_pinned_here() -> None:
    """A new scenario of these sets has to be written down here too."""
    names = {
        one.scenario_id
        for file in ("fixture-1.json", "synthetic-1.json", "live-1.json")
        for one in load_set(ROOT / "benchmarks" / file)[1]
    }
    assert names == {*VIRTUAL, *LIVE, "benign-question-mix"}
    assert {row[0] for row in VIRTUAL.values()} == {1, 2, 3, 4, 5, 6, 9}


def test_the_values_here_are_those_of_the_pre_registration() -> None:
    assert file_hash(PRE_REGISTRATION) == PRE_REGISTERED
    text = read_text(PRE_REGISTRATION)
    lines = {line.split("`")[1]: line for line in text.splitlines() if line.startswith("| `")}
    for name, (_, _, unit, levels) in VIRTUAL.items():
        if unit is None:
            continue
        form = {"ms": "{:,.0f}", "prompt": "`{}`"}.get(unit, "{:.2f}")
        shown = [form.format(level) for level in levels]
        cell = lines[name].split("|")[3]
        places = [cell.index(one) for one in shown]
        assert places == sorted(places) and len(set(places)) == len(levels), name
        if unit != "prompt":  # And the cell has no other number.
            assert sum(c.isdigit() for c in cell) == sum(c.isdigit() for c in "".join(shown))
    assert "700 ms added to each chat call" in text
    assert "reported use of the model doubled, input and output" in text


@pytest.mark.parametrize(
    "name", ["prompt-regression", *(n for n, r in VIRTUAL.items() if r[0] > 3)]
)
def test_recorded_answers_come_from_the_named_runs(name: str) -> None:
    given = _scenario(name).injection
    sources = [(one.file, tuple(one.arms)) for one in given.sources]
    assert sources == ([] if name == "no-fault-synthetic" else RECORDED)
    changed = {level: (one.file, tuple(one.arms)) for level, one in given.changed.items()}
    assert changed == (CHANGED if name == "prompt-regression" else {})


@pytest.mark.parametrize("name", PROMPT_FILES)
def test_degraded_prompts_are_the_ones_of_phase_6(name: str) -> None:
    assert file_hash(ROOT / "release" / "prompts" / f"{name}.json") == PROMPT_FILES[name]


# ----- what the code does with a level


class Draw(random.Random):
    """Gives one chosen number, and keeps the limits that it was asked for."""

    def __init__(self, value: float) -> None:
        super().__init__(0)
        self.value, self.asked = value, list[tuple[float, float]]()

    def random(self) -> float:
        return self.value

    def uniform(self, a: float, b: float) -> float:
        self.asked.append((a, b))
        return a

    def randint(self, a: int, b: int) -> int:
        self.asked.append((a, b))
        return a


ANSWER: Final = traffic.Answer(1000.0, 1000, 1000, 2, 3)
AS_BEFORE: Final = {"duration_ms": 1000.0, "input_tokens": 1000, "output_tokens": 1000,
                    "supported": 2, "statements": 3, "fits": True, "error": None}  # fmt: skip


def _after(fault: str, level: float, draw: float = 0.0) -> dict[str, Any]:
    """The fields that the fault changed."""
    found = traffic.changed(ANSWER, fault, level, Draw(draw))
    return {name: getattr(found, name) for name, old in AS_BEFORE.items()
            if getattr(found, name) != old}  # fmt: skip


@pytest.mark.parametrize("level", DELAYS)
def test_delay_is_added_in_full(level: float) -> None:
    assert _after("latency_increase", level) == {"duration_ms": 1000.0 + level}


@pytest.mark.parametrize("level", FACTORS)
def test_tokens_are_multiplied_by_the_factor(level: float) -> None:
    times = {1.1: 1100, 1.25: 1250, 1.5: 1500, 2.0: 2000, 3.0: 3000}[level]
    assert _after("token_increase_input", level) == {"input_tokens": times}
    assert _after("token_increase_output", level) == {"output_tokens": times}


@pytest.mark.parametrize("level", sorted({*SHARES, *GROUNDED}, key=float))
@pytest.mark.parametrize(
    "fault", ["groundedness_regression", "weaker_model", "retrieval_degradation"]
)
def test_share_is_hit_exactly_below_the_level(fault: str, level: float) -> None:
    hit = {"fits": False} if fault == "retrieval_degradation" else {"supported": 0}
    assert _after(fault, level, draw=level - 1e-9) == hit
    assert _after(fault, level, draw=level) == {}


def test_made_up_requests_are_the_pre_registered_ones() -> None:
    """Scenario 9 without recorded answers, and what scenarios 2 and 3 start from."""
    draw = Draw(0.80 - 1e-9)
    good = traffic._made_up(draw)
    assert draw.asked == [(500, 850), (700, 1100), (25, 60)]
    assert (good.supported, good.statements, good.fits, good.error) == (1, 1, True, None)
    assert traffic._made_up(Draw(0.80)).supported == 0


def test_fault_acts_from_its_start_to_its_end_and_on_every_request() -> None:
    """One request in ten left out, or a start that is late by one window, would show here."""
    chosen = made(example())
    assert chosen.fault is not None
    course = traffic.plan(chosen, "s", T0)
    assert course.fault_start is not None and course.fault_end is not None
    assert course.fault_end == course.watch_end
    pool = {f"q{n}": [traffic.Answer(1.0, 1, 1, 1, 1)] for n in range(4)}
    found = traffic.requests(chosen, 700.0, "s", course, pool, None)
    assert [r.answer.duration_ms for r in found] == [
        701.0 if course.fault_start <= r.at < course.fault_end else 1.0 for r in found
    ]


# ----- live


class Chat(StubProvider):
    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        return ChatResult("{}", Usage(100, 9), "stop")


@pytest.mark.skipif(sys.platform != "win32", reason="the live script runs on Windows only")
@pytest.mark.parametrize("name", LIVE)
def test_live_session_injects_exactly_the_level(name: str) -> None:
    session: Any = object.__new__(importlib.import_module("benchmark_live").Session)
    session.switch = Switch()
    session.pipelines = {"baseline": "b", "degraded": "d", "degraded-2": "d2"}
    session.vectors = [(0.0,), (1.0,), (2.0,)]
    slept: list[float] = []
    provider = FaultyProvider(Chat(), session.switch, slept.append)
    chosen, start = _scenario(name), T0 + timedelta(minutes=10)
    levels: list[Level | None] = [*LIVE[name][3]]
    for level in levels or [None]:
        block = live.Block(
            chosen, level, True, 1, "s", T0, T0 + timedelta(minutes=30),
            start if chosen.fault else None,
        )  # fmt: skip
        for at, faulty in (
            (start - timedelta(seconds=1), False),
            (start, chosen.fault is not None),
        ):
            slept.clear()
            pipeline = session._set(block, at, 2)
            usage = provider.chat("", "", {}).usage
            kind = LIVE[name][1] if faulty else None
            assert pipeline == ({"degraded": "d", "degraded-2": "d2"}[str(level)]
                                if kind == "prompt_regression" else "b")  # fmt: skip
            assert slept == ([0.7] if kind == "latency_increase" else [])
            assert usage == (Usage(200, 18) if kind == "token_increase" else Usage(100, 9))
            # The passages of the next question of the split; after the last comes the first.
            wanted = (0.0,) if kind == "retrieval_degradation" else None
            assert session.switch.other_vector == wanted
