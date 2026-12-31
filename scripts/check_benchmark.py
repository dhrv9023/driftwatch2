"""Are the held-out records of the benchmark intact? uv run --locked poe check-benchmark

Part of ``poe check`` and of CI (AR-15). On the Git history of HEAD:

* the ledger only grows: every version ever committed is the beginning of the present one;
* every held-out run used a freeze that was committed;
* a stored held-out result never changes and never goes away once it is committed.

On the present state: the records are committed as they are; every held-out result has its lines in
the ledger and its hashes; a scenario has two finished runs only if the ledger gives a reason.

It finds changes, it cannot prevent them. It does not see a history that was itself rewritten, a
run outside this repository, or a run whose result was thrown away but for its ledger line, which
it reports as a line without a result.
"""

import sys
from pathlib import Path
from typing import Final

from check_held_out import _git, _versions, in_git
from driftwatch_benchmark import ledger
from driftwatch_benchmark.records import read_result
from driftwatch_evaluations.files import Refused, parse_json, read_text, text_hash

ROOT: Final = Path(__file__).resolve().parents[1]
FOLDER: Final = ROOT / "benchmarks"
EVIDENCE: Final = ROOT / "docs" / "evidence" / "phase-7" / "outputs"
RESULTS: Final = "held-out*/results.json"
FREEZES: Final = (ledger.FREEZE, ledger.FREEZE_LIVE)
# Runs that ended without a result, each with its reason. Nothing else explains such a line.
UNFINISHED: Final = "held-out-unfinished.json"


def _ever_committed(folder: Path) -> set[str]:
    if not folder.is_dir():
        return set()
    names = _git(
        folder,
        *("log", "--full-history", "--format=", "--name-only", "--relative", "HEAD", "--", "."),
    )
    return {name for name in (names or "").split("\n") if Path(name).match(RESULTS)}


def history(folder: Path, evidence: Path) -> list[str]:
    shallow = _git(folder, "rev-parse", "--is-shallow-repository")
    if shallow is None or shallow.strip() == "true":
        return ["the Git history is missing or not complete, so nothing can be compared"]
    found = []
    path = folder / ledger.LEDGER
    now = read_text(path) if path.exists() else None
    for text in _versions(path):
        if now is None:
            found.append(f"{path.name}: was committed and is missing")
            break
        if not now.startswith(text):
            found.append(f"{path.name}: an entry that was committed is changed or missing")
            break
    for name in sorted(_ever_committed(evidence)):
        result = evidence / name
        if not result.exists():
            found.append(f"{name}: was committed and is missing")
        elif any(text != read_text(result) for text in _versions(result)):
            found.append(f"{name}: differs from a committed version")
    return found


def state(folder: Path, evidence: Path) -> list[str]:
    path = folder / ledger.LEDGER
    lines = ledger.entries(folder)
    results = sorted(evidence.glob(RESULTS)) if evidence.is_dir() else []
    extra = folder / UNFINISHED
    present = [p for p in (path, extra, *(folder / n for n in FREEZES), *results) if p.exists()]
    found = [f"{p.name}: not committed as it is now" for p in present if not in_git([p])]
    if not path.exists() and _git(folder, "cat-file", "-e", f"HEAD:./{path.name}") is not None:
        found.append(f"{path.name}: committed, but missing")
    # A freeze that a run used must be a committed one, now or earlier.
    frozen = {text_hash(text) for name in FREEZES for text in _versions(folder / name)}
    used = [line for line in lines if line["kind"] == "held_out"]
    if any(line["freeze_sha256"] not in frozen for line in used):
        found.append(f"{path.name}: a run used a freeze that was never committed")
    seen: set[str] = set()
    for line in used:
        if line["scenario"] in seen and not line["reason"]:
            found.append(f"{path.name}: {line['scenario']} was run again without a reason")
        seen.add(line["scenario"])
    logged = {(line["run_id"], line["scenario"], line["scenario_sha256"]) for line in used}
    finished: set[str] = set()
    for file in results:
        result, _ = read_result(file)
        name, run_id = file.relative_to(evidence).as_posix(), result.header.run_id
        finished.add(run_id)
        if result.header.split != "held_out":
            found.append(f"{name}: not a result of the held-out split")
        if any((run_id, s.name, s.sha256) not in logged for s in result.scenarios):
            found.append(f"{name}: its run is not in the ledger")
    told = parse_json(read_text(extra), UNFINISHED) if extra.exists() else {}
    for run_id in sorted({line["run_id"] for line in used} - finished):
        if not (isinstance(told, dict) and str(told.get(run_id, "")).strip()):
            found.append(f"{path.name}: {run_id} has no result and no explanation")
    return found


def mistakes(folder: Path, evidence: Path) -> list[str]:
    found = history(folder, evidence)
    try:
        return found + state(folder, evidence)
    except Refused as error:
        return [*found, str(error)]


def main() -> int:
    found = mistakes(FOLDER, EVIDENCE)
    for mistake in found:
        print(mistake)
    print(f"benchmark records: {len(found)} mistakes")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
