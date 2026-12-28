"""The facts of Phase 5 and the comparison of every document with them (audit F2).

    uv run --locked python scripts/phase5_facts.py --write

``docs/evidence/phase-5/facts.json`` has two parts. ``derived`` is computed here from the raw
output of the judge, the labels and the origins of the claims; the check computes it again, so the
file cannot drift. ``recorded`` holds what no file can give again: observed test counts, CI runs,
the owner's gate decisions, and other counts, each with its source.

``mistakes`` is part of ``poe check-docs``. It runs no test and no model. What it covers and what
it does not is in the row AR-8 of docs/phase-5/RTM.md.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable, Iterator
from functools import cache
from pathlib import Path
from typing import Any, Final

import labelling_kit
from driftwatch_evaluations import heldout, statistics
from driftwatch_evaluations.dataset import Dataset, load
from driftwatch_evaluations.files import read_text, write_text
from driftwatch_sample_rag import chunkset

ROOT: Final = Path(__file__).resolve().parents[1]
FOLDER: Final = ROOT / "datasets" / "rag"
FACTS: Final = "docs/evidence/phase-5/facts.json"
RESULTS: Final = "docs/evidence/phase-5/results.md"
REPORT: Final = "docs/evidence/phase-5/completion-report.md"
GATES: Final = "docs/PHASE_GATES.md"
STATUS: Final = "docs/PROJECT_STATUS.md"
MATRIX: Final = "docs/phase-5/RTM.md"
DOCUMENTS: Final = (
    "README.md",
    "CONTRIBUTING.md",
    STATUS,
    "docs/ADR/0021-phase-5-decisions.md",
    "docs/phase-5/PLAN.md",
    "docs/phase-5/PROGRESS.md",
    "docs/phase-5/FIX-CLOSE-PROGRESS.md",
    "docs/phase-5/evaluation.md",
    MATRIX,
    REPORT,
    RESULTS,
    "docs/evidence/phase-5/self-review.md",
)
# Sections before this heading tell the state before the audit, also of the gates.
ADDENDUM: Final = "\n## 14. Addendum"
ORIGINS: Final = {  # origin of a claim: its row in results.md
    "sentence_of_a_passage": "sentence copied from a passage",
    "answer_with_passages": "answer of a model that saw the passages",
    "answer_without_passages": "answer of a model without the passages",
    "answer_to_another_question": "answer to another question",
    "altered_name": "changed name or number",
    "altered_number": "changed name or number",
    "altered_negation": "changed negation",
}
MECHANICAL: Final = frozenset(ORIGINS) - {"answer_with_passages", "answer_without_passages"}
ORDER: Final = ("supported", "contradicted", "unsupported", "insufficient_context")

Read = Callable[[str], str]


# ----- what the raw files give


def _lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in read_text(path).splitlines()]


def _figure(metric: dict[str, Any]) -> dict[str, Any]:
    return {
        "hits": metric["hits"],
        "total": metric["total"],
        **{name: round(metric[name], 6) for name in ("value", "lower", "upper")},
    }


@cache
def derived() -> dict[str, Any]:
    dataset = load(FOLDER, chunking_id=chunkset.chunking_id())
    evidence = heldout.evidence_of(FOLDER)
    items = dataset.judge_items("held_out")
    output = _lines(evidence / "held-out-1.jsonl")
    calls = [line for line in output if "item_id" in line]
    report = heldout.recomputed(dataset, calls)
    labelled_by = dataset.manifest.labelled_by
    four = report["four_category_accuracy"]
    scored = {item.item_id: item for item in items if item.label != "unsure"}
    verdicts: dict[str, list[Any]] = {}
    for call in calls:
        verdicts.setdefault(call["item_id"], []).append(call["verdict"])
    origins = {o["item_id"]: o["origin"] for o in _lines(labelling_kit.HIDDEN / "origin.jsonl")}
    by_origin: dict[str, list[int]] = {}
    for name, item in scored.items():
        right = (statistics.majority(verdicts[name]) == "supported") == (item.label == "supported")
        row = by_origin.setdefault(ORIGINS[origins[name]], [0, 0])
        row[0] += right
        row[1] += 1
    return {
        "judge": {
            "status": heldout.capped(report["status"], labelled_by),
            "rule_outcome": report["status"],
            "labelled_by": labelled_by,
            "claims": len(scored),
            "unsure": report["unsure"],
            "calls": len(calls),
            "failed_calls": sum(call["failure"] is not None for call in calls),
            "metrics": {name: _figure(found) for name, found in report["metrics"].items()},
            "four_categories": {
                "hits": four["hits"],
                "total": four["total"],
                "value": round(four["value"], 6),
                "wilson": [round(end, 6) for end in four["wilson"]],
            },
            "confusion_matrix": {
                label: [report["confusion_matrix"][label][verdict] for verdict in ORDER]
                for label in ORDER
            },
            "per_category": {
                label: {
                    name: round(value, 6) if isinstance(value, float) else value
                    for name, value in report["per_category"][label].items()
                }
                for label in ORDER
            },
            "by_origin": by_origin,
        },
        "development": _development(evidence),
        "minimums": [[m.name, m.point, m.lower] for m in statistics.MINIMUMS],
        "dataset": _overlap(dataset, origins),
    }


def _development(evidence: Path) -> dict[str, list[Any]]:
    """The columns of the selection table, from the summary in each raw file."""
    found = {}
    for path in sorted(evidence.glob("dev-*-p1.jsonl")):
        first, *_, last = _lines(path)
        told = last["summary"]
        metrics = told["metrics"]
        found[path.name] = [
            first["binding"]["model"],
            round(told["balanced_accuracy"], 6),
            *(round(metrics[name]["value"], 6) for name in ("accuracy", "specificity", "recall")),
            round(told["four_category_accuracy"]["value"], 6),
            sum(told["failed_calls"].values()),
            told["median_seconds"],
            told["memory"]["lowest_mb"],
        ]
    return found


def _overlap(dataset: Dataset, origins: dict[str, str]) -> dict[str, int]:
    """What development and held-out items share, and how far the origin gives the label away."""
    one, other = dataset.judge_items("development"), dataset.judge_items("held_out")
    seen = {source for item in one for source in item.sources}
    claims = [{" ".join(item.claim.casefold().split()) for item in side} for side in (one, other)]
    made = [i for i in (*one, *other) if origins[i.item_id] in MECHANICAL and i.label != "unsure"]
    follows = sum(
        (origins[item.item_id] == "sentence_of_a_passage") == (item.label == "supported")
        for item in made
    )
    return {
        "development_cases": len(dataset.cases("development")),
        "held_out_cases": len(dataset.cases("held_out")),
        "development_items": len(one),
        "held_out_items": len(other),
        "shared_questions": len({i.question_id for i in one} & {i.question_id for i in other}),
        "shared_claims": len(claims[0] & claims[1]),
        "shared_passages": len(seen & {source for item in other for source in item.sources}),
        "held_out_items_with_a_development_passage": sum(
            bool(seen & set(item.sources)) for item in other
        ),
        "mechanical_items": len(made),
        "mechanical_items_whose_label_follows_from_the_origin": follows,
    }


# ----- the comparison


def _facts(read: Read) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(read(FACTS))
    return found


def _text(read: Read, path: str, recorded: dict[str, Any]) -> str:
    """The document without the recorded quotations and without bold marks."""
    text = read(path)
    for quotation in recorded["quotations"].get(path, []):
        text = text.replace(quotation, "")
    return text.replace("**", "")


def _number(text: str) -> float:
    return float(text.replace(",", ""))


def _pairs(facts: dict[str, Any]) -> set[tuple[int, int]]:
    judge, data = facts["derived"]["judge"], facts["derived"]["dataset"]
    pairs = {(m["hits"], m["total"]) for m in judge["metrics"].values()}
    pairs.add((judge["four_categories"]["hits"], judge["four_categories"]["total"]))
    pairs.add((judge["failed_calls"], judge["calls"]))
    for row in judge["per_category"].values():
        pairs |= {(row["true_positive"], row["said"]), (row["true_positive"], row["labelled"])}
    pairs |= {(right, total) for right, total in judge["by_origin"].values()}
    pairs.add((data["held_out_items_with_a_development_passage"], data["held_out_items"]))
    pairs.add(
        (
            data["mechanical_items_whose_label_follows_from_the_origin"],
            data["mechanical_items"],
        )
    )
    pairs |= {tuple(map(int, pair.split(" of "))) for pair in facts["recorded"]["pairs"]}  # type: ignore[misc]
    return pairs


def _decimals(facts: dict[str, Any]) -> set[str]:
    """Every figure between 0 and 1 of the derived part, with three places."""
    found: set[str] = set()

    def walk(value: Any) -> None:
        if isinstance(value, float) and 0 <= value <= 1:
            found.add(f"{value:.3f}")
        elif isinstance(value, dict):
            for part in value.values():
                walk(part)
        elif isinstance(value, list):
            for part in value:
                walk(part)

    walk(facts["derived"])
    return found | set(facts["recorded"]["decimals"])


def _anywhere(path: str, text: str, facts: dict[str, Any]) -> Iterator[str]:
    """Figures of a known form must be known figures, wherever they stand."""
    recorded, judge = facts["recorded"], facts["derived"]["judge"]
    pairs, decimals = _pairs(facts), _decimals(facts)
    for one, two in re.findall(r"(?<![\d.,-])(\d[\d,]*) of (?:the )?(\d[\d,]*)\b(?!\.\d)", text):
        if (_number(one), _number(two)) not in pairs:
            yield f"{path}: {one} of {two} is not a known figure"
    for figure in re.findall(r"(?<![\d.])0\.\d{3}(?!\d)", text):
        if figure not in decimals:
            yield f"{path}: {figure} is not a known figure"
    counts = {str(n) for run in recorded["tests"] for n in run["counts"].values()}
    for count, word in re.findall(
        r"(?<![\d.,-])(\d[\d,]*) (?:(?:unit|contract|integration|and|tests?|in total) )*"
        r"(passed|failed|skipped)\b(?! calls)",
        text,
    ):
        if len(count) < 11 and count.replace(",", "") not in counts:
            yield f"{path}: {count} {word}: no such test run is recorded"
    metrics = judge["metrics"]
    for name, count in re.findall(
        r"(accuracy|specificity|recall)\b[^.|\n]{0,40}?\b(\d+) of (?:98|49)\b", text, re.I
    ):
        if int(count) != metrics[name.lower()]["hits"]:
            yield f"{path}: {name} is {metrics[name.lower()]['hits']}, not {count}"
    caught, made = judge["by_origin"]["changed negation"]
    for pattern, value in (
        (rf"negation[^.\n]{{0,60}}?\b(\d+) of {made}\b", caught),
        (rf"\b(\d+) of {made} (?:held-out )?claims with an added negation", made - caught),
        (r"in that way, and the judge caught (\d+)", caught),
        (r"\b(\d+) labelled held-out claims", judge["claims"]),
        (r"[Oo]n (\d+) held-out claims", judge["claims"]),
        (r"agreed with the labels[^.|\n]{0,40}? in (\d+) cases", metrics["accuracy"]["hits"]),
        (r"\bRuns (\d+) questions", facts["derived"]["dataset"]["development_cases"]),
        (r"\b(\d+) (?:AI-made |AI-written )?labels\b", recorded["counts"]["labels"]),
        (r"share (\d+) passages", facts["derived"]["dataset"]["shared_passages"]),
    ):
        for told in re.findall(pattern, text):
            if int(told) != value:
                yield f"{path}: says {told} where the facts say {value} ({pattern})"
    for maker in re.findall(r"labels(?: are| were)? (?:made|written) by (an? \w+|the owner)", text):
        if maker != {"ai": "an AI", "human": "a person"}[judge["labelled_by"]]:
            yield f"{path}: labels made by {maker}; the dataset says {judge['labelled_by']}"


def _runs(path: str, text: str, facts: dict[str, Any]) -> Iterator[str]:
    """A CI run id is a known one, and stands beside its own commit if the line names commits."""
    runs = facts["recorded"]["ci_runs"]
    for line in text.splitlines():
        commits = set(re.findall(r"`([0-9a-f]{7})`", line))
        for run in re.findall(r"\b\d{11}\b", line):
            if run not in runs:
                yield f"{path}: CI run {run} is not recorded"
            elif (
                commits and "commit of this line" not in line and runs[run]["commit"] not in commits
            ):
                yield f"{path}: CI run {run} belongs to {runs[run]['commit']}"


def _claims_of_status(path: str, read: Read, facts: dict[str, Any]) -> Iterator[str]:
    """The two words may stand only in the recorded sentences, all of which deny or explain."""
    text = read(path)
    for sentence in facts["recorded"]["allowed_mentions"].get(path, []):
        if sentence not in text:
            yield f"{path}: a recorded sentence about the status is gone: {sentence[:60]}"
        text = text.replace(sentence, "")
    pattern = r"TRUSTED|(?i:trusted judge|judge is trusted|human[- ]validated)"
    for word in re.findall(pattern, text):
        yield f"{path}: says {word!r}; the judge is {facts['derived']['judge']['status']}"


_GATE: Final = r"P5-\d+"
_SAID: Final = re.compile(
    rf"((?:{_GATE}(?:, and |, | and | to )?)+)[^.;|\n]{{0,40}}?"
    r"\b(closed as limited|closed|open)\b",
    re.I,
)


def _named(text: str) -> list[str]:
    """P5-1, P5-3 to P5-5: with the gates between."""
    found = []
    for one, two in re.findall(r"P5-(\d+)(?: to P5-(\d+))?", text):
        found += [f"P5-{n}" for n in range(int(one), int(two or one) + 1)]
    return found


def _gates(path: str, text: str, facts: dict[str, Any]) -> Iterator[str]:
    gates = facts["recorded"]["gates"]
    if path == REPORT:
        text = text[text.find(ADDENDUM) :] if ADDENDUM in text else ""
    for names, state in _SAID.findall(text):
        for name in _named(names):
            if gates.get(name) != state.lower():
                yield f"{path}: {name} is {gates.get(name)}, not {state}"
    if re.search(r"\b(no gate (?:of it |of this phase )?is closed|none is closed)", text, re.I):
        yield f"{path}: says that no gate is closed"


def _gate_table(read: Read, facts: dict[str, Any]) -> Iterator[str]:
    text = read(GATES)
    start = text.find("#### Owner decisions on the Phase 5 gates")
    table = text[start : text.index("### Phase 6:")] if start >= 0 else ""
    told = {
        name: decision.lower()
        for name, decision in re.findall(
            rf"^\| \**({_GATE})\** \| \**(CLOSED AS LIMITED|CLOSED|OPEN)\b", table, re.M
        )
    }
    if told != facts["recorded"]["gates"]:
        yield f"{GATES}: the table of owner decisions differs from the recorded gate states"


def _open_requirements(read: Read, facts: dict[str, Any]) -> Iterator[str]:
    for name in facts["recorded"]["open_requirements"]:
        rows = [line for line in read(MATRIX).splitlines() if line.startswith(f"| {name} |")]
        if len(rows) != 1 or rows[0].split("|")[-3].strip() != "open":
            yield f"{MATRIX}: {name} is not open"


def _judge_report(read: Read, facts: dict[str, Any]) -> Iterator[str]:
    """Every row of the tables in results.md, written again from the derived part."""
    text = read(RESULTS).replace("**", "")
    derived, judge = facts["derived"], facts["derived"]["judge"]
    rows = []
    for file, (model, *scores, failed, median, lowest) in derived["development"].items():
        shown = " | ".join(f"{score:.3f}" for score in scores)
        rows.append(
            f"| `{model}` | {shown} | {failed} | {median:.1f} | {lowest:,.1f} | pass "
            f"| [file](judge/{file}) |"
        )
    minimums = {name: (point, lower) for name, point, lower in derived["minimums"]}
    for start, name in (
        ("M1 accuracy, `supported` against the rest", "accuracy"),
        ("M2 specificity", "specificity"),
        ("M3 recall of `supported`", "recall"),
    ):
        found, (point, lower) = judge["metrics"][name], minimums[name]
        rows.append(
            f"| {start} | {found['hits']} of {found['total']}, {found['value']:.3f} "
            f"| {found['lower']:.3f} to {found['upper']:.3f} "
            f"| {point:.2f}, {'none' if lower is None else f'{lower:.2f}'} |"
        )
    four = judge["four_categories"]
    rows.append(
        f"| Four categories exactly right (no minimum) | {four['hits']} of {four['total']}, "
        f"{four['value']:.3f} | {four['wilson'][0]:.3f} to {four['wilson'][1]:.3f} (Wilson) "
        "| none |"
    )
    for label, cells in judge["confusion_matrix"].items():
        rows.append(f"| {label} ({sum(cells)}) | {' | '.join(map(str, cells))} |")
    for label, row in judge["per_category"].items():
        rows.append(
            f"| {label} | {row['true_positive']} of {row['said']}, {row['precision']:.3f} "
            f"| {row['true_positive']} of {row['labelled']}, {row['recall']:.3f} "
            f"| {row['f1']:.3f} | {row['specificity']:.3f} |"
        )
    rows += [f"| {origin} | {a} of {b} |" for origin, (a, b) in judge["by_origin"].items()]
    rows.append(f"Status: {judge['status']}.")
    for row in rows:
        if row not in text:
            yield f"{RESULTS}: this row of the facts is missing: {row}"


def mistakes(read: Read) -> Iterator[str]:
    facts = _facts(read)
    if facts["derived"] != json.loads(json.dumps(derived())):
        yield f"{FACTS}: the derived part is not what the raw files give"
        return
    for path in (*DOCUMENTS, *facts["recorded"]["more_documents"]):
        text = _text(read, path, facts["recorded"])
        yield from _anywhere(path, text, facts)
        yield from _runs(path, text, facts)
        yield from _claims_of_status(path, read, facts)
        yield from _gates(path, text, facts)
    gates = _text(read, GATES, facts["recorded"])
    yield from _runs(GATES, gates, facts)
    yield from _gates(GATES, gates, facts)
    yield from _claims_of_status(GATES, read, facts)
    yield from _gate_table(read, facts)
    yield from _open_requirements(read, facts)
    yield from _judge_report(read, facts)


def main() -> int:
    path = ROOT / FACTS
    if sys.argv[1:] == ["--write"]:
        recorded = json.loads(read_text(path))["recorded"]
        facts = {"derived": derived(), "recorded": recorded}
        write_text(path, json.dumps(facts, indent=1, ensure_ascii=False) + "\n")
    found = list(mistakes(lambda name: read_text(ROOT / name)))
    print(*found, f"{len(found)} mistakes", sep="\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
