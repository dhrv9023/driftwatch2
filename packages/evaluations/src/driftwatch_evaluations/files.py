"""Reading and writing the files of an evaluation: bounded, hashed, and never half written."""

import hashlib
import json
import os
import re
from collections.abc import Collection
from pathlib import Path
from typing import Any, Final

MAX_BYTES: Final = 16 * 1024 * 1024
_MARK: Final = re.compile(r"<!-- (driftwatch-[a-z-]+/\d+) -->\n")


class Refused(Exception):
    """An input that must not be used. The message names a place and a rule, never content."""


def read_text(path: Path, max_bytes: int = MAX_BYTES) -> str:
    """The file as UTF-8 with LF line ends, whatever Git or an editor did to them."""
    try:
        with path.open("rb") as file:
            raw = file.read(max_bytes + 1)
    except OSError as error:
        raise Refused(f"{path.name}: cannot be read ({type(error).__name__})") from None
    if len(raw) > max_bytes:
        raise Refused(f"{path.name}: larger than {max_bytes} bytes")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Refused(f"{path.name}: not UTF-8") from None
    return text.replace("\r\n", "\n")


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_hash(path: Path) -> str:
    """SHA-256 of the text with LF line ends, so that it is the same on every system."""
    return text_hash(read_text(path))


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def value_hash(value: object) -> str:
    return text_hash(canonical(value))


def parse_json(text: str, name: str) -> Any:
    """Strict JSON: a repeated key, NaN and Infinity are refused."""

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        found = dict(items)
        if len(found) != len(items):
            raise ValueError("repeated key")
        return found

    def constant(_: str) -> Any:
        raise ValueError("not a number")

    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)
    except (ValueError, RecursionError) as error:
        line = error.lineno if isinstance(error, json.JSONDecodeError) else None
        where = f"{name}, line {line}" if line else name
        raise Refused(f"{where}: not valid JSON") from None


def guard_output(path: Path, formats: Collection[str], option: str = "--output") -> None:
    """Refuses a place where a file must not be written (P5-F6, P6-D24).

    Never into the folder of a dataset; never over a file below a folder with a MANIFEST.md, which
    is evidence; and over any other file only if it says that it is of one of ``formats``. A link
    is followed first.
    """
    try:
        target = path.resolve()
        above = target.parents
        if any((folder / "dataset.json").exists() for folder in above):
            raise Refused(f"{option}: must not be inside a dataset folder")
        if not target.exists():
            return
        if any((folder / "MANIFEST.md").exists() for folder in above):
            raise Refused(f"{option}: must not replace a file of the evidence")
        regular = target.is_file()
    except (OSError, ValueError) as error:
        raise Refused(f"{option}: cannot be written ({type(error).__name__})") from None
    if not regular or _format_of(target) not in formats:
        raise Refused(f"{option}: {path.name} exists and is not a file that this command wrote")


def _format_of(path: Path) -> str | None:
    """What a file says it is: ``format`` of a JSON object, or the mark of a Markdown report."""
    try:
        text = read_text(path)
        mark = _MARK.match(text)
        if mark is not None:
            return mark[1]
        value = parse_json(text, path.name)
    except Refused:
        return None
    found = value.get("format") if isinstance(value, dict) else None
    return found if isinstance(found, str) else None


def write_text(path: Path, text: str) -> None:
    """Replaces the file in one step: a reader sees the old or the new one, never half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{os.getpid()}.part")
    try:
        part.write_text(text, encoding="utf-8", newline="\n")
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)
