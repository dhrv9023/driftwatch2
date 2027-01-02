"""False statements in the documents of Phase 6A, and that every one is noticed (AR-24).

Each entry changes one true statement of a document into a false one. Not checkable, so nobody may
rely on it: a new false sentence in words of its own, a reason or an interpretation, a limitation
that is left out unless facts.json quotes it, and hours or free memory in the diary.
"""

import json

import check_docs
import detector_seed_sweep
import phase6a_facts
import pytest

G, RES = phase6a_facts.GUIDE, phase6a_facts.RESULTS
PRE = phase6a_facts.PREREGISTRATION
REP, MAN = phase6a_facts.REPORT, phase6a_facts.MANIFEST
README, ADR = "README.md", "docs/ADR/0023-phase-6a-decisions.md"

FALSE = {
    "pre-registration": [
        (PRE, "Minimum sample, window | 40", "Minimum sample, window | 30"),
        (PRE, "at most 0.01 (at most 4 of", "at most 0.05 (at most 4 of"),
        (PRE, "at least 80 % of its windows `ok`", "at least 50 % of its windows `ok`"),
        (PRE, "within 150 s of the stop", "within 350 s of the stop"),
        (PRE, "**Target to detect** | **1.5 times**", "**Target to detect** | **2 times**"),
        (PRE, "at least 0.85 of the throughput", "at least 0.75 of the throughput"),
    ],
    "sweep": [
        (RES, "| 1.5 | 98.1% | 1.35 |", "| 1.5 | 99.1% | 1.35 |"),
        (RES, "| 1.5 | 97.0% | 1.5 |", "| 1.5 | 97.0% | 1.35 |"),
        (RES, "| 0 | 0.0030 | met |", "| 1 | 0.0030 | met |"),
        (RES, "0.0030", "0.0003"),
        (RES, "| 60 and 180 | 0.5 |", "| 30 and 90 | 0.5 |"),
        (RES, "97.5% | 0.5 | 0 | 0.0030 | met", "97.5% | 0.5 | 0 | 0.0030 | **not met**"),
    ],
    "levels of the sweep": [
        (RES, "| `latency` | 1.25 | 466 | 534 |", "| `latency` | 1.25 | 866 | 134 |"),
        (RES, "| `tokens-output` | 1.35 | 792 |", "| `tokens-output` | 1.35 | 802 |"),
        (RES, "| `quality` | 0.4 | 784 | 216 |", "| `quality` | 0.4 | 984 | 16 |"),
        (RES, "| `tokens-input` | 1.1 | 3 | 997 |", "| `tokens-input` | 1.1 | 0 | 1000 |"),
    ],
    "thresholds of the detectors": [
        (G, "median at least 1.25 times", "median at least 1.1 times"),
        (G, "mean at least 0.20 lower", "mean at least 0.10 lower"),
        (G, "p < 0.001", "p < 0.05"),
        (G, "| 2 times |", "| 3 times |"),
        (G, "| 60 and 180 |", "| 40 and 120 |"),
        (G, "75%, at most 200 and 400", "100%, at most 200 and 400"),
        (G, "| 10 minutes |", "| 5 minutes |"),
    ],
    "states": [
        (G, "| `not_evaluable` | `capture_off` |", "| `ok` | `capture_off` |"),
        (G, "| `insufficient_data` | `no_events` |", "| `ok` | `no_events` |"),
        (G, "| `insufficient_data` | `uneven_window` |", "| `detected` | `uneven_window` |"),
        (G, "| `detected` | `shift` | both conditions", "| `detected` | `shift` | one condition"),
        (G, "| `no_events` | no event in the window", "| `no_events` | no event for a day"),
    ],
    "metrics": [
        (G, "`driftwatch_detector_failures_total` | `detector` |", "`x_total` | `detector` |"),
        (G, "| `detector`, `severity` | New", "| `detector`, `project` | New"),
        (G, "0: none yet.", "0: the runner is well."),
        (G, "which nobody watches", "which are watched later"),
    ],
    "limits and settings": [
        (G, "Above 120 the runner is stale", "Above 600 the runner is stale"),
        (G, "judged once, 60 s after its end", "judged once, 10 s after its end"),
        (G, "at most 10 times and for one hour", "at most 100 times and for one hour"),
        (
            G,
            "| `DRIFTWATCH_DETECTOR_INTERVAL_S` | 30 |",
            "| `DRIFTWATCH_DETECTOR_INTERVAL_S` | 5 |",
        ),
        (G, "METRICS_PORT` | 9102 |", "METRICS_PORT` | 9100 |"),
    ],
    "judge and labels": [
        (README, "**Phase 6A (live", "The judge is trusted now. **Phase 6A (live"),
        (G, "The judge is off;", "The judge is validated;"),
        (
            RES,
            "One model, one collection",
            "The labels are human-validated. One model, one collection",
        ),
        (RES, "One model, one collection", "q21 to q40 were reviewed. One model, one collection"),
    ],
    "gates": [
        (RES, "No gate is closed by them.", "6A-2 is not closed."),
        (README, "**Phase 6A (live", "Gate 6A-1 is open. **Phase 6A (live"),
        (ADR, "## Context", "6A-7 was never closed.\n\n## Context"),
        (G, "**What it does not do.**", "6A-10 is still open. **What it does not do.**"),
    ],
    "report and manifest": [
        (REP, "| 6A-4 | closed as limited (", "| 6A-4 | closed ("),
        (REP, "310 passed each time", "320 passed each time"),
        (REP, "78 of 80 caught at first", "80 of 80 caught at first"),
        (REP, "without a second alert | pass |", "without a second alert | **fail** |"),
        (REP, "| metrics of the api | 0 |", "| metrics of the api | 3 |"),
        (REP, "| A6-D14 | **The judge is off", "| A6-D14 | **The judge is on"),
        (
            MAN,
            "(outputs/proof-detection.json) | stub |",
            "(outputs/proof-detection.json) | live-model |",
        ),
        (MAN, "(outputs/probes.txt)", "(outputs/probe.txt)"),
    ],
}


def _all() -> list[tuple[str, str, str, str]]:
    return [(kind, *one) for kind, some in FALSE.items() for one in some]


def _with(path: str, old: str, new: str) -> phase6a_facts.Read:
    def read(name: str) -> str:
        text = check_docs._read(name)
        return text.replace(old, new, 1) if name == path else text

    return read


def test_there_are_enough_false_statements_of_phase_6a() -> None:
    entries = _all()
    assert len(FALSE) >= 9
    assert len({one[1:] for one in entries}) == len(entries) >= 45
    counts = json.loads(check_docs._read(phase6a_facts.FACTS))["counts"]
    assert f"{len(entries)} of {len(entries)}" in counts  # The number that the records state.


@pytest.fixture(scope="module")
def before() -> set[str]:
    return set(phase6a_facts.mistakes(check_docs._read))


@pytest.mark.parametrize(("kind", "path", "old", "new"), _all())
def test_every_false_statement_of_phase_6a_is_noticed(
    before: set[str], kind: str, path: str, old: str, new: str
) -> None:
    assert before == set()
    assert old in check_docs._read(path)
    assert list(phase6a_facts.mistakes(_with(path, old, new)))


# ----- after the audit of 2027-01-01


def test_the_table_of_the_seeds_is_the_stored_one() -> None:
    """Twelve seeds, the builder's first, and a worse figure in the record changes the table."""
    stored = json.loads(check_docs._read(phase6a_facts.SEEDS))["seeds"]
    assert tuple(stored) == detector_seed_sweep.SEEDS
    assert len(stored) >= 10
    for path in (phase6a_facts.RECORD, RES, REP):
        assert phase6a_facts.seeds() in check_docs._read(path)
    told = list(phase6a_facts.mistakes(_with(phase6a_facts.RECORD, "0 to 5", "0 to 2")))
    assert any("table seeds" in mistake for mistake in told)


def test_the_builders_seed_gives_the_stored_sweep() -> None:
    seeds = json.loads(check_docs._read(phase6a_facts.SEEDS))["seeds"]
    builder = seeds[detector_seed_sweep.BUILDER]
    for name, one in phase6a_facts._raw("sweep.json")["detectors"].items():
        assert builder[name] == {key: one["deciding"][key] for key in builder[name]}


def test_the_gates_that_rest_on_the_live_runs_say_what_is_missing() -> None:
    found = json.loads(check_docs._read(phase6a_facts.FACTS))["gates"]
    limit = "no start conditions or power, memory and model samples were recorded"
    told = {name for name, one in found.items() if limit in one["evidence"]}
    assert told == {"6A-2", "6A-3", "6A-4", "6A-10"}
    gates = check_docs._read("docs/PHASE_GATES.md")
    for name in told:  # Closing a gate removes no limitation.
        row = next(line for line in gates.splitlines() if line.startswith(f"| **{name}** | CLOSED"))
        assert limit in row


def test_the_known_limit_of_the_quality_detector_is_in_its_gate_row() -> None:
    """6A-R1: the figures of the owner's decision are those of the stored sweep."""
    seeds = json.loads(check_docs._read(phase6a_facts.SEEDS))["seeds"].values()
    false = [one["quality"]["false_alerts"] for one in seeds]
    assert (len(false), min(false), max(false), false.count(5)) == (12, 0, 5, 1)
    assert [one["quality"]["meets_criterion"] for one in seeds].count(False) == 1
    recorded = json.loads(check_docs._read(phase6a_facts.FACTS))
    limit = recorded["owner_gate_decisions"]["known_limits"]["6A-R1"]
    assert "0 to 5 false alerts per 1,000" in limit
    assert limit in recorded["gates"]["6A-4"]["evidence"]
    lines = check_docs._read("docs/PHASE_GATES.md").splitlines()
    for start in ("| **6A-4** | CLOSED AS LIMITED |", "| **6A-R1** "):
        assert any(line.startswith(start) and limit in line for line in lines)


def test_the_guide_says_what_no_detector_finds() -> None:
    for sentence in (
        "There is no detector for failed requests",
        "The live detectors catch large faults only",
        "Small prompt changes are not detected live",
    ):
        assert list(phase6a_facts.mistakes(_with(G, sentence, "x")))
