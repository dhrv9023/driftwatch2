"""The committed dataset (gate P5-1; ADR-0021 D8, D10, D11)."""

import json
import re
from pathlib import Path

import build_dataset
import labelling_kit
from driftwatch_evaluations.dataset import load
from driftwatch_evaluations.evaluators import facts_present
from driftwatch_evaluations.files import read_text
from driftwatch_evaluations.words import normal
from driftwatch_sample_rag.chunkset import CHUNKING_ID
from driftwatch_sample_rag.corpus import load_documents, load_questions


def test_the_committed_files_are_the_ones_the_builder_makes(tmp_path: Path) -> None:
    build_dataset.build(tmp_path)
    for path in tmp_path.iterdir():
        assert read_text(path) == read_text(build_dataset.FOLDER / path.name), path.name


def test_the_split_is_by_question_and_complete() -> None:
    dataset = load(build_dataset.FOLDER, chunking_id=CHUNKING_ID)
    development = {case.case_id for case in dataset.cases("development")}
    held_out = {case.case_id for case in dataset.cases("held_out")}
    assert (len(development), len(held_out)) == (15, 25)
    assert development.isdisjoint(held_out)
    assert development | held_out == {f"q{number:02d}" for number in range(1, 41)}
    assert development == labelling_kit.split()


def test_an_unreviewed_held_out_question_expects_nothing() -> None:
    dataset = load(build_dataset.FOLDER, chunking_id=CHUNKING_ID)
    drafts = [case for case in dataset.cases("held_out") if case.status == "draft"]
    assert drafts
    for case in drafts:
        assert (case.expected_documents, case.reference_answer) == ([], None)
        assert case.required_facts == []


def test_the_drafts_are_new_questions_that_the_corpus_can_answer() -> None:
    drafts = json.loads(read_text(labelling_kit.DRAFTS))["questions"]
    texts = {document.document_id: normal(document.text) for document in load_documents()}
    approved = {normal(q.question) for q in load_questions()}
    assert [q["id"] for q in drafts] == [f"q{number}" for number in range(21, 41)]
    assert len({normal(q["question"]) for q in drafts} - approved) == 20
    for q in drafts:
        assert set(q["expected_documents"]) <= set(texts), q["id"]
        assert all(facts_present(q["reference_answer"], q["required_facts"])), q["id"]
        # Every number of the reference answer stands in an expected document.
        source = " ".join(texts[name] for name in q["expected_documents"])
        for number in re.findall(r"\d+", normal(q["reference_answer"])):
            assert number in source, (q["id"], number)
