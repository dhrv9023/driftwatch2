"""One evaluation run: cases x repeats through a target, then through every evaluator.

The runner knows no database and no application. A target turns a case into an observation; a sink
receives every result as soon as it exists, so that a killed run keeps what it had.
"""

import uuid
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Final, Literal, Protocol

from driftwatch_evaluations.dataset import Case, Dataset, Split
from driftwatch_evaluations.evaluators import Evaluator, Observation, Result
from driftwatch_evaluations.files import value_hash

FORMAT: Final = "driftwatch-run/1"
MAX_REPEATS: Final = 20
STATES: Final = ("ok", "incomplete", "extraction_failed", "not_applicable")

# What the figures were made with. They must never be mixed up (ADR-0010 item 6).
Kind = Literal["stub", "fixture", "live-model"]
RunState = Literal["running", "completed"]


class Target(Protocol):
    def describe(self) -> dict[str, Any]:
        """Model, digest, prompt, retrieval configuration and sampling parameters."""
        ...

    def observe(self, case: Case) -> Observation:
        """Never raises for a failure of the model or of retrieval: that is an observation."""
        ...


@dataclass(frozen=True, slots=True)
class CaseResult:
    case_id: str
    repeat: int
    result: Result

    def as_dict(self) -> dict[str, Any]:
        return {"case_id": self.case_id, "repeat": self.repeat, "value": self.result.value} | (
            asdict(self.result)
        )


@dataclass(slots=True)
class Run:
    run_id: str
    project_id: str
    kind: Kind
    dataset: dict[str, Any]
    target: dict[str, Any]
    judge: dict[str, Any]
    evaluators: list[dict[str, Any]]
    repeats: int
    expected_results: int
    started_at: str
    state: RunState = "running"
    finished_at: str | None = None
    results: list[CaseResult] = field(default_factory=list)

    @property
    def configuration_sha256(self) -> str:
        """The same for two runs that should give the same results (gate P5-2)."""
        return value_hash(
            [self.dataset, self.target, self.judge, self.evaluators, self.repeats, self.kind]
        )

    @property
    def results_sha256(self) -> str:
        """Over every verdict and count, without times and ids of the run."""
        return value_hash([item.as_dict() for item in self.results])

    def as_dict(self) -> dict[str, Any]:
        return {
            "format": FORMAT,
            "run_id": self.run_id,
            "project_id": self.project_id,
            "kind": self.kind,
            "state": self.state,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "dataset": self.dataset,
            "target": self.target,
            "judge": self.judge,
            "evaluators": self.evaluators,
            "repeats": self.repeats,
            "configuration_sha256": self.configuration_sha256,
            "results_sha256": self.results_sha256,
            "expected_results": self.expected_results,
            "summary": summarise(
                [item.as_dict() for item in self.results], self.evaluators, self.expected_each
            ),
            "results": [item.as_dict() for item in self.results],
        }

    @property
    def expected_each(self) -> int:
        """Results that every evaluator owes."""
        return self.expected_results // max(1, len(self.evaluators))

    @property
    def incomplete(self) -> int:
        """Results without a verdict, and the ones that a killed run never made."""
        bad = sum(r.result.state in ("incomplete", "extraction_failed") for r in self.results)
        partly = sum(bool(r.result.details.get("without_verdict")) for r in self.results)
        both = sum(
            r.result.state == "incomplete" and bool(r.result.details.get("without_verdict"))
            for r in self.results
        )
        return bad + partly - both + self.expected_results - len(self.results)


def dataset_reference(dataset: Dataset, split: Split) -> dict[str, Any]:
    file = dataset.file("cases", split)
    return {
        "id": dataset.manifest.dataset_id,
        "version": dataset.manifest.version,
        "sha256": dataset.sha256,
        "chunking_id": dataset.manifest.chunking_id,
        "split": split,
        "file_sha256": file.sha256,
        "cases": file.count,
    }


def start(
    *,
    project_id: str,
    kind: Kind,
    dataset: dict[str, Any],
    target: dict[str, Any],
    judge: dict[str, Any],
    evaluators: Sequence[Evaluator],
    cases: int,
    repeats: int,
    advisory: Iterable[str] = (),
) -> Run:
    if not 1 <= repeats <= MAX_REPEATS:
        raise ValueError(f"repeats must be from 1 to {MAX_REPEATS}")
    flagged = set(advisory)
    return Run(
        run_id=str(uuid.uuid4()),
        project_id=project_id,
        kind=kind,
        dataset=dataset,
        target=target,
        judge=judge,
        evaluators=[
            {"name": e.name, "version": e.version, "advisory": e.name in flagged}
            for e in evaluators
        ],
        repeats=repeats,
        expected_results=cases * repeats * len(evaluators),
        started_at=_now(),
    )


def execute(
    run: Run,
    cases: Sequence[Case],
    target: Target,
    evaluators: Sequence[Evaluator],
    sink: Callable[[CaseResult], None] = lambda _: None,
) -> Run:
    for repeat in range(1, run.repeats + 1):
        for case in cases:
            seen = target.observe(case)
            for evaluator in evaluators:
                item = CaseResult(case.case_id, repeat, evaluator.evaluate(case, seen))
                run.results.append(item)
                sink(item)
    run.state = "completed"
    run.finished_at = _now()
    return run


def summarise(
    results: Sequence[dict[str, Any]], evaluators: Sequence[dict[str, Any]], expected_each: int
) -> list[dict[str, Any]]:
    """One line per evaluator. ``score`` is the mean over all cases that apply: an incomplete
    case, a failed extraction and a result that is missing count as 0. ``score_of_complete``
    leaves them out and is only shown beside it."""
    lines = []
    for evaluator in evaluators:
        own = [r for r in results if r["evaluator"] == evaluator["name"]]
        counts = {state: sum(r["state"] == state for r in own) for state in STATES}
        values = [r["numerator"] / r["denominator"] for r in own if r["state"] == "ok"]
        missing = max(0, expected_each - len(own))
        applicable = len(own) + missing - counts["not_applicable"]
        lines.append(
            evaluator
            | {
                "expected": expected_each,
                "missing": missing,
                "applicable": applicable,
                **counts,
                "numerator": sum(r["numerator"] for r in own if r["state"] == "ok"),
                # Every extracted claim, also of a case without a single verdict (P5-F5).
                "denominator": sum(r["denominator"] for r in own),
                "score": round(sum(values) / applicable, 6) if applicable else None,
                "score_of_complete": round(sum(values) / len(values), 6) if values else None,
            }
        )
    return lines


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")
