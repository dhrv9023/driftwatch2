"""False statements in the documents of Phase 6 and that every one is noticed (audit finding F3).

Each entry changes one true statement of a document into a false one. The check must report every
one of them. Before the fix it reported 4 of the 28 of the audit; those are among them, in the
form that the documents have now.

Not checkable, and why, so nobody relies on it:

- a new false sentence in words of its own ("the model answers better now"): there is no source
  to compare a free sentence with;
- the reasons for a decision and the interpretation of a result: opinions, not figures;
- the wording of a limitation that is left out: what is missing is noticed only for the sentences
  that facts.json quotes;
- hours, durations and free memory in the diary (PROGRESS.md): written down by the builder, and no
  file holds them a second time.
"""

import json
from pathlib import Path

import check_docs
import phase6_facts
import phase6_statements
import pytest
from driftwatch_ingest import integrity

S, R, RES = phase6_facts.STATUS, phase6_facts.REPORT, phase6_facts.RESULTS
PLAN, RTM, GATE = phase6_statements.PLAN, phase6_statements.RTM, phase6_statements.GATE
ADR, MAN = phase6_statements.ADR, phase6_statements.MANIFEST
SELF = "docs/evidence/phase-6/self-review.md"
TRIAGE, PROGRESS = "docs/phase-6/audit-triage.md", "docs/phase-6/PROGRESS.md"
V1, V2 = "docs/phase-6/PREREGISTRATION.md", "docs/phase-6/PREREGISTRATION-v2.md"

FALSE = {
    "state of a gate": [
        (R, "**not met for the first half**; second half ready", "ready"),
        (R, "| **limited** | 0 false", "| ready | 0 false"),
        (R, "| P6-9 same decision again | ready |", "| P6-9 same decision again | closed |"),
        (R, "| P6-1 immutable versions | ready |", "| P6-1 immutable versions | limited |"),
        (R, "ready; **limited in use**", "ready"),
        (RES, "P6-10 is not met for a live model", "P6-10 is met for a live model"),
        (S, "One is not met: the", "All are met, also the"),
        (S, "P6-10 not met with a live model in test 1", "P6-10 met with a live model in test 1"),
        (S, "Gates P6-1 to P6-14 are open", "Gates P6-1 to P6-14 are closed"),
        (S, "has closed none of them", "has closed all of them"),
        (ADR, "**No gate is closed by these", "**Every gate is closed by these"),
        (R, "none has been decided", "all have been decided"),
    ],
    "judge and labels": [
        (R, "its labels are made by an AI", "its labels were made by a person"),
        (R, "The judge is ADVISORY", "The judge is TRUSTED"),
        (S, "The judge is ADVISORY and gates", "The judge is human-validated and gates"),
        (S, "the 160 labels are made by an AI", "the 160 labels are made by a person"),
        (RES, "by an AI and reviewed by nobody", "by an AI and reviewed by the owner"),
        (GATE, "## How it decides", "The judge is trusted now.\n\n## How it decides"),
    ],
    "thresholds": [
        (R, "tolerance 0.15; minimum 0.30", "tolerance 0.10; minimum 0.30"),
        (R, "| 3 repeats; 30 cases;", "| 5 repeats; 30 cases;"),
        (R, "minimum 0.30; P95", "minimum 0.50; P95"),
        (V1, "| Quality tolerance | 0.15 for", "| Quality tolerance | 0.25 for"),
        (V2, "0.10", "0.12"),
        (GATE, "version 2 has 0.10", "version 2 has 0.05"),
        (ADR, "is 0.10 instead of 0.15", "is 0.15 instead of 0.10"),
        ("release/policies/sample-rag-1.json", "0.15", "0.1"),
    ],
    "exit codes": [
        (GATE, "| 12 | `inconclusive` |", "| 13 | `inconclusive` |"),
        ("README.md", "11 (invalid) or 12 (inconclusive)", "12 (invalid) or 11 (inconclusive)"),
        (PLAN, "10 policy regression, 11 invalid or", "11 policy regression, 10 invalid or"),
        (PLAN, "(inconclusive, exit code 12)", "(inconclusive, exit code 10)"),
        (RES, "a regression, exit code 10", "a regression, exit code 11"),
        (RES, "inconclusive, exit code 12", "inconclusive, exit code 0"),
        (ADR, "0, 10, 11, 12 (D18)", "0, 1, 2, 3 (D18)"),
    ],
    "tests and mutations": [
        (R, "3,807 passed", "3,907 passed"),
        (R, "165 passed each time", "175 passed each time"),
        (R, "48 of 49 (the last", "49 of 49 (the last"),
        (SELF, "48 of 49 changes", "49 of 49 changes"),
        (SELF, "8 of 8 changes", "9 of 9 changes"),
        (TRIAGE, "4 of 28 false statements", "24 of 28 false statements"),
        (R, "3,807 passed, 0 failed", "3,807 passed, 2 failed"),
    ],
    "CI runs and commits": [
        (R, "| **red**: a test", "| green: a test"),
        (R, "52217308700", "52217308701"),
        (R, "52209006942 | green", "52209006942 | red"),
        (S, "`efc34fa` (run 52240222003)", "`efc34fa` (run 52204102959)"),
        (S, "independent audit of `1df3e98`", "independent audit of `d015841`"),
        (S, "merged into `main` (`efc34fa`)", "merged into `main` (`e73291e`)"),
        (R, "| `4eb1e78` to `c22279c` |", "| `4eb1e78` to `c22279d` |"),
    ],
    "rows of the matrix": [
        (R, "has 86 rows", "has 96 rows"),
        (RTM, "| live-model | open | decide P6-10 |", "| live-model | built | decide P6-10 |"),
        (RTM, "| open | supply the audit report |", "| verified | supply the audit report |"),
    ],
    "A/A test": [
        (R, "upper bound 0.095", "upper bound 0.050"),
        (RES, "| 0.0000 to 0.0950 |", "| 0.0000 to 0.0500 |"),
        (RES, "35 of the 40 cases had", "15 of the 40 cases had"),
        (S, "0 false fails in 30 trials", "0 false fails in 300 trials"),
        (RES, "A/A test: PASS", "A/A test: FAIL"),
    ],
    "live results": [
        (RES, "29 of the 40 cases, better for 5", "9 of the 40 cases, better for 5"),
        (RES, "better for 5 and worse for 6", "better for 5 and worse for 26"),
        (RES, "3 failed answers of 120", "1 failed answers of 120"),
        (TRIAGE, "0.029 (groundedness)", "0.290 (groundedness)"),
        (S, "degraded prompt: inconclusive", "degraded prompt: regression"),
        (RES, "4 of 4 repeated decisions", "2 of 4 repeated decisions"),
    ],
    "status of the ADR and the owner's decisions": [
        (ADR, "**Accepted by the owner**", "**Proposed to the owner**"),
        ("docs/ADR/README.md", "| Accepted (2026-12-28) |", "| Proposed (2026-12-28) |"),
        (R, "is **accepted** since", "is **rejected** since"),
        (PLAN, '"Run a second test"', '"Accept as limited"'),
        (PLAN, "never in the baseline must block", "never in the baseline need not block"),
        (PLAN, "from 0.15 to 0.10", "from 0.15 to 0.05"),
        (PLAN, "| O4 | Accepted: P6-D1 to P6-D25", "| O4 | Accepted: P6-D1 to P6-D37"),
        (ADR, "The owner decided on 2026-12-28", "The owner decided on 2026-12-27"),
        (S, "O1 to O4 on 2026-12-28", "O1 to O4 on 2026-12-20"),
    ],
    "kind of evidence and provenance": [
        (RES, "Kind: `live-model`.", "Kind: `stub`."),
        (MAN, "(outputs/proof-release.json) | stub", "(outputs/proof-release.json) | live-model"),
        (MAN, "| `4eb1e78+changes` |", "| `93f11ec` |"),
        (MAN, "`aa4c9655", "`ba4c9655"),
        (R, "Ten channels", "Twenty channels"),
        (R, "capture off and on: no hit", "capture off and on: a hit"),
    ],
    "state of the phases": [
        (S, "tagged `phase-5-complete`; its", "not tagged; its"),
        (S, "are released by that tag", "are not released yet"),
        (S, "it is not merged and not tagged**", "it is merged and tagged**"),
        (S, "the fixes were not audited again.** Gates", "the fixes were audited again.** Gates"),
        (TRIAGE, "| F1 | S1 |", "| F1 | S3 |"),
        (GATE, "The application cannot change or", "Nobody can change or"),
    ],
}
ALL = [(kind, *one) for kind, some in FALSE.items() for one in some]


def _with(path: str, old: str, new: str) -> phase6_facts.Read:
    def read(name: str) -> str:
        text = check_docs._read(name)
        return text.replace(old, new, 1) if name == path else text

    return read


def test_the_list_is_long_enough() -> None:
    assert len(FALSE) >= 9
    assert len({(path, old, new) for _, path, old, new in ALL}) == len(ALL) >= 45
    counts = json.loads(check_docs._read(phase6_facts.FACTS))["recorded"]["counts"]
    assert f"{len(ALL)} of {len(ALL)}" in counts  # The number that the records state.


@pytest.fixture(scope="module")
def before() -> set[str]:
    return set(phase6_facts.mistakes(check_docs._read))


@pytest.mark.parametrize(("kind", "path", "old", "new"), ALL)
def test_every_false_statement_is_noticed(
    before: set[str], kind: str, path: str, old: str, new: str
) -> None:
    assert before == set()
    assert old in check_docs._read(path)
    assert list(phase6_facts.mistakes(_with(path, old, new)))


def test_a_right_figure_elsewhere_does_not_hide_a_wrong_one() -> None:
    """The report states the bound in more than one table; each of them is compared."""
    text = check_docs._read(R)
    parts = text.split("upper bound 0.095")
    assert len(parts) > 2
    for place in range(1, len(parts)):
        begin, end = (
            "upper bound 0.095".join(parts[:place]),
            "upper bound 0.095".join(parts[place:]),
        )
        changed = f"{begin}upper bound 0.050{end}"

        def read(path: str, changed: str = changed) -> str:
            return changed if path == R else check_docs._read(path)

        found = list(phase6_facts.mistakes(read))
        assert any("upper bound 0.050" in one for one in found)


def test_the_manifest_agrees_with_the_files() -> None:
    facts = json.loads(check_docs._read(phase6_facts.FACTS))
    assert list(phase6_statements._manifest(check_docs._read, facts["recorded"])) == []


def test_a_file_without_an_entry_is_noticed() -> None:
    facts = json.loads(check_docs._read(phase6_facts.FACTS))
    line = next(one for one in check_docs._read(MAN).splitlines() if "proof-release.json](" in one)
    found = list(phase6_statements._manifest(_with(MAN, line, ""), facts["recorded"]))
    assert found == [f"{MAN}: outputs/proof-release.json is not listed"]


def test_the_document_says_who_can_rewrite_a_version() -> None:
    text = check_docs._read(GATE)
    assert "Whoever has the password of the owner can do everything" in text
    assert "is not found by it" in text


def test_the_committed_registry_listing_has_its_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With a listing made here; the one of the measurement is read by the check itself."""
    listing: dict[str, object] = {
        "format": integrity.FORMAT,
        "versions": [["p", "prompt", "a", 1, "0" * 64]],
        "runs": [],
        "chains": [],
    }
    listing["digest"] = integrity.digest(listing)
    file = tmp_path / phase6_statements.LISTING
    file.parent.mkdir(parents=True)
    monkeypatch.setattr(phase6_statements, "ROOT", tmp_path)

    def found(report: str) -> list[str]:
        file.write_text(json.dumps(listing), encoding="utf-8")
        texts = {phase6_statements.LISTING: file.read_text("utf-8"), R: report}
        return list(phase6_statements._registry(texts.__getitem__))

    said = f"Registry digest `{listing['digest']}`"
    assert found(said) == []
    assert len(found("Registry digest `0`")) == 1
    listing["versions"] = [["p", "prompt", "a", 1, "1" * 64]]  # A version was written anew.
    assert len(found(said)) == 2
