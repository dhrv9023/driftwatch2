"""The guard of the held-out set (gate P5-6, ADR-0006, ADR-0021 D19).

The rules: tuning never sees a held-out item; the judge, its prompt and the minimum are frozen
first; the held-out set is used once. A line is written to the ledger **before** the first call,
so an aborted run counts as well. A second use needs a reason, and the reason stays in the ledger.

This stops mistakes. A person who edits the files is stopped by nothing here; the Git history
shows it.
"""

import json
import os
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal

from driftwatch_evaluations.files import Refused, canonical, file_hash, parse_json, read_text
from driftwatch_evaluations.judge import Binding, Status, status_of

FREEZE: Final = "judge-freeze.json"
LEDGER: Final = "held-out-ledger.jsonl"
VALIDATION: Final = "judge-validation.json"
MAX_REASON: Final = 500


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
    lines = read_text(path).splitlines()
    return [parse_json(line, f"{LEDGER}, line {n}") for n, line in enumerate(lines, 1)]


def check_development(item_ids: Collection[str], held_out_ids: Collection[str]) -> None:
    """Refuses any held-out item in a set that is used for selection or tuning."""
    shared = set(item_ids) & set(held_out_ids)
    if shared:
        raise Refused(f"{len(shared)} held-out items in a development set")


def begin_tuning(folder: Path, run_id: str, reason: str | None = None) -> None:
    """After the held-out set was used, tuning would make its result worthless."""
    if ledger(folder):
        _write(folder, "tuning_after_held_out", run_id, _needed(reason), {})


def begin_held_out(folder: Path, run_id: str, inputs: Inputs, reason: str | None = None) -> None:
    """Checks everything, then writes the ledger line. Only then may the first call be made."""
    path = folder / FREEZE
    if not path.exists():
        raise Refused(f"{FREEZE} is missing: freeze the judge first")
    frozen = parse_json(read_text(path), FREEZE)
    for name, value in inputs.as_dict().items():
        if not isinstance(frozen, dict) or frozen.get(name) != value:
            raise Refused(f"{FREEZE}: {name} is not the one in use")
    if ledger(folder):
        reason = _needed(reason)
    _write(folder, "held_out", run_id, reason, {"freeze_sha256": file_hash(path)})


def judge_status(folder: Path, bound: Binding, held_out_sha256: str | None) -> Status:
    """ADVISORY unless the validation is for this judge and for the held-out file as it is now."""
    path = folder / VALIDATION
    if held_out_sha256 is None or not path.exists():
        return "ADVISORY"
    record = parse_json(read_text(path), VALIDATION)
    if not isinstance(record, dict) or record.get("held_out_sha256") != held_out_sha256:
        return "ADVISORY"
    status = status_of(bound, record)
    # ADR-0006 asks for human labels. Anything else, also a missing entry, is not enough.
    if status == "TRUSTED" and record.get("labelled_by") != "human":
        return "ADVISORY"
    return status


def _needed(reason: str | None) -> str:
    text = " ".join((reason or "").split())
    if not text:
        raise Refused("the held-out set has been used already; a reason is needed")
    return text[:MAX_REASON]


def _write(
    folder: Path,
    kind: Literal["held_out", "tuning_after_held_out"],
    run_id: str,
    reason: str | None,
    more: dict[str, str],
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
