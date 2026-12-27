"""The dataset format: versioned, hashed, bounded, and split into separate files (gate P5-1)."""

import json
from pathlib import Path
from typing import Any

import pytest
from driftwatch_evaluations.dataset import load
from driftwatch_evaluations.files import Refused, read_text, text_hash, write_text

CHUNKING = "ck1-test"


def _case(number: int, **changes: Any) -> dict[str, Any]:
    return {
        "case_id": f"c{number}",
        "question": f"Question {number}?",
        "status": "reviewed",
        "provenance": "made for this test",
        "expected_documents": ["doc/a"],
        "reference_answer": "An answer.",
        "required_facts": [["one", "1"]],
    } | changes


def _item(number: int, **changes: Any) -> dict[str, Any]:
    return {
        "item_id": f"i{number}",
        "question_id": "c1",
        "question": "Question?",
        "claim": "A claim.",
        "sources": ["doc/a#1"],
        "label": "supported",
    } | changes


def _lines(values: list[dict[str, Any]]) -> str:
    return "".join(json.dumps(value) + "\n" for value in values)


def _dataset(folder: Path, parts: dict[str, tuple[str, str, str]], **changes: Any) -> Path:
    """parts: name -> (kind, split, text)."""
    entries = []
    for name, (kind, split, text) in parts.items():
        write_text(folder / name, text)
        count = text.count("\n")
        entries.append(
            {"name": name, "kind": kind, "split": split, "count": count, "sha256": text_hash(text)}
        )
    manifest: dict[str, Any] = {
        "format": "driftwatch-dataset/1",
        "dataset_id": "test",
        "version": "1",
        "chunking_id": CHUNKING,
        "provenance": {"source": "made for this test"},
        "files": entries,
    }
    if any(entry["kind"] == "judge_items" for entry in entries):
        manifest["labelled_by"] = "human"
    manifest |= changes
    write_text(folder / "dataset.json", json.dumps(manifest))
    return folder


def _both(folder: Path) -> Path:
    return _dataset(
        folder,
        {
            "dev.jsonl": ("cases", "development", _lines([_case(1), _case(2)])),
            "held.jsonl": ("cases", "held_out", _lines([_case(3)])),
        },
    )


def test_a_split_reads_its_own_file_only(tmp_path: Path) -> None:
    dataset = load(_both(tmp_path), chunking_id=CHUNKING)
    (tmp_path / "held.jsonl").unlink()
    assert [case.case_id for case in dataset.cases("development")] == ["c1", "c2"]
    with pytest.raises(Refused, match=r"held\.jsonl: cannot be read"):
        dataset.cases("held_out")


def test_the_hash_does_not_depend_on_line_ends_or_key_order(tmp_path: Path) -> None:
    first = load(_both(tmp_path), chunking_id=CHUNKING)
    path = tmp_path / "dataset.json"
    value = json.loads(path.read_text(encoding="utf-8"))
    text = json.dumps(dict(reversed(value.items())), indent=2)
    path.write_bytes(text.replace("\n", "\r\n").encode())
    for name in ("dev.jsonl", "held.jsonl"):
        raw = (tmp_path / name).read_bytes()
        (tmp_path / name).write_bytes(raw.replace(b"\n", b"\r\n"))
    again = load(tmp_path, chunking_id=CHUNKING)
    assert again.sha256 == first.sha256
    assert len(again.cases("development")) == 2


def test_one_changed_character_is_refused(tmp_path: Path) -> None:
    dataset = load(_both(tmp_path), chunking_id=CHUNKING)
    path = tmp_path / "dev.jsonl"
    write_text(path, read_text(path).replace("Question 1", "Question 7"))
    with pytest.raises(Refused, match=r"dev\.jsonl: its content is not the one"):
        dataset.cases("development")


def test_another_chunking_is_refused(tmp_path: Path) -> None:
    with pytest.raises(Refused, match="made for chunking ck1-test"):
        load(_both(tmp_path), chunking_id="ck1-other")


@pytest.mark.parametrize(
    "name", ["../dev.jsonl", "a/dev.jsonl", "C:\\dev.jsonl", "dev.json", "dev.jsonl\n", ""]
)
def test_a_path_that_leaves_the_folder_is_refused(tmp_path: Path, name: str) -> None:
    entry = {"kind": "cases", "split": "development", "count": 1, "sha256": "0" * 64}
    _dataset(tmp_path, {}, files=[{"name": name, **entry}])
    with pytest.raises(Refused, match=r"files\.0\.name"):
        load(tmp_path, chunking_id=CHUNKING)


@pytest.mark.parametrize(
    ("changes", "place"),
    [
        ({"question": ""}, "question"),
        ({"question": "   "}, "question"),
        ({"question": "x" * 20_001}, "question"),
        ({"case_id": "a b"}, "case_id"),
        ({"surprise": "SECRET-VALUE"}, "surprise"),
        ({"status": "approved"}, "status"),
        ({"required_facts": [[]]}, "required_facts.0"),
        ({"expected_documents": [f"d{n}" for n in range(33)]}, "expected_documents"),
        ({"reference_answer": 5}, "reference_answer"),
    ],
)
def test_a_bad_case_is_refused_by_place_and_without_its_text(
    tmp_path: Path, changes: dict[str, Any], place: str
) -> None:
    text = _lines([_case(1), _case(2, **changes)])
    folder = _dataset(tmp_path, {"dev.jsonl": ("cases", "development", text)})
    with pytest.raises(Refused) as refused:
        load(folder, chunking_id=CHUNKING).cases("development")
    assert f"dev.jsonl:2: {place}:" in str(refused.value)
    assert "SECRET-VALUE" not in str(refused.value)


@pytest.mark.parametrize(
    "line",
    ["{", "[]", "null", '{"case_id": "a", "case_id": "b"}', '{"case_id": NaN}', "[" * 100_000],
)
def test_a_line_that_is_not_a_case_is_refused(tmp_path: Path, line: str) -> None:
    folder = _dataset(tmp_path, {"dev.jsonl": ("cases", "development", line + "\n")})
    with pytest.raises(Refused, match=r"dev\.jsonl"):
        load(folder, chunking_id=CHUNKING).cases("development")


def test_a_repeated_id_and_a_wrong_count_are_refused(tmp_path: Path) -> None:
    text = _lines([_case(1), _case(1)])
    folder = _dataset(tmp_path, {"dev.jsonl": ("cases", "development", text)})
    with pytest.raises(Refused, match="an id is used twice"):
        load(folder, chunking_id=CHUNKING).cases("development")
    path = tmp_path / "dataset.json"
    write_text(path, read_text(path).replace('"count": 2', '"count": 3'))
    with pytest.raises(Refused, match="2 lines, but 3 are recorded"):
        load(folder, chunking_id=CHUNKING).cases("development")


def test_a_manifest_cannot_list_a_split_twice(tmp_path: Path) -> None:
    one = _lines([_case(1)])
    files = {
        "a.jsonl": ("cases", "development", one),
        "b.jsonl": ("cases", "development", one),
    }
    with pytest.raises(Refused, match=r"dataset\.json"):
        load(_dataset(tmp_path, files), chunking_id=CHUNKING)


def test_judge_items_need_a_label_of_the_list(tmp_path: Path) -> None:
    good = _lines([_item(1), _item(2, label="unsure")])
    folder = _dataset(tmp_path, {"items.jsonl": ("judge_items", "development", good)})
    dataset = load(folder, chunking_id=CHUNKING)
    assert [i.label for i in dataset.judge_items("development")] == ["supported", "unsure"]
    bad = _lines([_item(1, label="Supported")])
    folder = _dataset(tmp_path, {"items.jsonl": ("judge_items", "development", bad)})
    with pytest.raises(Refused, match=r"items\.jsonl:1: label"):
        load(folder, chunking_id=CHUNKING).judge_items("development")


def test_a_missing_folder_a_large_file_and_another_encoding_are_refused(tmp_path: Path) -> None:
    with pytest.raises(Refused, match=r"dataset\.json: cannot be read"):
        load(tmp_path / "nowhere", chunking_id=CHUNKING)
    path = tmp_path / "large.txt"
    path.write_bytes(b"x" * 11)
    with pytest.raises(Refused, match="larger than 10 bytes"):
        read_text(path, max_bytes=10)
    path.write_bytes("é".encode("latin-1"))
    with pytest.raises(Refused, match="not UTF-8"):
        read_text(path)
