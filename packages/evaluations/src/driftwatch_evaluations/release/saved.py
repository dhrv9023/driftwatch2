"""The saved run of a release check (gates P6-2 and P6-9, P6-D8): all that a decision may read.

Three arms answer the same cases: the baseline, the candidate, and the baseline again. The file
holds ids, counts, times and hashes, never a question, an answer or a passage.
"""

from pathlib import Path
from typing import Annotated, Any, Final, Literal, Self

from driftwatch_core.events import Identifier
from pydantic import Field, StringConstraints
from pydantic.functional_validators import model_validator

from driftwatch_evaluations.dataset import Id
from driftwatch_evaluations.files import Refused, parse_json, read_text, value_hash
from driftwatch_evaluations.release.policy import MAX_CASES, MAX_REPEATS
from driftwatch_evaluations.release.versions import (
    Known,
    ModelContent,
    Part,
    RetrievalContent,
    Sha256,
    Strict,
    checked,
)
from driftwatch_evaluations.runner import Kind

FORMAT: Final = "driftwatch-release-run/2"
FORMAT_1: Final = "driftwatch-release-run/1"
ARMS: Final = ("baseline", "candidate", "repeat")
MAX_EVALUATORS: Final = 20
_MAX_OBSERVATIONS: Final = MAX_CASES * MAX_REPEATS

ArmName = Literal["baseline", "candidate", "repeat"]
Count = Annotated[int, Field(ge=0, le=10**9)]
Time = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d\d-\d\dT[0-9:.]{8,15}\+00:00$")]
Amount = Annotated[str, StringConstraints(pattern=r"^[0-9]{1,12}(\.[0-9]{1,30})?$")]
# Found before the first question; the run then has no arms.
Problem = Literal[
    "unknown_baseline",
    "unknown_candidate",
    "metadata_unverified",
    "metadata_mismatch",
    "insufficient_repeats",
]


class BadRun(Exception):
    """The file is no saved run. Fails closed with the code of an invalid run."""


class Score(Strict):
    state: Literal["ok", "incomplete", "not_applicable", "extraction_failed"]
    n: Count = 0
    d: Count = 0

    @model_validator(mode="after")
    def _is_a_share(self) -> Self:
        """More hits than there was to hit would lift a mean above 1 and could hide a loss."""
        if self.n > self.d:
            raise ValueError("a numerator above its denominator")
        return self

    @property
    def value(self) -> float | None:
        """None: does not apply. A failure counts as 0 (ADR-0021 D13)."""
        if self.state == "not_applicable":
            return None
        return self.n / self.d if self.state == "ok" and self.d else 0.0


class CostFound(Strict):
    """As the Phase 4 catalog gives it. ``amount`` is None if and only if it is unknown."""

    amount: Amount | None
    state: Literal["measured", "estimated", "unknown"]
    basis: Known
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


class Answered(Strict):
    """One case, once, in one arm."""

    case_id: Id
    repeat: Annotated[int, Field(ge=1, le=MAX_REPEATS)]
    error: Known | None
    latency_ms: Annotated[float, Field(ge=0, le=86_400_000)] | None
    input_tokens: Count | None
    output_tokens: Count | None
    cost: CostFound
    results: Annotated[dict[Id, Score], Field(max_length=MAX_EVALUATORS)]


class ReleaseUsed(Strict):
    """The registered release that an arm ran, with what identifies its parts."""

    release: Part
    prompt: Part
    prompt_label: Id
    model: Part
    model_content: ModelContent
    retrieval: Part
    retrieval_content: RetrievalContent

    @property
    def verifiable(self) -> bool:
        return None not in (
            self.model_content.digest,
            self.model_content.runtime,
            self.retrieval_content.embedding_digest,
        )


class InUse(Strict):
    """The hashes of what the runner really used, built from the program and the provider."""

    prompt: Sha256
    model: Sha256
    retrieval: Sha256


class Arm(Strict):
    used: ReleaseUsed
    # Format 2: before the first and after the last answer (P6-D35).
    in_use: Annotated[list[InUse], Field(max_length=2)] | None = None
    answers: Annotated[list[Answered], Field(max_length=_MAX_OBSERVATIONS)]


class DatasetUsed(Strict):
    id: Id
    version: Id
    sha256: Sha256
    chunking_id: Id
    cases: Annotated[list[Id], Field(max_length=MAX_CASES)]
    drafts: Annotated[list[Id], Field(max_length=MAX_CASES)]


class EvaluatorUsed(Strict):
    name: Id
    version: Id
    advisory: bool


class RuntimeUsed(Strict):
    """Coarse on purpose: no host name, no path, no model of the computer."""

    system: Known
    python: Known
    determinism: Annotated[str, StringConstraints(max_length=300)]


class SavedRun(Strict):
    format: Literal["driftwatch-release-run/1", "driftwatch-release-run/2"]
    run_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f-]{36}$")]
    project_id: Identifier
    kind: Kind
    state: Literal["running", "completed"]
    started_at: Time
    finished_at: Time | None
    asked: dict[Literal["baseline", "candidate"], Known]
    dataset: DatasetUsed
    evaluators: Annotated[list[EvaluatorUsed], Field(max_length=MAX_EVALUATORS)]
    judge: dict[str, Any]
    provider: Known | None = None
    runtime: RuntimeUsed
    repeats: Annotated[int, Field(ge=0, le=MAX_REPEATS)]
    order: Annotated[list[ArmName], Field(max_length=3 * MAX_REPEATS)]
    problems: Annotated[list[Problem], Field(max_length=10)]
    arms: dict[ArmName, Arm]
    answers_sha256: Sha256
    run_sha256: Sha256 | None = None

    @model_validator(mode="after")
    def _fits_its_format(self) -> Self:
        """A run of format 2 cannot leave out what format 1 did not have."""
        new = (self.provider, self.run_sha256, *(arm.in_use for arm in self.arms.values()))
        if any((value is None) == (self.format == FORMAT) for value in new):
            raise ValueError("provider, run_sha256 and in_use belong to format 2")
        return self

    @property
    def whole(self) -> bool:
        """Whether its own hash covers everything; that of format 1 covers the answers only."""
        return self.format == FORMAT


def run_hash(value: dict[str, Any]) -> str:
    """Over the whole run as plain JSON values, except this hash itself (P6-D31)."""
    return value_hash({name: item for name, item in value.items() if name != "run_sha256"})


def sealed(value: dict[str, Any]) -> dict[str, Any]:
    """The run of format 2 with both of its hashes."""
    found = value | {"answers_sha256": answers_hash(value["arms"])}
    return found | {"run_sha256": run_hash(found)}


def answers_hash(arms: dict[str, Any]) -> str:
    """Over every observation of every arm, as plain JSON values."""
    return value_hash({name: arm["answers"] for name, arm in arms.items()})


def parse_run(value: Any) -> SavedRun:
    try:
        return checked(SavedRun, value, "saved run")
    except Refused as error:
        raise BadRun(str(error)) from None


def load_run(path: Path) -> dict[str, Any]:
    """The file as plain JSON. ``parse_run`` checks its form."""
    try:
        value = parse_json(read_text(path), path.name)
    except Refused as error:
        raise BadRun(str(error)) from None
    if not isinstance(value, dict):
        raise BadRun(f"{path.name}: not an object")
    return value
