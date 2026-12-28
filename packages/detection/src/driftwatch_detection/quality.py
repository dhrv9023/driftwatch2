"""The quality signal: Phase 5 evaluators on a sample of captured answers (gate 6A-4, A6-D12).

Content comes in and only numbers and ids go out. Lexical groundedness compares the words of an
answer with those of its passages; it does not know what is true.
"""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Final

from driftwatch_evaluations import heldout, judge
from driftwatch_evaluations.dataset import Case, load
from driftwatch_evaluations.evaluators import Observation, Passage, deterministic
from driftwatch_evaluations.files import parse_json, read_text

from driftwatch_detection.config import DetectorConfig
from driftwatch_detection.detectors import Measured, Point
from driftwatch_detection.statistics import mean


@dataclass(frozen=True, slots=True, repr=False)
class Captured:
    """One sampled request with its content. No ``repr``: a traceback must not show the text."""

    event_id: str
    request_id: str
    trace_id: str | None
    at: datetime
    content: object
    citations: object


def score(
    config: DetectorConfig,
    rows: Iterable[Captured],
    *,
    events: int,
    usable: int,
    excluded: dict[str, int],
    late: int,
) -> Measured:
    """An answer without a verdict counts as 0 in the basis, as in Phase 5. One to which the
    evaluator does not apply, or whose content cannot be read, is left out and counted."""
    chosen = config.evaluators
    assert chosen is not None  # noqa: S101 - the configuration of this kind has them
    wanted = {chosen.basis: chosen.basis_version, **chosen.shown}
    evaluators = [e for e in deterministic(chosen.max_claims) if e.name in wanted]
    if {e.name: e.version for e in evaluators} != wanted:
        raise ValueError("the evaluators have other versions than the configuration")
    points: list[Point] = []
    left_out = {"unreadable": 0, "not_applicable": 0}
    failed = 0
    others: dict[str, list[float]] = {name: [] for name in chosen.shown}
    for row in rows:
        read = _read(row)
        if read is None:
            left_out["unreadable"] += 1
            continue
        case, seen = read
        for evaluator in evaluators:
            result = evaluator.evaluate(case, seen)
            value = None if result.state == "not_applicable" else result.value or 0.0
            if evaluator.name != chosen.basis:
                if value is not None:
                    others[evaluator.name].append(value)
            elif value is None:
                left_out["not_applicable"] += 1
            else:
                failed += result.state != "ok"
                points.append(Point(value, row.at, row.event_id, row.request_id, row.trace_id))
    shown: dict[str, Any] = {"without_verdict": failed} | {
        name: {
            "version": chosen.shown[name],
            "answers": len(values),
            "mean": round(mean(values), 6) if values else None,
        }
        for name, values in sorted(others.items())
    }
    reasons = excluded | {name: count for name, count in left_out.items() if count}
    return Measured(events, usable, tuple(points), reasons, late, shown)


def _read(row: Captured) -> tuple[Case, Observation] | None:
    content = row.content
    if not isinstance(content, dict) or not isinstance(content.get("output_text"), str):
        return None
    question, passages = content.get("input_text"), content.get("retrieved_passages")
    found = tuple(
        Passage(p["source_id"], "", p["text"])
        for p in (passages if isinstance(passages, list) else [])
        if isinstance(p, dict)
        and isinstance(p.get("source_id"), str)
        and isinstance(p.get("text"), str)
    )
    cited = tuple(
        c["source_id"]
        for c in (row.citations if isinstance(row.citations, list) else [])
        if isinstance(c, dict) and isinstance(c.get("source_id"), str)
    )
    case = Case.model_construct(
        case_id="live",
        question=question if isinstance(question, str) else "",
        status="draft",
        provenance="live",
        expected_documents=[],
        required_facts=[],
    )
    return case, Observation(content["output_text"], cited, found)


# ----- the judge (condition C1, A6-D14)

JUDGE_FOLDER: Final = Path("datasets/rag")


@dataclass(frozen=True, slots=True)
class JudgeOutput:
    """What a judge said about the sample. The runner never makes one: the judge is off."""

    bound: judge.Binding
    scores: Collection[float]


def judge_standing(
    folder: Path, output: JudgeOutput | None = None, evidence: Path | None = None
) -> dict[str, Any]:
    """The standing of the judge, from the stored validation record **as it is now**.

    ``advisory`` is false only for a passing record that a person labelled and that belongs to
    exactly this judge. ``basis`` is always false: in this version the judge never decides.
    """
    status: judge.Status = "ADVISORY"
    reason = "judge_off"
    try:
        manifest = parse_json(read_text(folder / "dataset.json"), "dataset.json")
        dataset = load(folder, chunking_id=str(manifest["chunking_id"]))
        record = heldout.verified_record(dataset, evidence or heldout.evidence_of(folder))
    except Exception:  # Refused, unreadable or not there: whatever it is, it proves nothing.
        record, reason = None, "record_refused_or_missing"
    else:
        if record is None:
            reason = "no_record"
        elif output is not None:
            status = judge.status_of(output.bound, record)
            by_person = record.get("labelled_by") == "human"
            if status == "TRUSTED" and not by_person:
                status = "ADVISORY"
            reason = "record_of_this_judge" if status != "ADVISORY" else "record_does_not_validate"
    standing: dict[str, Any] = {
        "status": status,
        "advisory": status != "TRUSTED",
        "basis": False,
        "reason": reason,
    }
    if output is not None:
        scores = list(output.scores)
        standing |= {
            "model": output.bound.model,
            "answers": len(scores),
            "mean": round(mean(scores), 6) if scores else None,
        }
    return standing
