"""What one run of a scenario left behind, and the file that keeps the runs of a set (P7-D5).

A record holds identifiers, versions, hashes, seeds, counts, states and times. Every record has a
hash over all of it, and so has the file. Both are checked whenever a file is read (AR-22). The
hashes have no key: a person who changes a file and its hashes is found by the Git history only.
"""

from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Final, Literal, Self

from driftwatch_evaluations.files import Refused, parse_json, read_text, value_hash
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, model_validator

from driftwatch_benchmark.schema import MAX_REPEATS, Id, Kind, Name, Scenario, Sha256, Split

MAX_RUNS: Final = 5000
MAX_WINDOWS: Final = 2000
State = Literal["ok", "detected", "insufficient_data", "not_evaluable"]
Reason = Literal[
    "process_failed", "database_failed", "service_failed", "computer_slept", "mains_lost",
    "foreign_model", "model_changed",
]  # fmt: skip


class _Model(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", hide_input_in_errors=True, allow_inf_nan=False
    )


class Series(_Model):
    """The final states of one detector, window by window, without a gap."""

    first: AwareDatetime
    length_s: Annotated[int, Field(ge=60, le=86_400)]
    states: Annotated[list[State], Field(max_length=MAX_WINDOWS)]

    def windows(self) -> list[tuple[datetime, datetime, State]]:
        step = timedelta(seconds=self.length_s)
        return [
            (self.first + n * step, self.first + (n + 1) * step, s)
            for n, s in enumerate(self.states)
        ]


class Alert(_Model):
    detector: Name
    severity: Literal["warning", "critical"]
    window_start: AwareDatetime
    window_end: AwareDatetime
    created_at: AwareDatetime  # From the alert store.


class RunRecord(_Model):
    scenario_id: Id
    scenario_version: Annotated[str, Field(max_length=6)]
    scenario_sha256: Sha256
    kind: Kind
    split: Split
    level: float | Name | None
    expected: bool
    harmful: bool
    repeat: Annotated[int, Field(ge=1, le=MAX_REPEATS)]
    attempt: Annotated[int, Field(ge=1, le=2)] = 1
    seed: Sha256
    clock: Literal["virtual", "wall"]
    baseline_start: AwareDatetime
    baseline_end: AwareDatetime
    watch_start: AwareDatetime
    watch_end: AwareDatetime
    fault_start: AwareDatetime | None
    fault_end: AwareDatetime | None
    requests: Annotated[int, Field(ge=0)]
    failed_requests: Annotated[int, Field(ge=0)] = 0
    configurations: dict[Name, Sha256]
    series: dict[Name, Series]
    alerts: Annotated[list[Alert], Field(max_length=MAX_WINDOWS)]
    invalid: Annotated[list[Reason], Field(max_length=7)] = []

    @model_validator(mode="after")
    def _in_order(self) -> Self:
        fault = (self.fault_start, self.fault_end)
        times = [self.baseline_start, self.baseline_end, self.watch_start]
        times += [t for t in fault if t is not None] + [self.watch_end]
        if times != sorted(times) or fault.count(None) == 1:
            raise ValueError("the times are not in order")
        return self

    @property
    def name(self) -> str:
        return f"{self.scenario_id}@{self.scenario_version}"

    @property
    def valid(self) -> bool:
        return not self.invalid


def run_seed(prefix: str, split: str, s: Scenario, level: object, repeat: int) -> str:
    """The seed of one run (PREREGISTRATION section 4). The two splits never share one."""
    shown = f"{level:g}" if isinstance(level, int | float) else str(level)
    return value_hash([prefix, split, s.scenario_id, s.scenario_version, shown, repeat])


def planned(scenario: Scenario, split: Split) -> list[tuple[float | str | None, bool, int]]:
    """(level, expected, repeat) of every run that a split needs. A missing one is a gap."""
    levels: list[tuple[float | str | None, bool]] = [(None, False)]
    if scenario.fault is not None:
        levels = [(level.level, level.expected) for level in scenario.fault.levels]
    repeats = getattr(scenario.repeats, split)
    return [(*level, n) for level in levels for n in range(1, repeats + 1)]


FORMAT: Final = "driftwatch-benchmark-result/1"


class Header(_Model):
    """Everything about a result except its runs."""

    run_id: Annotated[str, Field(pattern=r"^bench-[0-9a-f]{12}$")]
    kind: Kind
    split: Split
    set_id: Id
    set_version: Annotated[str, Field(max_length=6)]
    set_sha256: Sha256
    commit: Annotated[str, Field(pattern=r"^([0-9a-f]{7,40}(\+changes)?|unknown)$")]
    engine_sha256: Sha256
    freeze_sha256: Sha256 | None
    planned_runs: Annotated[int, Field(ge=1, le=MAX_RUNS)]
    controls: bool
    drafts_note: Annotated[str, Field(max_length=300)]


class Result(_Model):
    header: Header
    scenarios: list[Scenario]
    runs: Annotated[list[RunRecord], Field(max_length=MAX_RUNS)]

    @model_validator(mode="after")
    def _belongs_together(self) -> Self:
        known = {s.name: s for s in self.scenarios}
        for run in self.runs:
            scenario = known.get(run.name)
            if scenario is None or scenario.sha256 != run.scenario_sha256:
                raise ValueError("a run belongs to no scenario")
            if (run.kind, run.split) != (self.header.kind, self.header.split):
                raise ValueError("a run has another kind or split")
        if any(s.kind != self.header.kind for s in self.scenarios):
            raise ValueError("a scenario has another kind")
        keys = [(r.name, str(r.level), r.repeat, r.attempt) for r in self.runs]
        if len(set(keys)) != len(keys):
            raise ValueError("a run is there twice")
        return self

    def missing(self) -> list[tuple[str, str, int]]:
        """Every planned run without a valid record: (scenario, level, repeat)."""
        done = {(r.name, str(r.level), r.repeat) for r in self.runs if r.valid}
        wanted = [
            (s.name, str(_number(level)), repeat)
            for s in self.scenarios
            for level, _, repeat in planned(s, self.header.split)
        ]
        return [one for one in wanted if one not in done]


def _number(level: float | str | None) -> float | str | None:
    return float(level) if isinstance(level, int | float) else level


def as_file(result: Result) -> dict[str, Any]:
    """The content of ``results.json``: each run with its hash, and one hash over everything."""
    runs = [run.model_dump(mode="json") for run in result.runs]
    body = {
        "format": FORMAT,
        "header": result.header.model_dump(mode="json"),
        "scenarios": [s.model_dump(mode="json") for s in result.scenarios],
        "runs": [run | {"record_sha256": value_hash(run)} for run in runs],
    }
    return body | {"result_sha256": value_hash(body)}


def read_result(path: Path) -> tuple[Result, str]:
    """The result and its hash. Anything that does not fit its hash is refused (AR-22)."""
    value = parse_json(read_text(path), path.name)
    if not isinstance(value, dict) or value.get("format") != FORMAT:
        raise Refused(f"{path.name}: not a result of a benchmark")
    if set(value) != {"format", "header", "scenarios", "runs", "result_sha256"}:
        raise Refused(f"{path.name}: other fields than a result has")
    body = {name: item for name, item in value.items() if name != "result_sha256"}
    if not isinstance(value["runs"], list) or value_hash(body) != value["result_sha256"]:
        raise Refused(f"{path.name}: the content does not have the hash that it names")
    runs = []
    for number, run in enumerate(value["runs"]):
        if not isinstance(run, dict):
            raise Refused(f"{path.name}: runs.{number}: not a run")
        plain = {name: item for name, item in run.items() if name != "record_sha256"}
        if value_hash(plain) != run.get("record_sha256"):
            raise Refused(f"{path.name}: runs.{number}: the run does not have its hash")
        runs.append(plain)
    try:
        found = Result.model_validate(
            {"header": value["header"], "scenarios": value["scenarios"], "runs": runs}
        )
    except ValidationError as error:
        first = error.errors(include_url=False, include_context=False, include_input=False)[0]
        problem = f"{path.name}: {first['type']}"
    else:
        return found, str(value["result_sha256"])
    raise Refused(problem)


def in_order(runs: Sequence[RunRecord], scenarios: Sequence[Scenario]) -> list[RunRecord]:
    """The order of the plan, whatever order the runs finished in."""
    place = {s.name: n for n, s in enumerate(scenarios)}
    levels = {
        s.name: [str(_number(level.level)) for level in s.fault.levels] if s.fault else ["None"]
        for s in scenarios
    }
    return sorted(
        runs,
        key=lambda r: (place[r.name], levels[r.name].index(str(r.level)), r.repeat, r.attempt),
    )
