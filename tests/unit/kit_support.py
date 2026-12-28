"""A labelling kit from CONSTRUCTED answers, for tests only. Nothing here is a label of a person,
and nothing here is ever written into the repository."""

import json
from pathlib import Path
from typing import Any

import build_dataset
import labelling_kit
from driftwatch_sample_rag.chunkset import CHUNKING_ID, frozen_chunks

SYNTHETIC = "SYNTHETIC"


def make_kit(folder: Path) -> tuple[Path, Path, Path]:
    """(the saved answers, the kit, the hidden folder)"""
    sources = [chunk.source_id for chunk in frozen_chunks()]
    answers: list[dict[str, Any]] = []
    for place, question_id in enumerate(sorted(labelling_kit.questions())):
        answers.append(
            {
                "question_id": question_id,
                "sources": sources[place * 3 : place * 3 + 4],
                "with_passages": f"The value for {question_id} is {place + 10} minutes. "
                f"The server of {question_id} is restarted by hand. It is so. "
                f"The file of {question_id} is read once. The port of {question_id} is open.",
                "error": None,
                "without_passages": f"By default {question_id} keeps {place + 50} blocks on disk. "
                f"The limit of {question_id} can be set by a flag.",
            }
        )
    generated, kit, hidden = folder / "answers.json", folder / "kit", folder / "hidden"
    record = {"chunking_id": CHUNKING_ID, "answers": answers}
    generated.write_text(json.dumps(record), encoding="utf-8")
    labelling_kit.build(generated, kit, hidden)
    return generated, kit, hidden


def synthetic_labels(kit: Path, target: Path) -> Path:
    """Every item gets a label by its position, with a note that says so."""
    items = labelling_kit.items_of(kit)
    lines = ["item_id,chunking_id,label,note"]
    for number, item in enumerate(items):
        label = ("supported", "unsupported", "supported", "contradicted")[number % 4]
        lines.append(f"{item['item_id']},{CHUNKING_ID},{label},{SYNTHETIC}")
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def labelled_dataset(folder: Path, labelled_by: str = "human") -> Path:
    """A dataset with SYNTHETIC judge items in both splits."""
    _, kit, _ = make_kit(folder)
    made = folder / "dataset"
    build_dataset.build(made, synthetic_labels(kit, folder / "labels.csv"), kit, labelled_by)
    return made
