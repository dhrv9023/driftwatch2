"""Every document against the facts of Phase 6 (scripts/phase6_facts.py), and that it can fail."""

import check_docs
import phase6_facts
import pytest

RESULTS, REPORT, STATUS = phase6_facts.RESULTS, phase6_facts.REPORT, phase6_facts.STATUS
PLAN, PROGRESS = "docs/phase-6/PLAN.md", "docs/phase-6/PROGRESS.md"

ALTERED = [
    # Results.
    (RESULTS, "| 30 | 30 | 0 | 0 | 0 |", "| 30 | 29 | 0 | 1 | 0 |"),
    (RESULTS, "0 false fails in 30 trials", "0 false fails in 40 trials"),
    (RESULTS, "A/A test: PASS", "A/A test: INCONCLUSIVE"),
    (RESULTS, "degraded prompt: inconclusive", "degraded prompt: regression"),
    (RESULTS, "reworded prompt: pass", "reworded prompt: inconclusive"),
    (RESULTS, "| i2-degraded | inconclusive | 12 |", "| i2-degraded | regression | 10 |"),
    (RESULTS, "-0.1582 to 0.09319", "-0.1482 to 0.09319"),
    (RESULTS, "4 of 4 repeated decisions", "3 of 4 repeated decisions"),
    (RESULTS, "| 0 of 120, 3 of 120, 0 of 120 |", "| 0 of 120, 0 of 120, 0 of 120 |"),
    # The report and the status.
    (REPORT, "0 false fails in 30 trials", "1 false fails in 30 trials"),
    (REPORT, "165 passed", "166 passed"),
    (REPORT, "52209006942", "52209006943"),
    (REPORT, "degraded prompt: inconclusive", "degraded prompt: regression"),
    (STATUS, "degraded prompt: inconclusive", "degraded prompt: regression"),
    (STATUS, "P6-1 to P6-14 are open", "P6-1 to P6-14 are closed"),
    # CI, the judge and the source itself.
    (PROGRESS, "run 52157221609 on `16aafcb`", "run 52157221608 on `16aafcb`"),
    (REPORT, "The judge is ADVISORY", "The judge is trusted"),
    (REPORT, "labels are made by an AI", "labels are human-validated"),
    (phase6_facts.FACTS, '"false fail": 0', '"false fail": 1'),
]


def test_the_documents_agree_with_the_facts_of_phase_6() -> None:
    assert list(phase6_facts.mistakes(check_docs._read)) == []


@pytest.mark.parametrize(("path", "old", "new"), ALTERED)
def test_an_altered_statement_of_phase_6_is_noticed(path: str, old: str, new: str) -> None:
    assert old in check_docs._read(path)

    def read(name: str) -> str:
        text = check_docs._read(name)
        return text.replace(old, new, 1) if name == path else text

    assert list(phase6_facts.mistakes(read))


def test_a_trial_is_counted_by_its_worst_rule() -> None:
    def outcome(verdicts: list[str], *reasons: str) -> str:
        return phase6_facts._outcome_of_trial(
            {
                "rules": [{"verdict": verdict} for verdict in verdicts],
                "reasons": [{"code": code} for code in ("aa_not_run", *reasons)],
            }
        )

    assert outcome(["pass", "pass"]) == "pass"
    assert outcome(["pass", "inconclusive"]) == "inconclusive"
    assert outcome(["inconclusive", "fail"]) == "false fail"
    assert outcome(["fail"], "failure_rate_exceeded") == "invalid"
