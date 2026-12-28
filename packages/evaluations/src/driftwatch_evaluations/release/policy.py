"""The release policy (gate P6-3, P6-D19): a small strict JSON file with a version.

What it can say is in docs/phase-6/release-gate.md. An unknown field, a repeated key, a threshold
out of range, a contradiction and a policy without a rule are refused before anything runs.
"""

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, Final, Literal, Self

from pydantic import Field, StringConstraints
from pydantic.functional_validators import model_validator

from driftwatch_evaluations.dataset import Id
from driftwatch_evaluations.files import parse_json, read_text, value_hash
from driftwatch_evaluations.release.versions import Strict, checked

FORMAT: Final = "driftwatch-policy/2"
MAX_POLICY_BYTES: Final = 64 * 1024
MAX_REPEATS: Final = 10
MAX_CASES: Final = 200
MAX_RESAMPLES: Final = 20_000

Share = Annotated[float, Field(ge=0, le=1)]
Money = Annotated[str, StringConstraints(pattern=r"^(0|[1-9][0-9]{0,8})(\.[0-9]{1,12})?$")]


class QualityRule(Strict):
    metric: Id
    max_regression: Share | None = None
    min_value: Share | None = None

    @model_validator(mode="after")
    def _says_something(self) -> Self:
        if self.max_regression is None and self.min_value is None:
            raise ValueError("a quality rule needs a threshold")
        return self


class CostRule(Strict):
    max_per_request: Money | None = None
    max_per_batch: Money | None = None

    @model_validator(mode="after")
    def _makes_sense(self) -> Self:
        if self.max_per_request is None and self.max_per_batch is None:
            raise ValueError("a cost rule needs a threshold")
        if (
            self.max_per_request is not None
            and self.max_per_batch is not None
            and Decimal(self.max_per_batch) < Decimal(self.max_per_request)
        ):
            raise ValueError("a batch cannot cost less than one of its requests")
        return self


class LatencyRule(Strict):
    max_p95_ratio: Annotated[float, Field(ge=1, le=100)] | None = None
    max_p95_ms: Annotated[float, Field(gt=0, le=3_600_000)] | None = None

    @model_validator(mode="after")
    def _says_something(self) -> Self:
        if self.max_p95_ratio is None and self.max_p95_ms is None:
            raise ValueError("a latency rule needs a threshold")
        return self


class PolicyContent(Strict):
    format: Literal["driftwatch-policy/1", "driftwatch-policy/2"]
    policy_id: Id
    version: Id
    min_repeats: Annotated[int, Field(ge=1, le=MAX_REPEATS)]
    min_cases: Annotated[int, Field(ge=2, le=MAX_CASES)]
    max_failure_rate: Annotated[float, Field(ge=0, le=0.5)]
    interval_level: Annotated[float, Field(ge=0.8, le=0.99)]
    resamples: Annotated[int, Field(ge=1000, le=MAX_RESAMPLES)]
    seed: Annotated[int, Field(ge=0, le=2**31 - 1)]
    missing_cost: Literal["fail", "exclude"] = "fail"
    # A question that every repeat of the candidate failed and no answer of the baseline (O2).
    block_always_failing: bool | None = None
    quality: Annotated[list[QualityRule], Field(max_length=20, default_factory=list)]
    cost: CostRule | None = None
    latency: LatencyRule | None = None

    @model_validator(mode="after")
    def _fits_its_format(self) -> Self:
        """Format 1 had no such field; format 2 must say it, so that nobody loses it unseen."""
        if (self.format == "driftwatch-policy/2") != (self.block_always_failing is not None):
            raise ValueError("block_always_failing belongs to format 2, and must be there")
        return self

    def as_dict(self) -> dict[str, Any]:
        """Without the field that format 1 does not have, so its hash is what it always was."""
        found = super().as_dict()
        if self.block_always_failing is None:
            del found["block_always_failing"]
        return found

    @model_validator(mode="after")
    def _has_rules(self) -> Self:
        if not self.quality and self.cost is None and self.latency is None:
            raise ValueError("a policy needs a rule")
        names = [rule.metric for rule in self.quality]
        if len(set(names)) != len(names):
            raise ValueError("a metric has two rules")
        return self


@dataclass(frozen=True, slots=True)
class Policy:
    content: PolicyContent
    sha256: str


def policy_of(value: Any, where: str) -> Policy:
    content = checked(PolicyContent, value, where)
    return Policy(content, value_hash(content.as_dict()))


def load_policy(path: Path) -> Policy:
    return policy_of(parse_json(read_text(path, MAX_POLICY_BYTES), path.name), path.name)
