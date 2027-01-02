"""What the documents say of gates, figures, kinds and references (scripts/statements.py)."""

import json

import check_docs
import phase6_statements
import pytest
import statements

STATES = statements.gate_states(check_docs._read)
SOURCE = json.loads(check_docs._read(statements.FACTS["6"]))["recorded"]
GATES = check_docs._read(statements.GATES)
PHASE_6 = [f"P6-{n}" for n in range(1, 15)]
PHASE_6A = [f"6A-{n}" for n in range(1, 12)]
PHASE_7 = [f"P7-{n}" for n in range(1, 13)]
DECIDED = [*PHASE_6, *PHASE_6A, *PHASE_7]
REPORT = "docs/evidence/phase-6/completion-report.md"


def test_the_documents_agree_with_the_register() -> None:
    assert list(statements.mistakes(check_docs._read)) == []


def test_there_is_one_source_for_the_state_of_a_gate() -> None:
    """Until 2027-01-01 a second map said "open" for all 14 gates."""
    assert "gates" not in SOURCE
    owner = SOURCE["owner_gate_decisions"]["gates"]
    assert phase6_statements.gate_map(SOURCE) == owner
    assert {gate: STATES[gate] for gate in PHASE_6} == owner
    by_state = {
        state: {gate for gate in PHASE_6 if owner[gate] == state} for state in set(owner.values())
    }
    assert by_state == {
        "closed": {f"P6-{n}" for n in (2, 3, 4, 7, 9, 11, 12, 13, 14)},
        "closed as limited": {"P6-5", "P6-6"},
        "open": {"P6-1", "P6-8", "P6-10"},
    }
    # The owner's later decisions accept four decisions and change no gate.
    later = SOURCE["owner_gate_decisions"]["later"]
    assert [(one["date"], one["gates"]) for one in later] == [("2027-01-02", "unchanged")]
    assert later[0]["accepted"] == [f"P6-D{n}" for n in range(39, 43)]


def test_the_gates_of_phase_6a_are_the_ones_the_owner_decided() -> None:
    """Ten closed and one limited on 2027-01-02, and one source for them."""
    recorded = json.loads(check_docs._read(statements.FACTS["6A"]))
    owner = recorded["owner_gate_decisions"]
    wanted = dict.fromkeys(PHASE_6A, "closed") | {"6A-4": "closed as limited"}
    assert (owner["date"], owner["gates"], owner["accepted"]) == ("2027-01-02", wanted, ["A6-D29"])
    assert {gate: STATES[gate] for gate in PHASE_6A} == wanted
    assert list(recorded["gates"]) == PHASE_6A
    assert not any("state" in one for one in recorded["gates"].values())


def test_the_gates_of_phase_7_are_the_ones_the_owner_decided() -> None:
    """Nine closed and three limited on 2027-01-02, and no limitation left its row."""
    recorded = json.loads(check_docs._read(statements.FACTS["7"]))
    owner = recorded["owner_gate_decisions"]
    limited = dict.fromkeys(("P7-2", "P7-6", "P7-7"), "closed as limited")
    wanted = dict.fromkeys(PHASE_7, "closed") | limited
    assert (owner["date"], owner["gates"]) == ("2027-01-02", wanted)
    assert owner["accepted"] == [f"P7-D{n}" for n in range(25, 30)]
    assert {gate: STATES[gate] for gate in PHASE_7} == wanted
    assert list(recorded["gates"]) == PHASE_7
    assert not any("state" in one for one in recorded["gates"].values())
    rows = {line.split("**")[1]: line for line in GATES.splitlines() if line.startswith("| **P7-")}
    for gate, reason in owner["limited_because"].items():
        assert reason in rows[gate]
    for gate, text in (
        ("P7-6", "The fixture set was started twice"),
        ("P7-8", "80 fixture and 80 synthetic runs"),  # B-2
        ("P7-9", "only the first lowers groundedness"),  # B-1
        ("P7-R7", owner["known_limits"]["P7-R7"]),
    ):
        assert text in rows[gate]


@pytest.mark.parametrize(
    ("gate", "state"),
    [
        (gate, state)
        for gate in DECIDED
        for state in ("closed", "closed as limited", "open")
        if state != STATES[gate]
    ],
)
def test_a_flipped_gate_is_noticed(gate: str, state: str) -> None:
    """In the source, and in the table of decisions."""
    assert any(
        gate in told for told in statements.gates(statements.GATES, GATES, STATES | {gate: state})
    )
    row = next(line for line in GATES.splitlines() if line.startswith(f"| **{gate}** |"))
    cells = row.split("|")
    cells[2] = f" {state.upper()} "
    changed = GATES.replace(row, "|".join(cells))
    assert any(gate in told for told in statements.gates(statements.GATES, changed, STATES))


@pytest.mark.parametrize(
    "text",
    [
        "Gates: all met.",
        "All gates of Phase 6 are closed.",
        "Ten gates are closed.",
        "No gate of Phase 6 is closed.",
        "P6-10 was accepted.",
        "P6-1 to P6-3 are closed.",
        "Closed: P6-7 and P6-8.",
        "P6-2 is not closed.",
        "P6-5 stays open.",
        "P6-10 is met.",
    ],
)
def test_a_false_state_of_a_gate_is_noticed(text: str) -> None:
    assert list(statements.gates(REPORT, text, STATES))


@pytest.mark.parametrize(
    "text",
    [
        "P6-10 stays open.",
        "P6-10 is not met.",
        "P6-2 to P6-4 are closed.",
        "Nine gates closed.",
        "Open: P6-1, P6-8 and P6-10.",
        "The owner decides P6-1 after the re-check.",
        "P6-10 cannot be closed.",
        "All gates of Phase 2 are closed.",
    ],
)
def test_a_true_state_of_a_gate_is_no_mistake(text: str) -> None:
    assert list(statements.gates(REPORT, text, STATES)) == []


ABSOLUTE = [
    "All was signed off.",
    "The labels are human-validated.",
    "The judge is now trusted.",
    "The judge is no longer advisory.",
    "This was independently validated.",
    "It is superior.",
    "It is better than any other tool.",
    "The detectors never raise a false alert.",
    "The gate catches every regression.",
    "The checks guarantee this.",
]


@pytest.mark.parametrize("text", ABSOLUTE)
def test_a_forbidden_phrase_is_noticed(text: str) -> None:
    assert list(statements.phrases("x.md", text))


def test_every_forbidden_phrase_has_an_example() -> None:
    for pattern, _ in statements._FORBIDDEN:
        if (
            "persons?" in pattern.pattern
            or "(?:trusted|validated|reliable) (?:local" in pattern.pattern
        ):
            continue
        assert any(pattern.search(text) for text in ABSOLUTE), pattern.pattern
    assert list(statements.phrases("x.md", "People have checked the labels."))
    assert list(statements.phrases("x.md", "We use a validated judge."))


@pytest.mark.parametrize(
    "text",
    [
        "Nothing was signed off.",
        "The labels are not human-validated.",
        "The judge is not trusted.",
        'Nobody may write "superior".',
        'The word "human-validated" is wrong here.',
        "The gate does not catch every regression.",
    ],
)
def test_a_denial_is_allowed(text: str) -> None:
    assert list(statements.phrases("x.md", text)) == []


def test_a_denial_ends_with_its_sentence() -> None:
    assert list(statements.phrases("x.md", "No model ran. The judge is trusted."))
    assert list(statements.phrases("x.md", "| not measured | the judge is trusted |"))


def test_every_registered_figure_is_compared() -> None:
    """Each figure of the register, with another number in each of its places."""
    register = json.loads(check_docs._read(statements.REGISTER))
    assert register["figures"]
    for one in register["figures"]:
        for n, source in enumerate(one["sources"]):
            other = dict(source, times=source.get("times", 1) * 3 + 1)
            if statements._value(source) == 0:
                continue  # A product with 0 stays 0; the text is altered below.
            changed = {**one, "sources": [*one["sources"][:n], other, *one["sources"][n + 1 :]]}
            told = list(statements.figures(check_docs._read, {"figures": [changed]}))
            assert any(one["id"] in mistake for mistake in told), one["id"]


def test_a_figure_that_no_document_states_is_noticed() -> None:
    one = json.loads(check_docs._read(statements.REGISTER))["figures"][0]
    gone = {"figures": [{**one, "words": r"no such words (\d+)"}]}
    assert "no document has these words" in next(statements.figures(check_docs._read, gone))


@pytest.mark.parametrize(
    "text",
    [
        "There were 240 runs.",
        "Four false alerts were raised in fixture runs; there were 680 runs.",
        "Over fixture and synthetic runs together, 680 runs had a fault.",
        "In total 3 false alerts.",
        "A total is formed over the kinds.",
        "## Fixture and synthetic\n\n12 runs.",
    ],
)
def test_a_figure_without_its_kind_is_noticed(text: str) -> None:
    assert list(statements.kinds("x.md", text))


@pytest.mark.parametrize(
    "text",
    [
        "There were 160 fixture runs and 80 synthetic runs.",
        "## Results\n\n### Synthetic\n\nOne false alert in 80 runs.",
        "No total is formed over the kinds.",
        "In total 480 fixture runs.",
        "| Kind | Runs |\n|---|---|\n| fixture | 160 runs |",
    ],
)
def test_a_figure_with_its_kind_is_no_mistake(text: str) -> None:
    assert list(statements.kinds("x.md", text)) == []


@pytest.mark.parametrize(
    "text",
    [
        "At commit `abc1234`.",
        "Run 99999999999 was green.",
        "See Phase 14.",
        "Migration 0099 does it.",
        "## 1. One\n\n## 3. Three",
        "1. one\n2. two\n4. four",
    ],
)
def test_a_wrong_reference_is_noticed(text: str) -> None:
    assert list(statements.references("x.md", text, {"52157221609"}, set()))


def test_right_references_are_no_mistake() -> None:
    text = (
        "## 1. One\n\nRun 52157221609 on `efc34fa`, Phase 6A, migration 0006.\n\n1. a\n2. b\n\n1. c"
    )
    assert list(statements.references("x.md", text, {"52157221609"}, set())) == []


def test_a_merge_that_did_not_happen_is_noticed() -> None:
    merged = {"5": "efc34fa"}
    for text in (
        "Phase 6 was merged.",
        "The tag `phase-6-complete` was set.",
        "Phase 6 is tagged.",
    ):
        assert list(statements.merges("x.md", text, merged))
    for text in ("Phase 5 is merged.", "It is not merged; Phase 6 is not merged.", "`phase-5`."):
        assert list(statements.merges("x.md", text, merged)) == []


def test_a_sentence_that_is_allowed_must_stay() -> None:
    def read(path: str) -> str:
        text = check_docs._read(path)
        return text.replace("a judge validated by people", "x") if path == "README.md" else text

    assert any("recorded quotation is gone" in told for told in statements.mistakes(read))


def test_the_two_sets_of_false_statements_are_apart() -> None:
    sets = []
    for name in ("T", "H"):
        file = statements.ROOT / f"tests/contract/data/false-statements-{name}.json"
        found = json.loads(file.read_text("utf-8"))
        assert sum(map(len, found.values())) >= 15
        sets.append({one["false"] for some in found.values() for one in some})
    # The same two gate reports hold the same false line in set T; no line is in both sets.
    assert not sets[0] & sets[1]


def test_a_number_of_runs_in_a_table_needs_its_kind() -> None:
    """P7-D28: one of the three sums of finding B-2 stood in a row of the gate matrix."""
    table = "| Gate | Evidence |\n|---|---|\n| P7-8 | {} |"
    assert list(statements.kinds("x.md", table.format("counted in 240 held-out runs")))
    assert list(statements.kinds("x.md", table.format("240 held-out runs; live, 3 faults found")))
    assert not list(statements.kinds("x.md", table.format("80 fixture runs and 80 synthetic runs")))


def test_the_document_check_runs_the_checks_of_every_phase() -> None:
    """A check that nobody calls notices nothing. Found by a mutation on 2027-01-01."""
    wanted = {
        check_docs.facts_of_phase_6,
        check_docs.facts_of_phase_6a,
        check_docs.facts_of_phase_7,
        check_docs.statements_of_all_phases,
    }
    assert wanted <= set(check_docs.CHECKS)
