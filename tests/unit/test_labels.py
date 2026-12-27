"""The owner's label file: every problem is found, and nothing is ever filled in (condition C6)."""

from pathlib import Path

import pytest
from driftwatch_evaluations.files import Refused
from driftwatch_evaluations.labels import COLUMNS, LABELS, MAX_NOTE, check, read, template

IDS = ("i1", "i2", "i3")
CK = "ck1-test"
HEAD = ",".join(COLUMNS) + "\n"
FULL = HEAD + "i1,ck1-test,supported,\ni2,ck1-test,unsure,hard to say\ni3,ck1-test,unsupported,\n"


def _file(tmp_path: Path, text: str, encoding: str = "utf-8") -> Path:
    path = tmp_path / "labels.csv"
    path.write_bytes(text.encode(encoding))
    return path


def test_a_complete_file_is_read_in_its_own_order(tmp_path: Path) -> None:
    found = read(_file(tmp_path, FULL), IDS, CK)
    assert [(i.item_id, i.label, i.note) for i in found] == [
        ("i1", "supported", ""),
        ("i2", "unsure", "hard to say"),
        ("i3", "unsupported", ""),
    ]


@pytest.mark.parametrize(
    ("change", "encoding"),
    [
        (lambda t: t.replace("\n", "\r\n"), "utf-8"),
        (lambda t: t, "utf-8-sig"),
        (lambda t: t.replace(",", ";"), "utf-8"),
        (lambda t: t.replace(",supported,", ", Supported ,"), "utf-8"),
        (lambda t: t + "\n,,,\n", "utf-8"),
        (lambda t: t.rstrip("\n"), "utf-8"),
        (lambda t: t.replace("hard to say", '"hard, to\nsay \u00e9\u4e2d"'), "utf-8"),
    ],
    ids=["crlf", "bom", "semicolons", "spaces and capitals", "blank rows", "no end", "quoted"],
)
def test_what_a_spreadsheet_program_does_is_accepted(
    tmp_path: Path, change: object, encoding: str
) -> None:
    assert callable(change)
    assert check(_file(tmp_path, change(FULL), encoding), IDS, CK).problems == ()


def test_the_template_holds_every_item_and_no_label(tmp_path: Path) -> None:
    text = template(IDS, CK)
    assert text.splitlines() == [HEAD.strip(), *(f"{i},{CK},," for i in IDS)]
    checked = check(_file(tmp_path, text), IDS, CK)
    assert checked.labels == ()
    assert [p.split(": ", 1)[1] for p in checked.problems] == [f"{i}: no label yet" for i in IDS]


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ("i3,ck1-test,unsupported,\n", "", "i3 is missing"),
        ("i3,", "i1,", "line 4: i1 is already on line 2"),
        ("i3,", "i4,", "line 4: there is no item 'i4'"),
        ("unsupported", "unsuported", "line 4: i3: the label is not one of"),
        ("unsupported", "", "line 4: i3: no label yet"),
        ("i3,ck1-test", "i3,ck1-other", "line 4: i3: the chunking id was changed"),
        ("unsupported,", "unsupported", "line 4: 3 columns instead of 4"),
        ("hard to say", "x" * (MAX_NOTE + 1), "line 3: i2: the note is over 500"),
        ("hard to say", "ask someone@example.org", "line 3: i2: the note looks like personal"),
        ("hard to say", '"no end', "not a valid CSV line"),
    ],
)
def test_every_problem_is_named_with_its_line(
    tmp_path: Path, old: str, new: str, problem: str
) -> None:
    path = _file(tmp_path, FULL.replace(old, new))
    assert any(problem in found for found in check(path, IDS, CK).problems)
    with pytest.raises(Refused):
        read(path, IDS, CK)


def test_all_problems_are_reported_at_once(tmp_path: Path) -> None:
    path = _file(tmp_path, HEAD + "i1,ck1-test,yes,\ni9,ck1-test,supported,\n")
    assert len(check(path, IDS, CK).problems) == 4


def test_a_strange_id_is_not_repeated(tmp_path: Path) -> None:
    path = _file(tmp_path, FULL + "\u202e\x1b[31m,ck1-test,supported,\n")
    assert "line 5: there is no item '?'" in check(path, IDS, CK).problems


@pytest.mark.parametrize(
    "text", ["", "a,b\n", "item_id,label\n", "label,note,item_id,chunking_id\n"]
)
def test_another_file_is_refused_as_a_whole(tmp_path: Path, text: str) -> None:
    with pytest.raises(Refused, match="the first line must be"):
        check(_file(tmp_path, text), IDS, CK)


def test_a_large_or_binary_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(Refused, match="larger than"):
        check(_file(tmp_path, "x" * (1024 * 1024 + 1)), IDS, CK)
    with pytest.raises(Refused, match="NUL"):
        check(_file(tmp_path, FULL + "\0"), IDS, CK)


def test_the_counts_name_every_label(tmp_path: Path) -> None:
    counts = check(_file(tmp_path, FULL), IDS, CK).counts
    assert dict(counts) == dict.fromkeys(LABELS, 0) | {
        "supported": 1,
        "unsupported": 1,
        "unsure": 1,
    }


def test_checking_changes_nothing(tmp_path: Path) -> None:
    path = _file(tmp_path, FULL.replace("\n", "\r\n"))
    before = path.read_bytes()
    check(path, IDS, CK)
    assert path.read_bytes() == before
