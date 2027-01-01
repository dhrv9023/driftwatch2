"""Is the code still the one that the held-out live run used? uv run --locked poe check-code-pins

The freezes of Phase 7 hold hashes of values, scenarios and scoring, and not of all the code that
makes a detection (audit finding B-3). ``benchmarks/code-pins-N.json`` names every such file with
its Git blob hash at the commit of the run. The newest list is in force. Checked here:

* a list is never changed or removed once it is committed;
* its hashes are those of the files at the commit that it names;
* what it says of each stored result is true: at that commit the same files, but for those named;
* the files in the working tree are those of the list in force, with none added or missing.

Whoever changes one of these files on purpose adds the next list, with a reason:
``python scripts/check_code_pins.py --new "why"`` prints it. The stored results then belong to
older code, which their own list still names.

List 1 was written after the run, from the Git history. It shows which code was used; it is no
freeze made beforehand. It finds changes, it cannot prevent them.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Final

from check_held_out import _git, _versions, in_git

ROOT: Final = Path(__file__).resolve().parents[1]
RESULTS: Final = "docs/evidence/phase-7/outputs/{}/results.json"
# By role. A name that ends in "/" is everything below it, so that a new file counts as a change.
PINNED: Final[dict[str, tuple[str, ...]]] = {
    "detector": (
        "packages/detection/src/",
        "packages/ingest/src/driftwatch_ingest/detection_store.py",
        "packages/evaluations/src/driftwatch_evaluations/claims.py",
        "packages/evaluations/src/driftwatch_evaluations/evaluators.py",
        "packages/evaluations/src/driftwatch_evaluations/words.py",
        "migrations/versions/0008_live_detection.py",
    ),
    "runner": (
        "apps/detector/src/",
        "apps/cli/src/driftwatch_cli/benchmark.py",
        "apps/cli/src/driftwatch_cli/benchmark_command.py",
        "apps/cli/src/driftwatch_cli/benchmark_engine.py",
        "apps/cli/src/driftwatch_cli/benchmark_faults.py",
        "apps/cli/src/driftwatch_cli/benchmark_store.py",
        "scripts/benchmark_live.py",
    ),
    "planner and scoring": ("packages/benchmark/src/",),
    "scenarios": (
        "apps/cli/src/driftwatch_cli/benchmark_traffic.py",
        "scripts/benchmark_files.py",
        "benchmarks/scenarios/",
        "benchmarks/fixture-1.json",
        "benchmarks/synthetic-1.json",
        "benchmarks/live-1.json",
        "benchmarks/splits.json",
    ),
}
Json = dict[str, Any]


def _role(path: str) -> str | None:
    for role, names in PINNED.items():
        if any(path.startswith(name) if name.endswith("/") else path == name for name in names):
            return role
    return None


def at_commit(root: Path, commit: str) -> dict[str, str] | None:
    """The blob hash of every pinned file in a commit."""
    text = _git(root, "-c", "core.quotePath=false", "ls-tree", "-r", "--full-tree", commit)
    if text is None:
        return None
    lines = (line.split("\t", 1) for line in text.splitlines())
    return {path: left.split()[2] for left, path in lines if _role(path)}


def blob(path: Path) -> str:
    """As Git names a text file, whatever line ends the checkout has."""
    content = path.read_bytes().replace(b"\r\n", b"\n")
    head = f"blob {len(content)}\0".encode()
    return hashlib.sha1(head + content, usedforsecurity=False).hexdigest()


def named(content: Json) -> dict[str, str]:
    """The hash of every file of a list. A line is "blob <hash> <name>", as Git prints a tree: a
    hash right after a name like "tokens-input-1.json" looks like a token to the secret scan."""
    lines = (line.split(" ", 2) for role in content["files"].values() for line in role)
    return {path: found for _, found, path in lines}


def in_use(root: Path) -> dict[str, str]:
    """The pinned files as they are in the working tree, without what Python leaves there."""
    found = {}
    for name in (one for names in PINNED.values() for one in names):
        path = root / name
        files = path.rglob("*") if name.endswith("/") else [path]
        for file in files:
            if file.is_file() and "__pycache__" not in file.parts:
                found[file.relative_to(root).as_posix()] = blob(file)
    return found


def lists(root: Path) -> list[Path]:
    found = (root / "benchmarks").glob("code-pins-*.json")
    numbered = {int(m[1]): p for p in found if (m := re.fullmatch(r"code-pins-(\d+)", p.stem))}
    return [numbered[n] for n in sorted(numbered)]


def made(root: Path, commit: str, reason: str) -> Json:
    files = at_commit(root, commit) or {}
    roles = {r: [f"blob {h} {p}" for p, h in files.items() if _role(p) == r] for r in PINNED}
    return {"format": "driftwatch-code-pins/1", "commit": commit, "reason": reason,
            "results": {}, "files": roles}  # fmt: skip


def _differences(one: dict[str, str], other: dict[str, str]) -> list[str]:
    return sorted(p for p in one.keys() | other.keys() if one.get(p) != other.get(p))


def _list(root: Path, path: Path) -> list[str]:
    """One list against the Git history."""
    content, name = json.loads(path.read_text("utf-8")), path.name
    pinned = named(content)
    found = [] if str(content["reason"]).strip() else [f"{name}: no reason"]
    if not in_git([path]):
        found.append(f"{name}: not committed as it is now")
    text = path.read_text("utf-8").replace("\r\n", "\n")
    if any(old != text for old in _versions(path)):
        found.append(f"{name}: differs from a committed version")
    there = at_commit(root, content["commit"])
    if (
        there is None
        or _git(root, "merge-base", "--is-ancestor", content["commit"], "HEAD") is None
    ):
        return [*found, f"{name}: its commit is not in the history"]
    wrong = [p for p, h in pinned.items() if there.get(p) != h]
    found += [f"{name}: {p}: not the file of that commit" for p in sorted(wrong)]
    for result, told in content["results"].items():
        stored = json.loads((root / RESULTS.format(result)).read_text("utf-8"))
        if stored["header"]["commit"] != told["commit"][:12]:
            found.append(f"{name}: {result} was made at another commit")
        used = at_commit(root, told["commit"]) or {}
        if sorted(p for p, h in pinned.items() if used.get(p) != h) != told["other_files"]:
            found.append(f"{name}: {result}: other files differ than the list says")
    return found


def mistakes(root: Path) -> list[str]:
    shallow = _git(root, "rev-parse", "--is-shallow-repository")
    if shallow is None or shallow.strip() == "true":
        return ["the Git history is missing or not complete, so nothing can be compared"]
    there = lists(root)
    names = _git(root, "log", "--full-history", "--format=", "--name-only", "HEAD", "--",
                 "benchmarks/code-pins-*.json")  # fmt: skip
    gone = {name for name in (names or "").split("\n") if name and not (root / name).exists()}
    found = [f"{name}: was committed and is missing" for name in sorted(gone)]
    if not there:
        return [*found, "there is no list of the code of the benchmark"]
    for path in there:
        found += _list(root, path)
    newest = json.loads(there[-1].read_text("utf-8"))
    pinned = named(newest)
    hint = f"not the file that {there[-1].name} names; a wanted change needs the next list"
    return found + [f"{path}: {hint}" for path in _differences(pinned, in_use(root))]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("--new", metavar="REASON", help="print a list of the files of HEAD")
    reason = parser.parse_args().new
    if reason is not None:
        head = (_git(ROOT, "rev-parse", "HEAD") or "").strip()
        print(json.dumps(made(ROOT, head, reason), indent=1))
        return 0
    found = mistakes(ROOT)
    for mistake in found:
        print(mistake)
    print(f"code of the benchmark: {len(in_use(ROOT))} files, {len(found)} mistakes")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
