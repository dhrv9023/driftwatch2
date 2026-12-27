"""Were the records of the held-out set changed after the fact? uv run --locked poe check-held-out

Part of ``poe check`` and of CI (ADR-0021, P5-D25). Two rules on the Git history of HEAD:

* the ledger only grows: every version that was ever committed is the beginning of the present one;
* a raw output of a held-out run never changes and never goes away once it is committed.

And on the present state: the records are committed without a change; each raw output has its line
in the ledger; the freeze in use is in the ledger; the validation record is the one that the raw
output, the labels and the pre-registered rule give.

It finds changes, it cannot prevent them. Nothing here sees a history that was itself rewritten,
a run outside this repository, or calls to the judge that bypass the commands.
"""

import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from driftwatch_evaluations import heldout
from driftwatch_evaluations.dataset import load
from driftwatch_evaluations.files import Refused, parse_json, read_text
from driftwatch_sample_rag import chunkset

ROOT: Final = Path(__file__).resolve().parents[1]
FOLDER: Final = ROOT / "datasets" / "rag"


def _git(folder: Path, *arguments: str) -> str | None:
    """The output with LF line ends, or None if the command failed."""
    done = subprocess.run(["git", *arguments], cwd=folder, capture_output=True, check=False)
    if done.returncode != 0:
        return None
    return done.stdout.decode("utf-8", "replace").replace("\r\n", "\n")


def in_git(paths: Sequence[Path]) -> bool:
    """Every file is tracked and has no change that is not committed."""
    names, folder = [str(path) for path in paths], paths[0].parent
    return (
        _git(folder, "ls-files", "--error-unmatch", "--", *names) is not None
        and _git(folder, "diff", "--quiet", "HEAD", "--", *names) is not None
    )


def _versions(path: Path) -> list[str]:
    """Every content of the file in a commit that leads to HEAD."""
    where = f"./{path.name}"
    commits = _git(path.parent, "log", "--full-history", "--format=%H", "HEAD", "--", where)
    texts = [_git(path.parent, "show", f"{c}:{where}") for c in (commits or "").split()]
    return [text for text in texts if text is not None]  # None: the commit deletes the file.


def _committed_outputs(evidence: Path) -> set[str]:
    """The names of all raw outputs that were ever committed."""
    if not evidence.is_dir():
        return set()
    names = _git(
        evidence,
        *("log", "--full-history", "--format=", "--name-only", "--relative", "HEAD", "--"),
        f"./{heldout.RAW_OUTPUTS}",
    )
    return set((names or "").split())


def history(folder: Path, evidence: Path) -> list[str]:
    """The two rules on the history. A folder outside a repository is a copy and has none."""
    shallow = _git(folder, "rev-parse", "--is-shallow-repository")
    if shallow is None:
        return []
    if shallow.strip() == "true":
        return ["the Git history is not complete (shallow clone), so nothing can be compared"]
    found = []
    ledger = folder / heldout.LEDGER
    now = read_text(ledger) if ledger.exists() else None
    for text in _versions(ledger):
        if now is None:
            found.append(f"{ledger.name}: was committed and is missing")
            break
        if not now.startswith(text):
            found.append(f"{ledger.name}: an entry that was committed is changed or missing")
            break
    for name in sorted(_committed_outputs(evidence)):
        path = evidence / name
        if not path.exists():
            found.append(f"{name}: was committed and is missing")
        elif any(text != read_text(path) for text in _versions(path)):
            found.append(f"{name}: differs from a committed version")
    return found


def mistakes(folder: Path, evidence: Path) -> list[str]:
    """Everything that is wrong with the records; an empty list if they are intact."""
    if _git(folder, "rev-parse", "--verify", "HEAD") is None:
        return ["there is no Git history to compare with"]
    found = history(folder, evidence)
    try:
        return found + _state(folder, evidence)
    except Refused as error:
        return [*found, str(error)]


def _state(folder: Path, evidence: Path) -> list[str]:
    dataset = load(folder, chunking_id=chunkset.chunking_id())
    outputs = sorted(evidence.glob(heldout.RAW_OUTPUTS))
    records = [folder / heldout.LEDGER, folder / heldout.FREEZE, folder / heldout.VALIDATION]
    present = [path for path in records if path.exists()]
    present += [folder / "dataset.json", *outputs]
    present += [folder / file.name for file in dataset.manifest.files]
    found = [f"{path.name}: not committed as it is now" for path in present if not in_git([path])]
    found += [
        f"{path.name}: committed, but missing"
        for path in records
        if not path.exists() and _git(folder, "cat-file", "-e", f"HEAD:./{path.name}") is not None
    ]
    logged = [entry["run_id"] for entry in heldout.held_out_runs(folder)]
    for path in outputs:
        first = parse_json(read_text(path).split("\n", 1)[0], path.name)
        if not isinstance(first, dict) or first.get("run_id") not in logged:
            found.append(f"{path.name}: its run is not in the ledger")
    if (folder / heldout.FREEZE).exists() and not heldout.freeze_is_logged(folder):
        found.append(f"{heldout.FREEZE}: this freeze is not in the ledger")
    record = heldout.verified_record(dataset, evidence)
    if record is not None:
        rows = heldout.raw_output(evidence, str(record["run_id"]))
        if rows is None:
            return [*found, f"{heldout.VALIDATION}: the raw output of its run is missing"]
        report = json.loads(json.dumps(heldout.recomputed(dataset, rows)))
        expected = {name: report[name] for name in ("metrics", "labelled", "unsure")}
        expected |= {
            "rule_outcome": report["status"],
            "status": heldout.capped(report["status"], dataset.manifest.labelled_by),
        }
        found += [
            f"{heldout.VALIDATION}: {name}: not what the raw output gives"
            for name, value in expected.items()
            if record.get(name) != value
        ]
    return found


def main() -> int:
    found = mistakes(FOLDER, heldout.evidence_of(FOLDER))
    for mistake in found:
        print(mistake)
    print(f"held-out records: {len(found)} mistakes")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
