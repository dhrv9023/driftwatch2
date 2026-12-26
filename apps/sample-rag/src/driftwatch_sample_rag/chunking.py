"""Versioned chunking (gate P3-7, ADR-0019 D7, D8).

A document is cut at its headings, then between paragraphs. A code fence stays whole unless it is
longer than a chunk. Each chunk starts with its heading path, so that it can be understood, and
found, on its own. The same input and settings always give the same chunks and source ids.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Final

from driftwatch_sample_rag.corpus import Document

# Raise this number when the algorithm changes: it is a part of the retrieval version.
ALGORITHM: Final = 1
_HEADING: Final = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t#]*$")
_FENCE: Final = re.compile(r"^[ \t]*(```+|~~~+)")
_TITLE: Final = re.compile(r"^title:[ \t]*(.+?)[ \t]*$", re.MULTILINE)
_MAX_HEADING_PATH: Final = 160


@dataclass(frozen=True, slots=True)
class Chunk:
    source_id: str
    document_id: str
    position: int
    text: str


@dataclass(frozen=True, slots=True)
class _Block:
    text: str
    code: bool


def split_document(document: Document, max_chars: int, overlap_chars: int) -> tuple[Chunk, ...]:
    chunks: list[Chunk] = []
    for path, blocks in _sections(document.text):
        heading = path[:_MAX_HEADING_PATH]
        room = max_chars - (len(heading) + 2 if heading else 0)
        for body in _pack(blocks, room, overlap_chars):
            position = len(chunks) + 1
            text = f"{heading}\n\n{body}" if heading else body
            chunks.append(
                Chunk(f"{document.document_id}#{position}", document.document_id, position, text)
            )
    return tuple(chunks)


def _sections(text: str) -> Iterator[tuple[str, list[_Block]]]:
    """(heading path, blocks) for every section that has text of its own."""
    title, body = _front_matter(text)
    path: list[tuple[int, str]] = [(0, title)] if title else []
    blocks: list[_Block] = []
    lines: list[str] = []
    fence = ""

    def close_block(code: bool = False) -> None:
        joined = "\n".join(lines).strip("\n")
        if joined.strip():
            blocks.append(_Block(joined, code))
        lines.clear()

    for line in body.splitlines():
        mark = _FENCE.match(line)
        if fence:
            lines.append(line)
            if mark and mark.group(1).startswith(fence):
                fence = ""
                close_block(code=True)
        elif mark:
            close_block()
            fence = mark.group(1)
            lines.append(line)
        elif found := _HEADING.match(line):
            close_block()
            if blocks:
                yield " > ".join(name for _, name in path), list(blocks)
                blocks.clear()
            level = len(found.group(1))
            path = [item for item in path if item[0] < level] + [(level, found.group(2))]
        elif line.strip():
            lines.append(line)
        else:
            close_block()
    close_block(code=bool(fence))
    if blocks:
        yield " > ".join(name for _, name in path), list(blocks)


def _front_matter(text: str) -> tuple[str, str]:
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return "", text
    head, mark, body = text[4:].partition("\n---\n")
    if not mark:
        return "", text
    title = _TITLE.search(head)
    return (title.group(1) if title else ""), body


def _pack(blocks: list[_Block], room: int, overlap: int) -> Iterator[str]:
    """Join blocks up to ``room`` characters; each next chunk repeats the end of the last prose."""
    current = ""
    fresh = False  # Whether ``current`` holds anything besides the repeated text.
    for block in blocks:
        for piece in _fit(block, room):
            joined = f"{current}\n\n{piece}" if current else piece
            if len(joined) <= room:
                current, fresh = joined, True
                continue
            if fresh:
                yield current
            tail = "" if block.code else _tail(current, overlap)
            with_tail = f"{tail}\n\n{piece}" if tail else piece
            current = with_tail if len(with_tail) <= room else piece
            fresh = True
    if fresh:
        yield current


def _fit(block: _Block, room: int) -> Iterator[str]:
    """The block itself, or pieces of it that fit: whole lines first, then cuts at a space."""
    if len(block.text) <= room:
        yield block.text
        return
    current = ""
    for line in block.text.splitlines():
        for part in _cut(line, room):
            joined = f"{current}\n{part}" if current else part
            if len(joined) <= room:
                current = joined
            else:
                yield current
                current = part
    if current:
        yield current


def _cut(line: str, room: int) -> Iterator[str]:
    """A line in parts of at most ``room`` characters. A word is cut only when it is longer."""
    while len(line) > room:
        space = line.rfind(" ", 1, room + 1)
        end = space if space > 0 else room
        yield line[:end]
        line = line[end:].removeprefix(" ")
    yield line


def _tail(text: str, overlap: int) -> str:
    """The last whole words of ``text``, at most ``overlap`` characters."""
    if overlap == 0 or not text or "```" in text[-overlap:]:
        return ""
    if len(text) <= overlap:
        return ""  # Repeating a whole chunk adds nothing.
    _, _, words = text[-overlap:].partition(" ")
    return words.strip()
