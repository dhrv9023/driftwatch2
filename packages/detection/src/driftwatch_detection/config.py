"""Detector configurations (gate 6A-1, A6-D15): strict files inside this package.

A file that is not exactly as expected stops the start. A changed value needs a new version.
"""

from datetime import timedelta
from importlib.resources import files
from typing import Annotated, Any, Final, Literal, Self

from driftwatch_evaluations.files import canonical, parse_json, text_hash
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

CURRENT: Final = ("latency-1.json", "tokens-input-1.json", "tokens-output-1.json", "quality-1.json")
MAX_CONFIG_BYTES: Final = 16 * 1024

Kind = Literal["latency", "tokens_input", "tokens_output", "quality"]
Method = Literal["median_ratio_and_rank_test", "mean_drop_and_rank_test"]
Id = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,39}$")]
Version = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{0,5}$")]
Name = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]

RATIO: Final = "median_ratio_and_rank_test"
DROP: Final = "mean_drop_and_rank_test"
# What each kind reads and how it is compared. A file repeats it, so that it can be read alone.
SIGNALS: Final[dict[str, tuple[str, str, tuple[str, ...], str]]] = {
    "latency": ("request", "duration_ms", ("success", "timeout"), RATIO),
    "tokens_input": ("model_invocation", "input_tokens", ("success",), RATIO),
    "tokens_output": ("model_invocation", "output_tokens", ("success",), RATIO),
    "quality": ("request", "content", ("success",), DROP),
}


class ConfigurationRefused(Exception):
    """A configuration is not acceptable. Names the file and the place, never a value."""


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True, hide_input_in_errors=True)


class Signal(_Model):
    kind: Kind
    event_type: str
    column: str
    statuses: Annotated[list[str], Field(min_length=1, max_length=4)]


class Window(_Model):
    length_s: Annotated[int, Field(ge=60, le=86_400)]
    step_s: Annotated[int, Field(ge=60, le=86_400)]
    settle_s: Annotated[int, Field(ge=0, le=3600)]
    look_back_s: Annotated[int, Field(ge=60, le=604_800)]
    parts: Annotated[int, Field(ge=1, le=20)]
    least_parts: Annotated[int, Field(ge=1, le=20)]
    max_revisions: Annotated[int, Field(ge=1, le=10)]


class BaselineRule(_Model):
    source: Literal["declared_period"]
    selection: Literal["newest_ending_before_the_window"]
    min_length_s: Annotated[int, Field(ge=60)]
    max_length_s: Annotated[int, Field(le=2_678_400)]


class Minimum(_Model):
    window: Annotated[int, Field(ge=5, le=5000)]
    baseline: Annotated[int, Field(ge=5, le=5000)]


class Sampling(_Model):
    rate: Annotated[float, Field(gt=0, le=1)]
    seed: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,64}$")]
    window_cap: Annotated[int, Field(ge=5, le=5000)]
    baseline_cap: Annotated[int, Field(ge=5, le=5000)]


class Comparison(_Model):
    name: Method
    least_change: Annotated[float, Field(gt=0, le=100)]
    alpha: Annotated[float, Field(gt=0, lt=0.5)]
    critical_change: Annotated[float, Field(gt=0, le=1000)]


class Evaluators(_Model):
    basis: Literal["groundedness_lexical"]  # Never a judge in this version (A6-D14).
    basis_version: Version
    shown: Annotated[dict[Name, Version], Field(max_length=5)]
    max_claims: Annotated[int, Field(ge=1, le=100)]


class DetectorConfig(_Model):
    format: Literal["driftwatch-detector/1"]
    detector_id: Id
    detector_version: Version
    signal: Signal
    window: Window
    baseline: BaselineRule
    minimum_sample: Minimum
    sample: Sampling
    method: Comparison
    evaluators: Evaluators | None

    @model_validator(mode="after")
    def _fits_together(self) -> Self:
        event_type, column, statuses, method = SIGNALS[self.signal.kind]
        given = self.signal.event_type, self.signal.column, tuple(self.signal.statuses)
        window, least = self.window, self.minimum_sample
        problems = {
            "signal": given != (event_type, column, statuses),
            "method": self.method.name != method,
            "evaluators": (self.evaluators is None) == (self.signal.kind == "quality"),
            "window.step_s": window.step_s != window.length_s or 86_400 % window.length_s != 0,
            "window.look_back_s": window.look_back_s < window.length_s
            or window.look_back_s > 100 * window.length_s,
            "window.least_parts": window.least_parts > window.parts,
            "baseline": self.baseline.min_length_s > self.baseline.max_length_s,
            "sample": self.sample.window_cap < least.window
            or self.sample.baseline_cap < least.baseline,
            "method.critical_change": self.method.critical_change < self.method.least_change,
            "method.least_change": method == RATIO and self.method.least_change <= 1,
        }
        for place, wrong in problems.items():
            if wrong:
                raise ValueError(f"{place} does not fit the rest")
        return self

    @property
    def length(self) -> timedelta:
        return timedelta(seconds=self.window.length_s)

    @property
    def content(self) -> str:
        """The canonical text. Two files with the same meaning have the same one."""
        return canonical(self.model_dump(mode="json"))

    @property
    def sha256(self) -> str:
        return text_hash(self.content)


def parse(text: str, name: str) -> DetectorConfig:
    problem = ""
    if len(text.encode()) > MAX_CONFIG_BYTES:
        raise ConfigurationRefused(f"{name}: larger than {MAX_CONFIG_BYTES} bytes")
    value: Any = None
    try:
        value = parse_json(text, name)
    except Exception as error:  # Refused of the shared reader: it names the line only.
        problem = str(error)
    if problem:
        raise ConfigurationRefused(problem)
    try:
        return DetectorConfig.model_validate(value)
    except ValidationError as error:
        first = error.errors(include_url=False, include_context=False, include_input=False)[0]
        known = [str(part) for part in first["loc"] if first["type"] != "extra_forbidden"]
        problem = f"{name}: {'.'.join(known) or 'file'}: {first['type']}"
        if first["type"] == "value_error":
            problem += f": {first['msg'].removeprefix('Value error, ')}"
    raise ConfigurationRefused(problem)  # Outside the handler: the values are not chained.


def load(name: str) -> DetectorConfig:
    raw = (files("driftwatch_detection") / "configs" / name).read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = ""
    return parse(text.replace("\r\n", "\n"), name)


def load_current() -> tuple[DetectorConfig, ...]:
    """The detectors that the runner runs."""
    found = tuple(load(name) for name in CURRENT)
    if len({config.detector_id for config in found}) != len(found):
        raise ConfigurationRefused("two configurations have the same detector_id")
    return found
