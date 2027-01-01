"""Scenario and set files (gates P7-1 and P7-11): strict, bounded, and refused without a value.

A refusal names the file, the place and the rule. It never repeats what the file says there.
"""

from pathlib import Path, PurePosixPath
from typing import Annotated, Any, Final, Literal, Self

from driftwatch_evaluations.files import Refused, canonical, parse_json, read_text, text_hash
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

from driftwatch_benchmark import registries

MAX_FILE_BYTES: Final = 64 * 1024
MAX_DEPTH: Final = 8
MAX_LEVELS: Final = 10
MAX_REPEATS: Final = 100
MAX_SCENARIOS: Final = 50
MAX_WATCH_S: Final = 86_400
MAX_REQUESTS: Final = 20_000
MIN_BASELINE_S, MAX_BASELINE_S = 300, 604_800  # The limits of the Phase 6A baseline.

Kind = Literal["synthetic", "fixture", "live-model"]
Split = Literal["calibration", "held_out"]
Id = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$", max_length=64)]
Version = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{0,5}$")]
Name = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
# Letters of any script, but nothing that Markdown or a screen would treat as more than text.
Title = Annotated[
    str,
    StringConstraints(min_length=1, max_length=200, pattern=r"^[\p{L}\p{M}\p{N} ,.;:()'%/+-]*$"),
]
# A place inside the repository, with forward slashes and without a step upwards.
Place = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z0-9_-][A-Za-z0-9._/-]*$", max_length=200)
]


# In these patterns $ is the end of the text: the engine is Rust's, where no line end may follow.


class _Model(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", strict=True, hide_input_in_errors=True, allow_inf_nan=False
    )


class Level(_Model):
    level: Annotated[float, Field(ge=0, le=1_000_000)] | Name
    # Whether the detectors under test are meant to find it. Set before any run.
    expected: bool


class Fault(_Model):
    type: Name
    unit: Name
    harmful: bool  # False: a benign change. Every window then has the label "negative".
    levels: Annotated[list[Level], Field(min_length=1, max_length=MAX_LEVELS)]


class Source(_Model):
    file: Place
    sha256: Sha256
    arms: Annotated[list[Name], Field(min_length=1, max_length=5)]


class Injection(_Model):
    point: Name
    workload: Name
    sources: Annotated[list[Source], Field(max_length=5)] = []
    # For a prompt regression: the recorded answers that take over, by the name of the level.
    changed: Annotated[dict[Name, Source], Field(max_length=MAX_LEVELS)] = {}


class Timeline(_Model):
    requests_per_minute: Annotated[int, Field(ge=1, le=600)]
    baseline_s: Annotated[int, Field(ge=MIN_BASELINE_S, le=MAX_BASELINE_S)]
    watch_s: Annotated[int, Field(ge=60, le=MAX_WATCH_S)]
    # Seconds after the begin of the watch; the start is drawn between the two with the seed.
    fault_earliest_s: Annotated[int, Field(ge=0, le=MAX_WATCH_S)] | None
    fault_latest_s: Annotated[int, Field(ge=0, le=MAX_WATCH_S)] | None
    fault_length_s: Annotated[int, Field(ge=1, le=MAX_WATCH_S)] | None  # None: to the end.


class Expected(_Model):
    judged_per: Literal["window", "run"]
    behaviour: Literal["alert_from_expected_levels", "no_alert"]


class Labels(_Model):
    granularity: Name
    rule: Literal["overlap_with_fault_window", "declared"]


class Repeats(_Model):
    calibration: Annotated[int, Field(ge=1, le=MAX_REPEATS)]
    held_out: Annotated[int, Field(ge=1, le=MAX_REPEATS)]


class Scenario(_Model):
    format: Literal["driftwatch-scenario/1"]
    scenario_id: Id
    scenario_version: Version
    title: Title
    kind: Kind
    runnable: bool
    detectors: Annotated[list[Name], Field(min_length=1, max_length=8)]
    fault: Fault | None
    injection: Injection
    timeline: Timeline
    expected: Expected
    labels: Labels
    evidence: Annotated[list[Name], Field(min_length=1, max_length=5)]
    seed: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,64}$")]
    repeats: Repeats

    @model_validator(mode="after")
    def _fits_together(self) -> Self:
        for place, wrong in _problems(self):
            if wrong:
                raise ValueError(place)
        return self

    @property
    def sha256(self) -> str:
        return text_hash(canonical(self.model_dump(mode="json")))

    @property
    def name(self) -> str:
        return f"{self.scenario_id}@{self.scenario_version}"


def _problems(s: Scenario) -> list[tuple[str, bool]]:
    """(place and rule, whether it is broken). The text is fixed and holds no value."""
    time, fault = s.timeline, s.fault
    chosen = [
        ("detectors: not in the registry", s.detectors, registries.DETECTORS),
        ("evidence: not in the registry", s.evidence, registries.EVIDENCE),
        ("injection.point: not in the registry", [s.injection.point], registries.INJECTION_POINTS),
        ("injection.workload: not in the registry", [s.injection.workload], registries.WORKLOADS),
        ("labels.granularity: not in the registry", [s.labels.granularity],
         registries.GRANULARITIES),
    ]  # fmt: skip
    found = [(place, any(n not in known for n in names)) for place, names, known in chosen]
    if any(wrong for _, wrong in found):
        return found
    known_fault = fault is None or fault.type in registries.FAULTS
    found += [
        ("fault.type: not in the registry", not known_fault),
        ("detectors: named twice", len(set(s.detectors)) != len(s.detectors)),
        ("evidence: named twice", len(set(s.evidence)) != len(s.evidence)),
    ]
    if not known_fault:
        return found
    entries = [known[n] for _, names, known in chosen for n in names]
    starts = (time.fault_earliest_s, time.fault_latest_s)
    if fault is None:
        found += [
            ("timeline: a start of the fault without a fault", starts != (None, None)),
            ("timeline: a length of the fault without a fault", time.fault_length_s is not None),
            ("injection.point: must be none without a fault", s.injection.point != "none"),
            ("expected.behaviour: must be no_alert", s.expected.behaviour != "no_alert"),
        ]
    else:
        entry, unit = registries.FAULTS[fault.type]
        entries.append(entry)
        levels = [level.level for level in fault.levels]
        first, last = (-1 if n is None else n for n in starts)
        length = 1 if time.fault_length_s is None else time.fault_length_s
        found += [
            ("fault.unit: not that of the type", fault.unit != unit),
            ("fault.levels: named twice", len(set(map(str, levels))) != len(levels)),
            ("fault.levels: a name only for a prompt",
             any(isinstance(n, str) != (unit == "prompt") for n in levels)),
            ("fault.levels: a share is at most 1",
             unit == "share" and any(isinstance(n, float) and n > 1 for n in levels)),
            ("fault.levels: expected although harmless",
             not fault.harmful and any(level.expected for level in fault.levels)),
            ("injection.point: none although there is a fault", s.injection.point == "none"),
            ("timeline: the start of the fault is missing", None in starts),
            ("timeline: the earliest start is after the latest", first > last),
            ("timeline: the fault ends after the watch", last + length > time.watch_s),
            ("expected.behaviour: does not fit the fault",
             (s.expected.behaviour == "no_alert") == fault.harmful),
        ]  # fmt: skip
        names = {n for n in levels if isinstance(n, str)}
        found.append(("injection.changed: not the levels", set(s.injection.changed) != names))
    requests = time.requests_per_minute * (time.baseline_s + time.watch_s) / 60
    recorded = s.injection.workload == "recorded"
    kinds = {"recorded": "fixture", "generated": "synthetic", "sample-application": "live-model"}
    right = kinds.get(s.injection.workload)
    return [
        *found,
        ("timeline: too many requests", requests > MAX_REQUESTS),
        ("injection.sources: only for recorded data", bool(s.injection.sources) != recorded),
        ("kind: not that of the workload", right is not None and s.kind != right),
        ("runnable: an entry of a registry cannot be run",
         s.runnable and not all(entry.runnable for entry in entries)),
    ]  # fmt: skip


class Member(_Model):
    file: Place
    sha256: Sha256  # Of the scenario's meaning, not of the bytes of its file.


class ScenarioSet(_Model):
    """Scenarios of one kind that are run and reported together. A set is never of two kinds."""

    format: Literal["driftwatch-scenario-set/1"]
    set_id: Id
    set_version: Version
    kind: Kind
    controls: bool
    scenarios: Annotated[list[Member], Field(min_length=1, max_length=MAX_SCENARIOS)]

    @property
    def sha256(self) -> str:
        return text_hash(canonical(self.model_dump(mode="json")))


def _depth(value: object) -> int:
    """Without recursion, so that a hostile file cannot exhaust the stack."""
    deepest, waiting = 0, [(value, 1)]
    while waiting:
        one, level = waiting.pop()
        if isinstance(one, dict | list):
            deepest = max(deepest, level)
            inside = one.values() if isinstance(one, dict) else one
            waiting += [(item, level + 1) for item in inside]
    return deepest


def _parsed[M: _Model](path: Path, model: type[M]) -> M:
    value: Any = parse_json(read_text(path, MAX_FILE_BYTES), path.name)
    if _depth(value) > MAX_DEPTH:
        raise Refused(f"{path.name}: nested deeper than {MAX_DEPTH} levels")
    try:
        return model.model_validate(value)
    except ValidationError as error:
        first = error.errors(include_url=False, include_context=False, include_input=False)[0]
        # The name of an unknown field comes from the file, so it is not repeated.
        inside = [p for p in first["loc"] if first["type"] != "extra_forbidden"]
        where = ".".join(str(p) if _own(p) else "?" for p in inside) or "file"
        problem = f"{path.name}: {where}: {first['type']}"
        if first["type"] == "value_error":
            problem = f"{path.name}: {first['msg'].removeprefix('Value error, ')}"
    raise Refused(problem)  # Outside the handler: the values are not chained.


_FIELDS: Final = frozenset(
    name
    for model in (Scenario, Fault, Level, Injection, Source, Timeline, Expected, Labels, Repeats,
                  ScenarioSet, Member)
    for name in model.model_fields
)  # fmt: skip


def _own(part: int | str) -> bool:
    return isinstance(part, int) or part in _FIELDS


def load_scenario(path: Path) -> Scenario:
    return _parsed(path, Scenario)


def load_set(path: Path) -> tuple[ScenarioSet, tuple[Scenario, ...]]:
    """The set and its scenarios, each compared with the hash that the set gives."""
    found = _parsed(path, ScenarioSet)
    scenarios = []
    for place, member in enumerate(found.scenarios):
        if ".." in PurePosixPath(member.file).parts:
            raise Refused(f"{path.name}: scenarios.{place}.file: must stay in its folder")
        scenario = load_scenario(path.parent / member.file)
        if scenario.sha256 != member.sha256:
            raise Refused(f"{path.name}: scenarios.{place}: the scenario has another content")
        if scenario.kind != found.kind:
            raise Refused(f"{path.name}: scenarios.{place}: another kind than the set")
        if not scenario.runnable:
            raise Refused(f"{path.name}: scenarios.{place}: only a declaration, cannot be run")
        scenarios.append(scenario)
    if len({s.name for s in scenarios}) != len(scenarios):
        raise Refused(f"{path.name}: scenarios: named twice")
    return found, tuple(scenarios)
