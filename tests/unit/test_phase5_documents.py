"""The documents of the evaluation engine against the code (gates P5-3, P5-10; AR-8)."""

import re
from pathlib import Path

import judge_validation as jv
import labelling_kit
from driftwatch_api import parameters
from driftwatch_cli.main import Exit
from driftwatch_core.settings import Settings
from driftwatch_evaluations import dataset, judge, runner, statistics
from driftwatch_evaluations.evaluators import deterministic
from driftwatch_ingest import queries

DOCS = Path(__file__).parents[2] / "docs" / "phase-5"


def _read(name: str) -> str:
    return (DOCS / name).read_text(encoding="utf-8")


def _table(text: str, first: str) -> list[list[str]]:
    """The rows of the table whose header begins with ``first``."""
    lines = text.split("\n")
    start = next(n for n, line in enumerate(lines) if line.startswith(f"| {first}")) + 2
    rows = []
    for line in lines[start:]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.split("|")[1:-1]])
    return rows


def test_every_evaluator_is_documented_with_its_denominator() -> None:
    rows = _table(_read("evaluation.md"), "Evaluator | Question")
    documented = {row[0].strip("`") for row in rows if all(row)}
    assert documented == {e.name for e in deterministic(20)} | {judge.EVALUATOR}
    states = {row[0].strip("`") for row in _table(_read("evaluation.md"), "State")}
    assert states == set(runner.STATES)


def test_no_document_promises_to_find_hallucinations() -> None:
    # Without the names in code form: the names of tests hold the word as well.
    texts = [re.sub(r"`[^`]*`", "", _read(path.name)) for path in DOCS.glob("*.md")]
    for text in texts:
        for sentence in re.split(r"(?<=[.|])\s", text):
            if "hallucination" in sentence.casefold():
                assert re.search(r"\b(no|not|none|never)\b", sentence.casefold()), sentence[:80]
    assert "Groundedness is not truth." in _read("evaluation.md")


def test_the_limit_of_one_annotator_is_stated() -> None:
    assert "nothing can be said about agreement between annotators" in _read("evaluation.md")
    assert "One annotator" in _read("JUDGE-VALIDATION.md")


def test_the_exit_codes_are_the_documented_ones() -> None:
    rows = _table(_read("evaluation.md"), "Exit code")
    assert [int(row[0]) for row in rows] == [int(code) for code in Exit]


def test_the_numbers_of_the_evaluation_document() -> None:
    text, settings = _read("evaluation.md"), Settings()
    split = labelling_kit.split()
    for pattern, value in (
        (r"more than the limit of (\d+)", settings.eval_max_claims),
        (r"at most (\d+) \|", queries.MAX_RUNS),
        (r"at most ([\d,]+) results", queries.MAX_RESULTS),
        (r"`--repeats` \(1 to (\d+)\)", runner.MAX_REPEATS),
        (r"After (\d+) failed calls in a row", judge.UNAVAILABLE_LIMIT),
        (r"(\d+) questions about the corpus", len(labelling_kit.questions())),
        (r"(\d+) for development", len(split)),
        (r"(\d+) held out", len(labelling_kit.questions()) - len(split)),
    ):
        found = re.search(pattern, text)
        assert found is not None, pattern
        assert int(found[1].replace(",", "")) == value, pattern
    assert parameters.run_id.__doc__


def test_the_code_holds_the_pre_registered_values() -> None:
    text, settings = _read("JUDGE-VALIDATION.md"), Settings()
    rows = _table(text, "Metric | Point")
    registered = [(float(r[1]), None if r[2] == "no minimum" else float(r[2])) for r in rows]
    assert registered == [(m.point, m.lower) for m in statistics.MINIMUMS]
    for phrase in (
        f"Fewer than {statistics.MIN_LABELLED} labelled held-out items",
        f"fewer than {statistics.MIN_PER_CLASS} in either class",
        f"more than {statistics.MAX_UNSURE} `unsure`",
        f"{statistics.DRAWS:,} draws, seed {statistics.SEED}",
        f"One seed, {labelling_kit.SEED},",
        f"a context of {settings.judge_context_tokens:,} tokens",
        f"at most {judge.MAX_OUTPUT_TOKENS} output tokens",
        f"One run with the frozen judge: {jv.PASSES} passes",
        f"At least {jv.MIN_WELL_FORMED} of 60 outputs",
        f"at most {jv.MAX_MEDIAN_S:.0f} s",
        f"at least {jv.MIN_AVAILABLE_MB:,} MB",
        f"Fewer than {jv.MIN_SAMPLES * 100:.0f} %",
        f"Within {jv.TIE} of the highest",
    ):
        assert phrase in text, phrase
    assert {row[0].strip("`") for row in _table(text, "Category")} == set(dataset.CATEGORIES)
    named = set(re.findall(r"`([a-z0-9.]+[^`\s]*:?[^`\s]*)`", text[text.index("Candidates are") :]))
    assert set(jv.LICENCES) <= named
