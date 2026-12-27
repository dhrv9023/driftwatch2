"""The guard of the held-out set (gate P5-6, ADR-0006, ADR-0021 D19).

The rules: tuning never sees a held-out item; the judge, its prompt and the minimum are frozen
first; the held-out set is used once. A line is written to the ledger **before** the first call,
so an aborted run counts as well. A second use needs a reason, and the reason stays in the ledger.

Every freeze is written down as well, and after the held-out run it is refused without a reason.
The status of the judge is worked out from the dataset's own manifest and the raw output; a record
that says something else is refused (ADR-0021, P5-D25).

This stops mistakes. A person who edits the files is not stopped here: ``poe check-held-out``, also
in CI, compares the records with their Git history and reports it.
"""

import json
import os
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal, get_args

from driftwatch_evaluations import statistics
from driftwatch_evaluations.dataset import Dataset
from driftwatch_evaluations.files import (
    Refused,
    canonical,
    file_hash,
    parse_json,
    read_text,
    value_hash,
)
from driftwatch_evaluations.judge import Binding, Status, status_of

FREEZE: Final = "judge-freeze.json"
LEDGER: Final = "held-out-ledger.jsonl"
VALIDATION: Final = "judge-validation.json"
MAX_REASON: Final = 500
RAW_OUTPUTS: Final = "held-out-*.jsonl"

Kind = Literal["held_out", "tuning_after_held_out", "freeze", "freeze_refused"]


@dataclass(frozen=True, slots=True)
class Inputs:
    """The hashes that a freeze record fixes."""

    pre_registration_sha256: str
    development_sha256: str
    held_out_sha256: str
    binding: Binding

    def as_dict(self) -> dict[str, Any]:
        return {
            "pre_registration_sha256": self.pre_registration_sha256,
            "development_sha256": self.development_sha256,
            "held_out_sha256": self.held_out_sha256,
            "binding": self.binding.as_dict(),
        }


def ledger(folder: Path) -> list[dict[str, Any]]:
    path = folder / LEDGER
    if not path.exists():
        return []
    found = []
    for number, line in enumerate(read_text(path).splitlines(), 1):
        entry = parse_json(line, f"{LEDGER}, line {number}")
        if not isinstance(entry, dict) or entry.get("kind") not in get_args(Kind):
            raise Refused(f"{LEDGER}, line {number}: not an entry")
        found.append(entry)
    return found


def held_out_runs(folder: Path) -> list[dict[str, Any]]:
    """The entries of the runs that used the held-out set, finished or not."""
    return [entry for entry in ledger(folder) if entry["kind"] == "held_out"]


def check_development(item_ids: Collection[str], held_out_ids: Collection[str]) -> None:
    """Refuses any held-out item in a set that is used for selection or tuning."""
    shared = set(item_ids) & set(held_out_ids)
    if shared:
        raise Refused(f"{len(shared)} held-out items in a development set")


def begin_tuning(folder: Path, run_id: str, reason: str | None = None) -> None:
    """After the held-out set was used, tuning would make its result worthless."""
    if held_out_runs(folder):
        _write(folder, "tuning_after_held_out", run_id, _needed(reason), {})


def begin_freeze(
    folder: Path, run_id: str, inputs: Inputs, freeze_sha256: str, reason: str | None = None
) -> None:
    """Writes the freeze down before its record is written. After the held-out run a new freeze
    needs a reason, and an attempt without one leaves a line as well."""
    after = bool(held_out_runs(folder))
    binding = inputs.binding
    more = {
        "after_held_out": after,
        "freeze_sha256": freeze_sha256,
        "model_digest": binding.digest,
        "prompt_sha256": binding.prompt_sha256,
        "parameters_sha256": value_hash(binding.parameters),
    }
    if after and not (reason or "").strip():
        _write(folder, "freeze_refused", run_id, None, more)
    _write(folder, "freeze", run_id, _needed(reason) if after else reason, more)


def begin_held_out(folder: Path, run_id: str, inputs: Inputs, reason: str | None = None) -> None:
    """Checks everything, then writes the ledger line. Only then may the first call be made."""
    path = folder / FREEZE
    if not path.exists():
        raise Refused(f"{FREEZE} is missing: freeze the judge first")
    frozen = parse_json(read_text(path), FREEZE)
    for name, value in inputs.as_dict().items():
        if not isinstance(frozen, dict) or frozen.get(name) != value:
            raise Refused(f"{FREEZE}: {name} is not the one in use")
    if not freeze_is_logged(folder):
        raise Refused(f"{FREEZE}: this freeze is not in the ledger")
    if held_out_runs(folder):
        reason = _needed(reason)
    _write(folder, "held_out", run_id, reason, {"freeze_sha256": file_hash(path)})


def freeze_is_logged(folder: Path) -> bool:
    """The one run before P5-D25 has its freeze in its own line; later ones have a line each."""
    known = {e.get("freeze_sha256") for e in ledger(folder) if e["kind"] != "freeze_refused"}
    return file_hash(folder / FREEZE) in known


def evidence_of(folder: Path) -> Path:
    """Where the raw outputs of the repository's own dataset, datasets/rag, are."""
    return folder.resolve().parent.parent / "docs" / "evidence" / "phase-5" / "judge"


def raw_output(evidence: Path, run_id: str) -> list[dict[str, Any]] | None:
    """The calls of one held-out run, without the first and the last line of its file."""
    for path in sorted(evidence.glob(RAW_OUTPUTS)):
        lines = [parse_json(line, path.name) for line in read_text(path).splitlines()]
        if lines and isinstance(lines[0], dict) and lines[0].get("run_id") == run_id:
            return [line for line in lines if isinstance(line, dict) and "item_id" in line]
    return None


def recomputed(dataset: Dataset, rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The report and the outcome of the pre-registered rule, from the verdicts and the labels."""
    return statistics.report(*statistics.scored(dataset.judge_items("held_out"), rows))


def capped(outcome: Status, labelled_by: str | None) -> Status:
    """ADR-0006 asks for human labels: on any others the best status is ADVISORY."""
    return "ADVISORY" if outcome == "TRUSTED" and labelled_by != "human" else outcome


def verified_record(dataset: Dataset, evidence: Path) -> dict[str, Any] | None:
    """The validation record, or None if there is none for the labels as they are now.

    Who labelled comes from ``dataset.json``. A record that claims more than the manifest and the
    raw output give is refused, so editing the record cannot change the status.
    """
    path = dataset.folder / VALIDATION
    if not path.exists():
        return None
    record = parse_json(read_text(path), VALIDATION)
    if not isinstance(record, dict) or record.get("status") not in get_args(Status):
        raise Refused(f"{VALIDATION}: status: not a known one")
    labelled_by = dataset.manifest.labelled_by
    trusted = record["status"] == "TRUSTED"
    if trusted and (labelled_by != "human" or record.get("labelled_by") != "human"):
        raise Refused(f"{VALIDATION}: status: not possible with labels that are not human")
    labels = [f for f in dataset.manifest.files if (f.kind, f.split) == ("judge_items", "held_out")]
    if not labels or record.get("held_out_sha256") != labels[0].sha256:
        return None
    if record.get("labelled_by") != labelled_by:
        raise Refused(f"{VALIDATION}: labelled_by: not the one of dataset.json")
    run_id = record.get("run_id")
    if run_id not in [entry["run_id"] for entry in held_out_runs(dataset.folder)]:
        raise Refused(f"{VALIDATION}: run_id: not in the ledger")
    if trusted:
        rows = raw_output(evidence, str(run_id))
        if rows is None or recomputed(dataset, rows)["status"] != "TRUSTED":
            raise Refused(f"{VALIDATION}: status: the raw output of the run does not give it")
    return record


def judge_status(dataset: Dataset, bound: Binding, evidence: Path) -> Status:
    """ADVISORY unless the validation is for this judge and for the held-out file as it is now."""
    return status_of(bound, verified_record(dataset, evidence))


def _needed(reason: str | None) -> str:
    text = " ".join((reason or "").split())
    if not text:
        raise Refused("the held-out set has been used already; a reason is needed")
    return text[:MAX_REASON]


def _write(
    folder: Path,
    kind: Kind,
    run_id: str,
    reason: str | None,
    more: dict[str, Any],
) -> None:
    line = canonical(
        {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "kind": kind,
            "run_id": run_id,
            "reason": reason,
            **more,
        }
    )
    json.loads(line)
    with (folder / LEDGER).open("a", encoding="utf-8", newline="\n") as file:
        file.write(line + "\n")
        file.flush()
        os.fsync(file.fileno())  # The line must survive whatever happens to the run.
