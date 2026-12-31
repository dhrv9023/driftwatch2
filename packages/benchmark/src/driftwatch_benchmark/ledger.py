"""The guard of the held-out split (AR-15, ADR-0006): frozen first, used once, always written down.

A line is written before the first run of a scenario, so an aborted run counts as well. A second
use needs a reason, and an attempt without one leaves a line too. ``poe check-benchmark`` compares
the ledger with its Git history. A person who edits the files is found there, not stopped here,
and a run in a private copy cannot be found at all.
"""

import json
import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from driftwatch_evaluations.files import Refused, canonical, file_hash, parse_json, read_text

from driftwatch_benchmark.schema import Scenario

LEDGER: Final = "held-out-ledger.jsonl"
LOCK: Final = "held-out-ledger.lock"
FREEZE: Final = "freeze.json"
FREEZE_LIVE: Final = "freeze-live.json"
FORMAT: Final = "driftwatch-benchmark-freeze/1"
MAX_REASON: Final = 300
_FIELDS: Final = frozenset(
    ("at", "kind", "run_id", "scenario", "scenario_sha256", "freeze_sha256", "reason")
)


class HeldOutRefused(Refused):
    """The held-out split must not be used now. It has an exit code of its own."""


def freeze_name(kind: str) -> str:
    return FREEZE_LIVE if kind == "live-model" else FREEZE


def freeze_content(
    pre_registration_sha256: str,
    engine_sha256: str,
    configurations: dict[str, str],
    splits_sha256: str,
    scenarios: Sequence[Scenario],
) -> dict[str, Any]:
    """What must not change between the calibration and the held-out runs."""
    return {
        "format": FORMAT,
        "pre_registration_sha256": pre_registration_sha256,
        "engine_sha256": engine_sha256,
        "configurations": dict(sorted(configurations.items())),
        "splits_sha256": splits_sha256,
        "scenarios": {s.name: s.sha256 for s in scenarios},
    }


def entries(folder: Path) -> list[dict[str, Any]]:
    path = folder / LEDGER
    if not path.exists():
        return []
    found = []
    for number, line in enumerate(read_text(path).splitlines(), 1):
        entry = parse_json(line, f"{LEDGER}, line {number}")
        if (
            not isinstance(entry, dict)
            or set(entry) != _FIELDS
            or entry["kind"] not in ("held_out", "refused")
        ):
            raise Refused(f"{LEDGER}, line {number}: not an entry")
        found.append(entry)
    return found


def begin(
    folder: Path,
    run_id: str,
    kind: str,
    now: dict[str, Any],
    scenarios: Sequence[Scenario],
    reason: str | None,
) -> str:
    """Checks everything, then writes one line for each scenario. Gives the hash of the freeze.

    ``now`` is ``freeze_content`` of what is in use; it must be what was frozen.
    """
    path = folder / freeze_name(kind)
    if not path.exists():
        raise HeldOutRefused(f"{path.name} is missing: calibrate and freeze first")
    frozen, sha256 = parse_json(read_text(path), path.name), file_hash(path)
    if not isinstance(frozen, dict) or set(frozen) != set(now):
        raise HeldOutRefused(f"{path.name}: not a freeze")
    for name, value in now.items():
        if name == "scenarios":
            known = frozen[name] if isinstance(frozen[name], dict) else {}
            if any(known.get(n) != s for n, s in value.items()):
                raise HeldOutRefused(f"{path.name}: a scenario is not the one that was frozen")
        elif frozen[name] != value:
            raise HeldOutRefused(f"{path.name}: {name} is not the one that was frozen")
    with _alone(folder):
        _use(folder, run_id, scenarios, sha256, reason)
    return sha256


@contextmanager
def _alone(folder: Path) -> Iterator[None]:
    """Two benchmarks that begin at the same moment must not both find an empty ledger."""
    lock = folder / LOCK
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise HeldOutRefused(f"{LOCK}: another benchmark is beginning") from None
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def _use(
    folder: Path, run_id: str, scenarios: Sequence[Scenario], sha256: str, reason: str | None
) -> None:
    used = {entry["scenario"] for entry in entries(folder) if entry["kind"] == "held_out"}
    again = [s for s in scenarios if s.name in used]
    text = " ".join((reason or "").split())[:MAX_REASON] or None
    if again and text is None:
        _write(folder, "refused", run_id, again, sha256, None)
        raise HeldOutRefused(f"{len(again)} scenarios were run on the held-out split already")
    _write(folder, "held_out", run_id, scenarios, sha256, text)


def _write(
    folder: Path, kind: str, run_id: str, scenarios: Sequence[Scenario], freeze: str,
    reason: str | None,
) -> None:  # fmt: skip
    at = datetime.now(UTC).isoformat(timespec="seconds")
    lines = [
        canonical(
            {
                "at": at,
                "kind": kind,
                "run_id": run_id,
                "scenario": s.name,
                "scenario_sha256": s.sha256,
                "freeze_sha256": freeze,
                "reason": reason,
            }
        )
        for s in scenarios
    ]
    for line in lines:
        json.loads(line)
    with (folder / LEDGER).open("a", encoding="utf-8", newline="\n") as file:
        file.write("".join(line + "\n" for line in lines))
        file.flush()
        os.fsync(file.fileno())  # The line must survive whatever happens to the run.
