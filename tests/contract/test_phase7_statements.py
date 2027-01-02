"""False statements in the documents of Phase 7, and that every one is noticed (AR-24).

Each entry changes one true statement of a document into a false one. Not checkable, so nobody may
rely on it: a new false sentence in words of its own, a reason or an interpretation, a limitation
that is left out unless facts.json quotes it, and hours or free memory in the diary.
"""

import json

import check_docs
import phase7_facts
import pytest

G, RES, REP = phase7_facts.GUIDE, phase7_facts.RESULTS, phase7_facts.REPORT
README, MANIFEST = "README.md", phase7_facts.MANIFEST
REVIEW = "docs/evidence/phase-7/self-review.md"
RULES = "docs/phase-7/PREREGISTRATION.md"

FALSE: dict[str, list[tuple[str, str, str]]] = {
    "exit codes": [
        (G, "| 20 | `SCENARIO_REFUSED` |", "| 21 | `SCENARIO_REFUSED` |"),
        (G, "but runs are missing or invalid", "and nothing is missing"),
        (G, "whatever it says of a detector", "if every detector is good"),
    ],
    "scenarios": [
        (G, "50, 150, 300, 450 *, 700 *, 1400 *", "50, 150, 300 *, 450 *, 700 *, 1400 *"),
        (G, "| `no-fault@1` | fixture |", "| `no-fault@1` | live-model |"),
        (G, "| 5 and 80 |", "| 5 and 20 |"),
        (G, "A degraded stub gives a share", "A weaker model gives a share"),
        (G, "`latency-increase@1`", "`latency-increase@2`"),
    ],
    "the rule": [
        (G, "at least | 0.80 |", "at least | 0.50 |"),
        (G, "at most | 0.05 |", "at most | 0.10 |"),
    ],
    "judge and labels": [
        (RES, "Its status is ADVISORY.", "The judge is trusted now."),
        (RES, "The faults are made by a program.", "The labels are human-validated."),
    ],
    "gates": [
        (RES, "No gate is closed by these results.", "P7-4 is closed by these results."),
        (G, "**What a result means.**", "P7-12 is not closed. **What a result means.**"),
    ],
    "claims": [
        (G, "it is no comparison with another product", "it is better than another product"),
        (REP, "**What this does not say:**", "It outperforms every other tool."),
        (README, "not on faults of real operation", "and on faults of real operation"),
    ],
    "held-out, fixture": [
        (RES, "| `quality` | 0 of 40 |", "| `quality` | 4 of 40 |"),
        (RES, "0.000 [0.000, 0.088]", "0.000 [0.000, 0.045]"),
        (RES, "missed in all 40 runs", "missed in some of 40 runs"),
        (RES, "| `quality` | 6 of 20 |", "| `quality` | 16 of 20 |"),
        (RES, "0 / 1 / 80 / 59", "0 / 0 / 80 / 60"),
        (RES, "738 s [684, 898]", "73 s [68, 89]"),
        (RES, "**Three false alerts.**", "**No false alert.**"),
    ],
    "held-out, synthetic": [
        (RES, "| `quality` | 17 of 20 |", "| `quality` | 20 of 20 |"),
        (RES, "| `quality` | 15 of 20 |", "| `quality` | 20 of 20 |"),
        (RES, "| 21 | 1 | 32 / 1 / 48 / 59 |", "| 21 | 0 | 32 / 0 / 48 / 60 |"),
        (RES, "nothing about a real retrieval", "something about a real retrieval"),
    ],
    "live runs": [
        (
            RES,
            "| `live-prompt-regression@1` | degraded | yes | `quality` | 0 of 1 |",
            "| `live-prompt-regression@1` | degraded | yes | `quality` | 1 of 1 |",
        ),
        (RES, "| 1 of 1 | 1062 s |", "| 1 of 1 | 62 s |"),
        (RES, "47 questions failed, and no detector reported it.", "No question failed."),
        (REP, "these are single events without a share", "these are proofs with a share"),
    ],
    "the gate, live": [
        (
            RES,
            "| `sample-rag@3` | yes | inconclusive | 12 |",
            "| `sample-rag@3` | yes | fail | 10 |",
        ),
        (
            RES,
            "| `sample-rag@5` | yes | inconclusive | 12 |",
            "| `sample-rag@5` | yes | pass | 0 |",
        ),
        (RES, "| -0.117 | -0.250 to 0.008 |", "| -0.117 | -0.150 to -0.108 |"),
        (RES, "**P6-10 stays open.**", "**P6-10 is met.**"),
        (REP, "**Two of four expectations were not met.**", "**Every expectation was met.**"),
    ],
    "calibration": [
        (RES, "| `quality` | 4 of 5 |", "| `quality` | 5 of 5 |"),
        (RES, "| `latency` | 3 of 5 |", "| `latency` | 5 of 5 |"),
        (RES, "0 / 0 / 42 / 33", "42 / 0 / 0 / 33"),
    ],
    "controls": [
        (RES, "| `control-random` | 38 of 60 |", "| `control-random` | 0 of 60 |"),
        (RES, "1.000 [0.955, 1.000] | **weak**", "1.000 [0.955, 1.000] | **meets the bar here**"),
        (RES, "0.091 [0.075, 0.107]", "0.011 [0.005, 0.017]"),
    ],
    "what the gate can see": [
        (RES, "0.725 of 40 **over**", "0.725 of 40"),
        (RES, "1.000 of 20 **too few**", "1.000 of 20"),
        (RES, "| no passages | 100% | undefined of 0", "| no passages | 100% | 0.000 of 0"),
    ],
    "stored results": [
        (RES, "| `da5aa74942ed` | 640 | 640 | 0 |", "| `da5aa74942ed` | 640 | 639 | 1 |"),
        (RES, "| `held-out-fixture-2` | fixture |", "| `held-out-fixture-2` | live-model |"),
        (
            RES,
            "| `held-out-synthetic-1` | synthetic | held-out | `24b05381ee7a` |",
            "| `held-out-synthetic-1` | synthetic | held-out | `bd6f1f1deb32` |",
        ),
        (
            REP,
            "| `calibration-fixture-1` | fixture | calibration |",
            "| `calibration-fixture-1` | fixture | held-out |",
        ),
    ],
    "manifest": [
        (MANIFEST, "0eb7c088fffcbd92", "0eb7c088fffcbd93"),
        (
            MANIFEST,
            "(outputs/held-out-fixture-2/results.json) | fixture |",
            "(outputs/held-out-fixture-2/results.json) | live-model |",
        ),
        (MANIFEST, "| [gate-fixture.json](outputs/gate-fixture.json) |", "| gate-fixture.json |"),
        (MANIFEST, "(outputs/probes.txt)", "(outputs/probes-2.txt)"),
    ],
    "rules fixed before": [
        (RULES, "is invalid", "is valid"),
        (
            RULES,
            "So scenario 1 is expected to be missed.",
            "So scenario 1 is expected to be found.",
        ),
        (RULES, "then the part is not run", "then the part is run"),
    ],
    "CI runs and mutations": [
        ("docs/phase-7/PROGRESS.md", "53052308698 red", "53052308698 green"),
        (REVIEW, "**74 of 85 mutations**", "**84 of 85 mutations**"),
        (REVIEW, "**85 of 85 mutations**", "**95 of 95 mutations**"),
    ],
    "the report": [
        (REP, "| P7-2 | closed as limited (", "| P7-2 | closed ("),
        (REP, "| P7-6 | closed as limited (", "| P7-6 | closed ("),
        (REP, "## 1. Verdict", "P7-9 is still open."),
        (REP, "| Integration, each test alone |", "| Integration |"),
        (REP, "| P7-D24 |", "| P7-D25 |"),
        (REP, "This is not an independent validation.", "This is an independent validation."),
        (REP, "missed the two degraded prompts", "found the two degraded prompts"),
        (REP, "was started twice on the held-out", "was started once on the held-out"),
        (REP, "Its status is ADVISORY", "The judge was validated by humans"),
        (REVIEW, "It is not an independent audit", "It is an independent audit"),
    ],
}


def _all() -> list[tuple[str, str, str, str]]:
    return [(kind, *one) for kind, some in FALSE.items() for one in some]


def _with(path: str, old: str, new: str) -> phase7_facts.Read:
    def read(name: str) -> str:
        text = check_docs._read(name)
        return text.replace(old, new, 1) if name == path else text

    return read


def test_there_are_enough_false_statements_of_phase_7() -> None:
    entries = _all()
    assert len({one[1:] for one in entries}) == len(entries)
    assert len(entries) >= 50
    assert len(FALSE) >= 10
    counts = json.loads(check_docs._read(phase7_facts.FACTS))["counts"]
    assert f"{len(entries)} of {len(entries)}" in counts  # The number that the records state.


@pytest.fixture(scope="module")
def before() -> set[str]:
    return set(phase7_facts.mistakes(check_docs._read))


@pytest.mark.parametrize(("kind", "path", "old", "new"), _all())
def test_every_false_statement_of_phase_7_is_noticed(
    before: set[str], kind: str, path: str, old: str, new: str
) -> None:
    assert before == set()
    assert old in check_docs._read(path)
    assert list(phase7_facts.mistakes(_with(path, old, new)))


# ----- after the audit of 2027-01-01


def test_the_two_prompts_are_shown_apart() -> None:
    """B-1: one prompt lowers groundedness and one raises it, 20 fixture runs each."""
    table = phase7_facts.prompts()
    assert "| fixture | held-out | `degraded` | 0 of 20 | 0.000 to 0.168 | -0.036 |" in table
    assert "| fixture | held-out | `degraded-2` | 0 of 20 | 0.000 to 0.168 | +0.073 |" in table
    for path in (phase7_facts.ADDENDUM, RES, REP):
        assert table in check_docs._read(path)
        assert list(
            phase7_facts.mistakes(_with(path, "| 0 of 20 | 0.000 to 0.168 |", "| 1 of 20 |"))
        )


def test_runs_and_false_alerts_by_kind() -> None:
    """B-2: a line for each kind and none for a sum."""
    rows = [line.split(" | ") for line in phase7_facts.by_kind().splitlines()[2:]]
    found = {row[0].strip("| "): [int(cell.strip(" |")) for cell in row[1:]] for row in rows}
    assert found == {
        "fixture": [80, 80, 480, 0, 1, 2],
        "synthetic": [80, 0, 200, 0, 1, 0],
        "live-model": [1, 0, 5, 0, 0, 0],
    }
