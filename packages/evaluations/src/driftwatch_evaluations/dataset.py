"""The versioned dataset format (gate P5-1, ADR-0021 D8).

A dataset is a folder: ``dataset.json`` names the version, the chunking that its source ids
belong to, and count, split and SHA-256 of every JSONL file. The hash of the dataset is the hash
of ``dataset.json`` with sorted keys, so it covers every case. Development and held-out data are
in separate files, and loading one never opens the other.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from pydantic.functional_validators import model_validator

from driftwatch_evaluations.files import Refused, parse_json, read_text, text_hash, value_hash

FORMAT: Final = "driftwatch-dataset/1"
MAX_CASES: Final = 10_000
MAX_SOURCES: Final = 32
MAX_CHARS: Final = 20_000

Split = Literal["development", "held_out"]
Category = Literal["supported", "contradicted", "unsupported", "insufficient_context"]
CATEGORIES: Final[tuple[Category, ...]] = (
    "supported",
    "contradicted",
    "unsupported",
    "insufficient_context",
)
_ID: Final = StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/#-]{0,199}$")
Id = Annotated[str, _ID]
Text = Annotated[str, StringConstraints(min_length=1, max_length=MAX_CHARS, pattern=r"\S")]
# Only a plain file name: a path could leave the folder of the dataset.
FileName = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_.-]{0,99}\.jsonl$")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class DataFile(_Model):
    name: FileName
    kind: Literal["cases", "judge_items"]
    split: Split
    count: Annotated[int, Field(ge=1, le=MAX_CASES)]
    sha256: Sha256


class Manifest(_Model):
    format: Literal["driftwatch-dataset/1"]
    dataset_id: Id
    version: Id
    chunking_id: Id
    provenance: dict[Id, Text]
    files: Annotated[list[DataFile], Field(min_length=1, max_length=20)]
    # Who decided the labels. Labels of a program never make a judge TRUSTED (ADR-0021 D24).
    labelled_by: Literal["human", "ai"] | None = None

    @model_validator(mode="after")
    def _one_file_for_each_purpose(self) -> Self:
        purposes = [(file.kind, file.split) for file in self.files]
        names = [file.name for file in self.files]
        if len(set(purposes)) != len(purposes) or len(set(names)) != len(names):
            raise ValueError("a file or a kind and split is listed twice")
        if any(file.kind == "judge_items" for file in self.files) != (self.labelled_by is not None):
            raise ValueError("labelled_by is needed with judge items, and only with them")
        return self


class Case(_Model):
    """One question. ``draft`` means that the owner has not reviewed its expectations yet."""

    case_id: Id
    question: Text
    status: Literal["reviewed", "draft"]
    provenance: Text
    expected_documents: Annotated[list[Id], Field(max_length=MAX_SOURCES)] = []
    reference_answer: Text | None = None
    # Each fact is a group of accepted spellings; one of them must appear.
    required_facts: Annotated[
        list[Annotated[list[Text], Field(min_length=1, max_length=50)]], Field(max_length=50)
    ] = []

    @property
    def item_id(self) -> str:
        return self.case_id


class JudgeItem(_Model):
    """One labelled claim. ``labelled_by`` of the manifest says who decided it."""

    item_id: Id
    question_id: Id
    question: Text
    claim: Text
    sources: Annotated[list[Id], Field(min_length=1, max_length=MAX_SOURCES)]
    label: Category | Literal["unsure"]


@dataclass(frozen=True, slots=True)
class Dataset:
    folder: Path
    manifest: Manifest
    sha256: str

    def file(self, kind: str, split: Split) -> DataFile:
        for file in self.manifest.files:
            if (file.kind, file.split) == (kind, split):
                return file
        raise Refused(f"dataset {self.manifest.dataset_id}: no file with {kind} for {split}")

    def cases(self, split: Split) -> tuple[Case, ...]:
        return _read(self, self.file("cases", split), Case)

    def judge_items(self, split: Split) -> tuple[JudgeItem, ...]:
        return _read(self, self.file("judge_items", split), JudgeItem)


def load(folder: Path, *, chunking_id: str) -> Dataset:
    """The manifest only. Refused when its source ids belong to another chunking."""
    path = folder / "dataset.json"
    value = parse_json(read_text(path), path.name)
    manifest = _checked(Manifest, value, path.name)
    if manifest.chunking_id != chunking_id:
        raise Refused(
            f"dataset {manifest.dataset_id}: made for chunking {manifest.chunking_id}, "
            f"but {chunking_id} is in use"
        )
    return Dataset(folder, manifest, value_hash(value))


def _read[M: (Case, JudgeItem)](dataset: Dataset, file: DataFile, model: type[M]) -> tuple[M, ...]:
    text = read_text(dataset.folder / file.name)
    if text_hash(text) != file.sha256:
        raise Refused(f"{file.name}: its content is not the one that dataset.json records")
    lines = text.removesuffix("\n").split("\n")
    if len(lines) != file.count:
        raise Refused(f"{file.name}: {len(lines)} lines, but {file.count} are recorded")
    found = [
        _checked(model, parse_json(line, f"{file.name}, line {number}"), f"{file.name}:{number}")
        for number, line in enumerate(lines, 1)
    ]
    if len({item.item_id for item in found}) != len(found):
        raise Refused(f"{file.name}: an id is used twice")
    return tuple(found)


def _checked[M: BaseModel](model: type[M], value: Any, where: str) -> M:
    try:
        return model.model_validate(value)
    except ValidationError as error:
        first = error.errors(include_input=False, include_url=False)[0]
        field = re.sub(r"[^\w.]", "?", ".".join(map(str, first["loc"])))[:80] or "the whole"
        raise Refused(f"{where}: {field}: {first['type']}") from None
