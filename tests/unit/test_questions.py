"""The committed dataset (gate P5-1; ADR-0021 D8, D10, D11)."""

import json
import re
import shutil
import tomllib
from pathlib import Path

import build_dataset
import labelling_kit
import pytest
from driftwatch_evaluations.dataset import load
from driftwatch_evaluations.evaluators import facts_present
from driftwatch_evaluations.files import Refused, read_text
from driftwatch_evaluations.words import normal
from driftwatch_sample_rag.chunkset import CHUNKING_ID
from driftwatch_sample_rag.corpus import load_documents, load_questions


def test_the_committed_files_are_the_ones_the_builder_makes(tmp_path: Path) -> None:
    label_file = labelling_kit.KIT / "labels-ai.csv"
    build_dataset.build(tmp_path, label_file, labelled_by="ai")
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


def test_the_labels_are_marked_as_made_by_an_ai() -> None:
    dataset = load(build_dataset.FOLDER, chunking_id=CHUNKING_ID)
    assert dataset.manifest.labelled_by == "ai"
    registered = read_text(labelling_kit.ROOT / "docs" / "phase-5" / "JUDGE-VALIDATION.md")
    for split in ("development", "held_out"):
        assert dataset.file("judge_items", split).sha256 in registered
    # The file for a person stays empty (ADR-0021 D24).
    rows = read_text(labelling_kit.KIT / "labels.csv").splitlines()[1:]
    assert len(rows) == 160
    assert all(row.endswith(",,") for row in rows)


def test_a_build_without_labels_never_drops_the_labelled_claims(tmp_path: Path) -> None:
    folder = tmp_path / "rag"
    shutil.copytree(build_dataset.FOLDER, folder)
    before = {path.name: path.read_bytes() for path in folder.iterdir()}
    with pytest.raises(Refused, match="labelled claims"):
        build_dataset.build(folder)
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == before


def test_the_documented_task_makes_the_committed_dataset_again() -> None:
    """The arguments of ``poe dataset-build`` itself, not a copy of them."""
    project = tomllib.loads((labelling_kit.ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    task = project["tool"]["poe"]["tasks"]["dataset-build"].split()
    given = dict(zip(task[2::2], task[3::2], strict=True))
    assert given["--labels"] == "docs/phase-5/labelling/labels-ai.csv"
    assert given["--labelled-by"] == "ai"
