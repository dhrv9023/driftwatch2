"""Do the metrics of the release gate move when retrieval gets worse? (P6-R9, AR-23)

    uv run --locked python scripts/benchmark_gate_fixture.py --output FILE    # a new file

No model answers and nothing is retrieved: the answer to each question is one sentence of the
passage that fits it best, or of a passage of another question. The production evaluators score
it. The file holds counts and means only. It was made before the live runs of
docs/phase-7/PREREGISTRATION.md section 8, to show what each metric can and cannot see.
"""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Final

from driftwatch_cli.benchmark import commit
from driftwatch_evaluations import claims
from driftwatch_evaluations.dataset import Case, load
from driftwatch_evaluations.evaluators import Observation, Passage, deterministic
from driftwatch_evaluations.files import Refused, guard_output, write_text
from driftwatch_evaluations.release.policy import load_policy
from driftwatch_evaluations.words import share, terms
from driftwatch_sample_rag.chunking import split_document
from driftwatch_sample_rag.chunkset import chunking_id
from driftwatch_sample_rag.corpus import load_documents
from driftwatch_sample_rag.pipeline import NOT_FOUND

ROOT: Final = Path(__file__).resolve().parents[1]
FORMAT: Final = "driftwatch-gate-fixture/1"
POLICY: Final = "release/policies/sample-rag-2.json"
TOP_K: Final = 4
Answered = tuple[Passage, ...]


def _passages(cases: Sequence[Case]) -> list[Answered]:
    """For each question the passages that share most words with it and its reference answer."""
    known = [
        Passage(c.source_id, c.document_id, c.text)
        for document in load_documents()
        for c in split_document(document, 1200, 150)
    ]
    found = []
    for case in cases:
        wanted = terms(f"{case.question} {case.reference_answer or ''}")
        ordered = sorted(known, key=lambda p: (-share(wanted, terms(p.text)), p.source_id))
        found.append(tuple(ordered[:TOP_K]))
    return found


def _sentence(case: Case, passage: Passage) -> str:
    """The sentence of a passage that is closest to the question. The passage supports it."""
    wanted = terms(f"{case.question} {case.reference_answer or ''}")
    body = passage.text.split("\n\n", 1)[-1]
    own = [s for s in claims.sentences(body) if len(terms(s)) >= 3] or [body[:200]]
    return max(own, key=lambda s: share(wanted, terms(s)))


def _seen(case: Case, shown: Answered, said_from: Answered) -> Observation:
    if not shown:
        return Observation(answer=NOT_FOUND)
    said = said_from[0]
    cited = said if said in shown else shown[0]
    return Observation(_sentence(case, said), (cited.source_id,), shown)


def demonstrate(cases: Sequence[Case], metrics: Sequence[str]) -> list[dict[str, Any]]:
    good = _passages(cases)
    wrong = [_other(good, n) for n in range(len(good))]
    # What is shown to the model, and which passages its answer follows.
    kinds: dict[str, Callable[[int], tuple[Answered, Answered]]] = {
        "unchanged": lambda n: (good[n], good[n]),
        "best passage only": lambda n: (good[n][:1], good[n]),
        "wrong passages, answer as before": lambda n: (wrong[n], good[n]),
        "wrong passages, answer follows them": lambda n: (wrong[n], wrong[n]),
        "no passages": lambda _: ((), ()),
    }
    changes = [("unchanged", 1.0), ("best passage only", 1.0)]
    changes += [(name, s) for name in list(kinds)[2:] for s in (0.10, 0.25, 0.50, 1.00)]
    evaluators = [e for e in deterministic(20) if e.name in metrics]
    rows = []
    for name, part in changes:
        # Every tenth, fourth, second question: the drafts are hit as often as the others.
        hit = {n for n in range(len(cases)) if int((n + 1) * part) > int(n * part)}
        row: dict[str, Any] = {"change": name, "share_of_questions": part, "metrics": {}}
        for evaluator in evaluators:
            values = []
            for n, case in enumerate(cases):
                seen = _seen(case, *kinds[name if n in hit else "unchanged"](n))
                result = evaluator.evaluate(case, seen)
                if result.state != "not_applicable":  # As the gate averages.
                    values.append(result.value or 0.0)
            row["metrics"][evaluator.name] = {
                "questions_counted": len(values),
                "mean": round(sum(values) / len(values), 4) if values else None,
            }
        rows.append(row)
    return rows


def _other(good: Sequence[Answered], n: int) -> Answered:
    """The passages of the next question that shares none with this one."""
    own = {p.source_id for p in good[n]}
    for step in range(1, len(good)):
        found = good[(n + step) % len(good)]
        if not own & {p.source_id for p in found}:
            return found
    raise Refused("every question has the same passages")


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("--output", required=True, help="a file that does not exist yet")
    target = Path(parser.parse_args(arguments).output)
    try:
        guard_output(target, ())
        dataset = load(ROOT / "datasets" / "rag", chunking_id=chunking_id(1200, 150))
        cases = [*dataset.cases("development"), *dataset.cases("held_out")]
        policy = load_policy(ROOT / POLICY).content
        limits = {rule.metric: rule.max_regression for rule in policy.quality}
        rows = demonstrate(cases, list(limits))
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 20
    before = rows[0]["metrics"]
    for row in rows:
        for name, one in row["metrics"].items():
            fall = None if one["mean"] is None else round(before[name]["mean"] - one["mean"], 4)
            one["fall"] = fall
            one["over_tolerance"] = fall is not None and fall > limits[name]
            one["enough_questions"] = one["questions_counted"] >= policy.min_cases
    record = {
        "format": FORMAT,
        "header": "evidence kind: fixture; no model answered and nothing was retrieved",
        "commit": commit(ROOT),
        "policy": f"{policy.policy_id}@{policy.version}",
        "tolerance": limits,
        "least_questions": policy.min_cases,
        "questions": len(cases),
        "unreviewed_drafts": sum(case.status == "draft" for case in cases),
        "rows": rows,
    }
    write_text(target, json.dumps(record, indent=1) + "\n")
    for row in rows:
        shown = [
            f"{name} {one['mean']} of {one['questions_counted']}"
            for name, one in row["metrics"].items()
        ]
        print(f"{row['change']}, {row['share_of_questions']:.0%}: {'; '.join(shown)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
