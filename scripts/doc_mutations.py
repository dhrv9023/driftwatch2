"""How many false statements does ``poe check-docs`` notice? A measurement, not a test (AR-23).

    uv run --locked python scripts/doc_mutations.py --set T --phase 6 [--part 1/4] [--json FILE]

Two sets of false statements, committed before the check was changed (P6-D39):

- **T**, for tuning: may be read while the check is improved;
- **H**, held back: run once against the improved check, and never used to improve it.

Each has two parts. **Numbers:** 40 numbers of the documents of one phase are altered, one at a
time. Which ones follows from SHA-256 over a fixed seed, the path and the line, so a change in one
line does not move the choice in the others. No number can be in both sets. **Sentences:** chosen
false sentences from tests/contract/data/false-statements-{T,H}.json, put at the end of a document
or in the place of a true one.

"Noticed" means: at least one mistake is reported that the unaltered documents do not have. The
program changes no file; the checks get an altered text in the place of the file.
"""

import argparse
import hashlib
import importlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Final

SEED: Final = "driftwatch-doc-mutations-1"
NUMBERS: Final = 40
STATUS: Final = ("docs/PROJECT_STATUS.md",)
DOCUMENTS: Final[dict[str, tuple[str, ...]]] = {
    "6": (
        "docs/evidence/phase-6/completion-report.md",
        "docs/evidence/phase-6/results.md",
        "docs/evidence/phase-6/results-v2.md",
        "docs/phase-6/release-gate.md",
        "docs/phase-6/PLAN.md",
        "docs/phase-6/PROGRESS.md",
        "docs/evidence/phase-6/self-review.md",
        "docs/ADR/0022-phase-6-decisions.md",
    ),
    "6a": (
        "docs/evidence/phase-6a/completion-report.md",
        "docs/evidence/phase-6a/results.md",
        "docs/phase-6a/live-detection.md",
        "docs/phase-6a/PLAN.md",
        "docs/phase-6a/PROGRESS.md",
        "docs/evidence/phase-6a/self-review.md",
        "docs/ADR/0023-phase-6a-decisions.md",
    ),
    "7": (
        "docs/evidence/phase-7/completion-report.md",
        "docs/evidence/phase-7/results.md",
        "docs/benchmark-methodology.md",
        "docs/phase-7/benchmark.md",
        "docs/phase-7/PLAN.md",
        "docs/phase-7/PROGRESS.md",
        "docs/evidence/phase-7/self-review.md",
        "docs/ADR/0024-phase-7-decisions.md",
    ),
}
# The same form of number as the audit of 2027-01-01 altered, references to sections included.
NUMBER: Final = re.compile(r"(?<![\w.\-/`#@])\d+(?:\.\d+)?(?![\w\-/`])")


def _hash(*parts: object) -> str:
    return hashlib.sha256("|".join(map(str, parts)).encode("utf-8")).hexdigest()


def _altered(value: str) -> str:
    if "." in value:
        return f"{float(value) + 0.37:.{len(value.split('.')[1])}f}"
    return str(int(value) + 7)


def numbers(texts: dict[str, str], which: str) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    for path, text in texts.items():
        begin, generated = 0, False
        for line in text.splitlines(keepends=True):
            generated = not line.startswith("<!-- /") and (generated or line.startswith("<!-- "))
            for n, match in enumerate(NUMBER.finditer(line)):
                key = _hash(SEED, path, line.strip(), n)
                if ("T" if int(key[-1], 16) % 2 else "H") == which:
                    new = _altered(match[0])
                    at = begin + match.start()
                    found.append(
                        {
                            "key": key,
                            "path": path,
                            "category": "number, generated table" if generated else "number, prose",
                            "what": f"{line[max(0, match.start() - 40) : match.start()].strip()}"
                            f"[{match[0]} -> {new}]{line[match.end() : match.end() + 25].strip()}",
                            "text": text[:at] + new + text[at + len(match[0]) :],
                        }
                    )
            begin += len(line)
    return sorted(found, key=lambda one: one["key"])[:NUMBERS]


def sentences(root: Path, texts: dict[str, str], which: str, phase: str) -> list[dict[str, str]]:
    file = root / f"tests/contract/data/false-statements-{which}.json"
    if not file.exists():  # A branch that does not have this program yet.
        file = Path(__file__).resolve().parents[1] / f"tests/contract/data/{file.name}"
    found: list[dict[str, str]] = []
    for one in json.loads(file.read_text("utf-8"))[phase]:
        path, new = one["path"], one["false"]
        text = texts.get(path) or (root / path).read_text("utf-8")
        if old := one.get("instead_of"):
            if old not in text:
                raise SystemExit(f"{path}: {old!r} is not there; the sentence cannot be altered")
            text = text.replace(old, new, 1)
        else:
            text = text.rstrip("\n") + f"\n\n{new}\n"
        found.append({"path": path, "category": one["category"], "what": new, "text": text})
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--set", choices=("T", "H"), required=True)
    parser.add_argument("--phase", choices=tuple(DOCUMENTS), required=True)
    parser.add_argument("--part", default="1/1", help="2/4: the second quarter of the statements")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    root: Path = args.root.resolve()
    sys.path.insert(0, str(root / "scripts"))
    check: Any = importlib.import_module("check_docs")
    read, kept = check._read, dict[str, str]()

    def unaltered(path: str) -> str:
        if path not in kept:
            kept[path] = read(path)
        return kept[path]

    texts = {path: (root / path).read_text("utf-8") for path in DOCUMENTS[args.phase]}
    todo = numbers(texts, args.set) + sentences(root, texts, args.set, args.phase)
    part, parts = map(int, args.part.split("/"))
    check._read = unaltered
    begin = time.monotonic()
    before = set(check.mistakes())
    once = time.monotonic() - begin
    results: list[dict[str, Any]] = []
    for one in todo[part - 1 :: parts]:
        check._read = lambda path, one=one: one["text"] if path == one["path"] else unaltered(path)
        try:
            new = sorted(set(check.mistakes()) - before)
        except (ValueError, KeyError, IndexError) as error:  # The check stops: noticed as well.
            new = [f"stopped: {type(error).__name__}"]
        results.append({k: one[k] for k in ("path", "category", "what")} | {"noticed_by": new[:1]})
    told: Counter[str] = Counter(one["category"] for one in results)
    noticed = Counter(one["category"] for one in results if one["noticed_by"])
    for name in sorted(told):
        print(f"{name}: {noticed[name]} of {told[name]} noticed")
    print(f"{len(before)} mistakes unaltered; the check took {once:.1f} s at first")
    if args.json:
        args.json.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
