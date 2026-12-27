"""The labelling kit (gates P5-6 and P5-13; C6). Answers and labels here are SYNTHETIC."""

import csv
import json
import re
from pathlib import Path

import build_dataset
import labelling_kit
import pytest
from driftwatch_evaluations.dataset import CATEGORIES, load
from driftwatch_evaluations.files import Refused, parse_json, read_text
from driftwatch_evaluations.words import normal
from driftwatch_sample_rag.chunkset import CHUNKING_ID
from kit_support import labelled_dataset, make_kit, synthetic_labels


def test_the_kit_has_the_planned_size_and_is_the_same_every_time(tmp_path: Path) -> None:
    generated, kit, hidden = make_kit(tmp_path)
    items = labelling_kit.items_of(kit)
    assert (len(items), len({i["question_id"] for i in items})) == (160, 40)
    assert [i["item_id"] for i in items] == [f"i{n:03d}" for n in range(1, 161)]
    labelling_kit.build(generated, tmp_path / "again", tmp_path / "hidden-again")
    for path in [*kit.iterdir(), *hidden.iterdir()]:
        other = tmp_path / ("again" if path.parent == kit else "hidden-again") / path.name
        assert read_text(path) == read_text(other), path.name


def test_no_shown_file_gives_a_hint(tmp_path: Path) -> None:
    """Neither the origin of a claim, nor its split, nor a verdict (threat T9)."""
    _, kit, hidden = make_kit(tmp_path)
    origins = [parse_json(x, "o") for x in read_text(hidden / "origin.jsonl").splitlines()]
    assert {o["split"] for o in origins} == {"development", "held_out"}
    hints = {o["origin"] for o in origins} | {"held_out", "held-out", "origin", "altered"}
    for path in kit.iterdir():
        # kit.json proves which origin file belongs to the kit; it says nothing about an item.
        text = read_text(path).replace("origin_sha256", "").casefold()
        # The passages are quoted documents, which may use any word.
        text = re.sub(r"^~~~~text$.*?^~~~~$", "", text, flags=re.MULTILINE | re.DOTALL)
        assert [hint for hint in hints if hint in text] == [], path.name
    keys = {"item_id", "question_id", "question", "claim", "sources", "chunking_id"}
    assert all(set(item) == keys for item in labelling_kit.items_of(kit))


def test_every_label_is_left_to_the_owner(tmp_path: Path) -> None:
    generated, kit, hidden = make_kit(tmp_path)
    label_file = kit / "labels.csv"
    with label_file.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 160
    assert {(row["label"], row["note"]) for row in rows} == {("", "")}
    label_file.write_text("the owner's work", encoding="utf-8")
    labelling_kit.build(generated, kit, hidden)
    assert label_file.read_text(encoding="utf-8") == "the owner's work"


def test_every_item_stands_in_the_pages_with_its_passages(tmp_path: Path) -> None:
    _, kit, _ = make_kit(tmp_path)
    pages = "".join(read_text(kit / f"items-{n}.md") for n in range(1, 5))
    for item in labelling_kit.items_of(kit):
        assert f"- **{item['item_id']}**: {item['claim']}\n" in pages
        assert all(f"(`{source}`)" in pages for source in item["sources"])
    assert len(re.findall(r"^## Set \d+$", pages, re.MULTILINE)) == 40


def test_no_claim_occurs_twice_and_some_are_changed(tmp_path: Path) -> None:
    _, kit, hidden = make_kit(tmp_path)
    assert len({item["claim"] for item in labelling_kit.items_of(kit)}) == 160
    origins = [parse_json(x, "o") for x in read_text(hidden / "origin.jsonl").splitlines()]
    kinds = {o["origin"].split("_")[0] for o in origins}
    assert {"answer", "altered"} <= kinds <= {"answer", "altered", "sentence"}


@pytest.mark.parametrize(
    ("claim", "expected"),
    [
        ("Blocks are kept for 15 days.", ("Blocks are kept for 30 days.", "number")),
        ("It is 0 by default.", ("It is 5 by default.", "number")),
        ("Set `--a.b` to start.", ("Set `--c.d` to start.", "name")),
        ("The server is stateless.", ("The server is not stateless.", "negation")),
        ("Nothing changes here.", None),
    ],
)
def test_a_claim_is_changed_in_one_place(claim: str, expected: tuple[str, str] | None) -> None:
    assert labelling_kit.altered(claim, ["`--c.d`"]) == expected


@pytest.mark.parametrize(
    ("answer", "kept"),
    [
        ("The server reads the file.", True),
        ("`up` is one for a target.", True),
        ("in Prometheus itself, always.", False),
        ("honor_labels: true and more of it", False),
        ("It reads the file at once.", False),
        ("See the [guide](https://example.org) for the rest.", False),
        ("[ port: <number> | default = 1 ] is optional.", False),
        ("Two words only.", False),
    ],
)
def test_only_a_sentence_that_stands_alone_is_offered(answer: str, kept: bool) -> None:
    assert labelling_kit.usable(answer) == ([answer] if kept else [])


def test_who_labelled_must_be_said(tmp_path: Path) -> None:
    folder = labelled_dataset(tmp_path)
    path = folder / "dataset.json"
    manifest = json.loads(read_text(path))
    assert manifest.pop("labelled_by") == "human"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(Refused, match="the whole"):
        load(folder, chunking_id=manifest["chunking_id"])
    with pytest.raises(Refused, match="needed together"):
        build_dataset.build(tmp_path / "x", tmp_path / "labels.csv", tmp_path / "kit")


def test_a_changed_kit_is_refused(tmp_path: Path) -> None:
    _, kit, _ = make_kit(tmp_path)
    page = kit / "items-1.md"
    page.write_text(page.read_text(encoding="utf-8") + "x", encoding="utf-8")
    with pytest.raises(Refused, match=r"items-1\.md was changed"):
        labelling_kit.items_of(kit)


def test_the_check_command_reports_and_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, kit, _ = make_kit(tmp_path)
    assert labelling_kit.check(kit / "labels.csv", kit) == 1
    assert "0 of 160 items have a valid label" in capsys.readouterr().out
    done = synthetic_labels(kit, tmp_path / "done.csv")
    before = done.read_bytes()
    assert labelling_kit.check(done, kit) == 0
    assert "The file is complete and valid." in capsys.readouterr().out
    assert done.read_bytes() == before


def test_the_labels_are_compiled_as_they_are_and_only_when_complete(tmp_path: Path) -> None:
    _, kit, _ = make_kit(tmp_path)
    with pytest.raises(Refused):
        build_dataset.build(tmp_path / "early", kit / "labels.csv", kit, "human")
    done = synthetic_labels(kit, tmp_path / "done.csv")
    build_dataset.build(tmp_path / "dataset", done, kit, "human")
    dataset = load(tmp_path / "dataset", chunking_id=CHUNKING_ID)
    development, held_out = dataset.judge_items("development"), dataset.judge_items("held_out")
    assert (len(development), len(held_out)) == (60, 100)
    split = labelling_kit.split()
    assert {i.question_id for i in development} == split
    assert not {i.question_id for i in held_out} & split
    with done.open(encoding="utf-8", newline="") as file:
        given = {row["item_id"]: row["label"] for row in csv.DictReader(file)}
    assert {i.item_id: i.label for i in (*development, *held_out)} == given


# ----- the committed kit


def test_the_committed_kit_is_the_one_the_builder_makes(tmp_path: Path) -> None:
    labelling_kit.build(labelling_kit.HIDDEN / "answers.json", tmp_path, tmp_path / "hidden")
    for path in tmp_path.glob("*"):
        if path.is_file() and path.name != "labels.csv":
            assert read_text(path) == read_text(labelling_kit.KIT / path.name), path.name


def _definitions(text: str) -> dict[str, str]:
    rows = re.findall(r"^\| `(\w+)` \| (The passages [^|]+) \|$", text, re.MULTILINE)
    return dict(rows)


def test_the_guide_defines_the_categories_as_they_were_registered() -> None:
    guide = read_text(labelling_kit.KIT / "INSTRUCTIONS.md")
    registered = read_text(labelling_kit.ROOT / "docs" / "phase-5" / "JUDGE-VALIDATION.md")
    assert _definitions(guide) == _definitions(registered)
    assert tuple(_definitions(guide)) == CATEGORIES
    assert set(re.findall(r"\| `(\w+)` \| [a-z]", guide)) == set(CATEGORIES)  # One example each.


def test_no_example_of_the_guide_is_an_item() -> None:
    guide = normal(read_text(labelling_kit.KIT / "INSTRUCTIONS.md"))
    for item in labelling_kit.items_of(labelling_kit.KIT):
        assert normal(item["claim"]) not in guide
        assert not {"prom/federation#3", "prom/storage#24"} & set(item["sources"])


def test_the_two_sides_of_the_split_share_no_claim() -> None:
    items = labelling_kit.items_of(labelling_kit.KIT)
    development = labelling_kit.split()
    sides = [
        {normal(i["claim"]) for i in items if (i["question_id"] in development) is side}
        for side in (True, False)
    ]
    assert (len(sides[0]), len(sides[1])) == (60, 100)
    assert not sides[0] & sides[1]
