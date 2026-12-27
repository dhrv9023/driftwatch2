"""The owner's label file: checked line by line, never changed (gate P5-6, ADR-0021 D20).

Nothing here writes or suggests a label. ``check`` lists every problem at once, so that the file
can be corrected in one go; ``read`` gives the labels only when there is no problem at all.
"""

import csv
import io
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

from driftwatch_core.redaction import redact_text

from driftwatch_evaluations.dataset import CATEGORIES, Category
from driftwatch_evaluations.files import Refused, read_text

COLUMNS: Final = ("item_id", "chunking_id", "label", "note")
MAX_BYTES: Final = 1024 * 1024
MAX_NOTE: Final = 500
MAX_PROBLEMS: Final = 50

Label = Category | Literal["unsure"]
LABELS: Final[tuple[Label, ...]] = (*CATEGORIES, "unsure")


@dataclass(frozen=True, slots=True)
class Labelled:
    item_id: str
    label: Label
    note: str


@dataclass(frozen=True, slots=True)
class Checked:
    labels: tuple[Labelled, ...]
    problems: tuple[str, ...]

    @property
    def counts(self) -> Mapping[str, int]:
        found = Counter(item.label for item in self.labels)
        return {label: found[label] for label in LABELS}


def template(item_ids: Sequence[str], chunking_id: str) -> str:
    """The empty file: every item once, with no label."""
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows([item_id, chunking_id, "", ""] for item_id in item_ids)
    return text.getvalue()


def check(path: Path, item_ids: Sequence[str], chunking_id: str) -> Checked:
    """Every problem of the file, with its line, and the labels that are good."""
    text = read_text(path, MAX_BYTES)
    first = text.split("\n", 1)[0]
    # A spreadsheet program in some languages saves with semicolons.
    delimiter = ";" if first.count(";") > first.count(",") else ","
    if "\0" in text:
        raise Refused(f"{path.name}: holds a NUL character")
    reader = csv.reader(io.StringIO(text), delimiter=delimiter, strict=True)
    wanted = set(item_ids)
    seen: dict[str, int] = {}
    good: list[Labelled] = []
    problems: list[str] = []
    try:
        header = [cell.strip().casefold() for cell in next(reader, [])]
        if tuple(header) != COLUMNS:
            raise Refused(f"{path.name}: the first line must be {','.join(COLUMNS)}")
        for row in reader:
            line = reader.line_num
            if not any(cell.strip() for cell in row):
                continue
            if len(row) != len(COLUMNS):
                problems.append(f"line {line}: {len(row)} columns instead of {len(COLUMNS)}")
                continue
            item_id, chunking, label, note = (cell.strip() for cell in row)
            shown = item_id[:20] if item_id[:20].isascii() and item_id[:20].isprintable() else "?"
            if item_id not in wanted:
                problems.append(f"line {line}: there is no item '{shown}'")
                continue
            if item_id in seen:
                problems.append(f"line {line}: {shown} is already on line {seen[item_id]}")
                continue
            seen[item_id] = line
            if chunking != chunking_id:
                problems.append(f"line {line}: {shown}: the chunking id was changed")
            elif len(note) > MAX_NOTE:
                problems.append(f"line {line}: {shown}: the note is over {MAX_NOTE} characters")
            elif redact_text(note) != note:
                problems.append(f"line {line}: {shown}: the note looks like personal data")
            elif not label:
                problems.append(f"line {line}: {shown}: no label yet")
            elif (found := _label(label)) is None:
                problems.append(
                    f"line {line}: {shown}: the label is not one of {', '.join(LABELS)}"
                )
            else:
                good.append(Labelled(item_id, found, note))
    except csv.Error:
        problems.append(f"line {reader.line_num}: not a valid CSV line; check the quotes")
    problems += [f"{item_id} is missing" for item_id in item_ids if item_id not in seen]
    return Checked(tuple(good), tuple(problems))


def read(path: Path, item_ids: Sequence[str], chunking_id: str) -> tuple[Labelled, ...]:
    checked = check(path, item_ids, chunking_id)
    if checked.problems:
        raise Refused(f"{path.name}: {len(checked.problems)} problems")
    return checked.labels


def _label(text: str) -> Label | None:
    wanted = text.casefold()
    return next((label for label in LABELS if label == wanted), None)
