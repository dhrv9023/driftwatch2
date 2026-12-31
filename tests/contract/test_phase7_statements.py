"""False statements in the documents of Phase 7, and that every one is noticed (AR-24).

Each entry changes one true statement of a document into a false one. Not checkable, so nobody may
rely on it: a new false sentence in words of its own, a reason or an interpretation, a limitation
that is left out unless facts.json quotes it, and hours or free memory in the diary.
"""

import json

import check_docs
import phase7_facts
import pytest

G, RES = phase7_facts.GUIDE, phase7_facts.RESULTS
README = "README.md"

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
        (G, "**What a result means.**", "P7-12 was closed. **What a result means.**"),
    ],
    "claims": [
        (G, "it is no comparison with another product", "it is better than another product"),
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
