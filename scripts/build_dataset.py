"""Makes ``datasets/rag`` from the approved questions and the drafts (gate P5-1, ADR-0021 D8, D11).

    uv run poe dataset-build                                      the questions
    uv run poe dataset-build --labels <the owner's finished file>   and the labelled claims

The same input gives the same bytes; a test compares them with the committed files. A held-out
question that the owner has not reviewed carries no expectation, so nothing unreviewed can count.
Labels are copied from the owner's file as they are; an incomplete file is refused.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Final

import labelling_kit
from driftwatch_evaluations import labels
from driftwatch_evaluations.dataset import FORMAT
from driftwatch_evaluations.files import Refused, parse_json, read_text, text_hash, write_text
from driftwatch_sample_rag.chunkset import CHUNKING_ID
from driftwatch_sample_rag.corpus import load_questions

FOLDER: Final = labelling_kit.ROOT / "datasets" / "rag"
APPROVED: Final = "Phase 3 question set, approved by the owner on 2026-12-26"
DRAFTED: Final = "drafted by the builder on 2026-12-27, not reviewed by the owner"


def cases() -> dict[str, list[dict[str, Any]]]:
    """All 40 questions by split, in the order of their ids."""
    development = labelling_kit.split()
    found: dict[str, list[dict[str, Any]]] = {"development": [], "held_out": []}
    for q in load_questions():
        found["development" if q.question_id in development else "held_out"].append(
            {
                "case_id": q.question_id,
                "question": q.question,
                "status": "reviewed",
                "provenance": APPROVED,
                "expected_documents": list(q.expected_documents),
                "reference_answer": q.reference_answer,
                "required_facts": [list(fact) for fact in q.required_facts],
            }
        )
    for q in parse_json(read_text(labelling_kit.DRAFTS), labelling_kit.DRAFTS.name)["questions"]:
        case = {
            "case_id": q["id"],
            "question": q["question"],
            "status": "draft",
            "provenance": DRAFTED,
        }
        if q["id"] in development:
            names = ("expected_documents", "reference_answer", "required_facts")
            found["development"].append(case | {name: q[name] for name in names})
        else:
            found["held_out"].append(case)
    return found


def judge_items(label_file: Path, kit: Path) -> dict[str, list[dict[str, Any]]]:
    """The claims of the kit with the owner's labels, by the split of their question."""
    development = labelling_kit.split()
    items = {item["item_id"]: item for item in labelling_kit.items_of(kit)}
    found: dict[str, list[dict[str, Any]]] = {"development": [], "held_out": []}
    given = {x.item_id: x.label for x in labels.read(label_file, list(items), CHUNKING_ID)}
    for item_id, item in items.items():
        names = ("item_id", "question_id", "question", "claim", "sources")
        split = "development" if item["question_id"] in development else "held_out"
        found[split].append({name: item[name] for name in names} | {"label": given[item_id]})
    return found


def build(folder: Path, label_file: Path | None = None, kit: Path = labelling_kit.KIT) -> None:
    """Version 1 holds the questions, version 2 also the labelled claims."""
    parts = [("cases", split, items) for split, items in cases().items()]
    if label_file is not None:
        parts += [("judge_items", s, items) for s, items in judge_items(label_file, kit).items()]
    files = []
    for kind, split, items in parts:
        name = f"{kind}-{split}.jsonl".replace("_", "-")
        text = "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items)
        write_text(folder / name, text)
        files.append(
            {
                "name": name,
                "kind": kind,
                "split": split,
                "count": len(items),
                "sha256": text_hash(text),
            }
        )
    manifest = {
        "format": FORMAT,
        "dataset_id": "prometheus-rag",
        "version": "1" if label_file is None else "2",
        "chunking_id": CHUNKING_ID,
        "provenance": {
            "corpus": "Prometheus documentation (Apache-2.0), as pinned by the sample application",
            "q01-q20": APPROVED,
            "q21-q40": DRAFTED,
            "split": f"by question, seed {labelling_kit.SEED}",
        },
        "files": files,
    }
    write_text(folder / "dataset.json", json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("--labels", type=Path, default=None)
    try:
        build(FOLDER, parser.parse_args().labels)
    except Refused as error:
        print(f"refused: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
