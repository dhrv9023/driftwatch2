"""Do the stored release decisions still say what they said? uv run --locked poe check-decisions

Two parts (ADR-0022 D21). The committed decisions in docs/evidence/phase-6: each is decided again
from the saved run beside it, and must be the same byte for byte; this needs no service and runs
in CI. With ``--database``, also the chain of the decisions in PostgreSQL.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Final

from driftwatch_core.settings import load_settings
from driftwatch_evaluations.files import Refused, parse_json, read_text
from driftwatch_evaluations.release.decision import FORMAT, JudgeRecord, decide
from driftwatch_evaluations.release.policy import policy_of
from driftwatch_evaluations.release.report import json_text, markdown_text
from driftwatch_evaluations.release.saved import BadRun, load_run
from driftwatch_evaluations.release.verify import Checked
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.decisions import DecisionStore
from driftwatch_ingest.evaluations import WriteFailed

EVIDENCE: Final = Path(__file__).resolve().parents[1] / "docs" / "evidence" / "phase-6"


def problem(folder: Path) -> str | None:
    """What is wrong with the decision in this folder, or None."""
    try:
        stored = read_text(folder / "decision.json")
        value: Any = parse_json(stored, "decision.json")
        run = load_run(folder / "saved-run.json")
        content = {name: item for name, item in value["policy"].items() if name != "sha256"}
        judge = value["judge"]
        record = None
        if judge["record"] is not None:
            binding = run["judge"].get("binding", {}) if judge["matches"] else {}
            record = JudgeRecord(judge["record"], judge["labelled_by"], binding)
        checked = None  # Format 1: the two decisions of test 1.
        if value["format"] == FORMAT:
            seen = value["verified"]
            found = tuple((item["code"], item["where"]) for item in seen["findings"])
            checked = Checked(seen["origin"], found)
        artifact = decide(run, policy_of(content, "policy"), record, checked).artifact
        report = read_text(folder / "decision.md")
    except (Refused, BadRun) as error:
        return str(error)
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        return f"decision.json: not a decision ({type(error).__name__})"
    if json_text(artifact) != stored:
        return "decision.json: the saved run gives another decision"
    if markdown_text(artifact) != report:
        return "decision.md: the saved run gives another report"
    return None


def main(arguments: Sequence[str] | None = None, evidence: Path = EVIDENCE) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("--database", action="store_true", help="also check PostgreSQL")
    given = parser.parse_args(arguments)
    wrong = []
    folders = sorted(path.parent for path in evidence.rglob("decision.json"))
    for folder in folders:
        found = problem(folder)
        if found is not None:
            wrong.append(f"{folder.name}: {found}")
    print(f"{len(folders)} committed decisions")
    if given.database:
        engine = make_engine(load_settings())
        try:
            count, broken = DecisionStore(engine).check()
        except WriteFailed as error:
            print(f"not ready: PostgreSQL ({error})", file=sys.stderr)
            return 3
        finally:
            engine.dispose()
        print(f"{count} decisions in PostgreSQL")
        wrong += broken
    for line in wrong:
        print(f"WRONG {line}")
    print(f"{len(wrong)} mistakes")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
