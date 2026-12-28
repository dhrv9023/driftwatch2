"""An answer cut into claims that can be checked one by one (ADR-0021 D12).

Deterministic: the same answer always gives the same claims, and no model takes part, so there is
no second source of errors that nobody has labelled. A claim is a sentence or a list entry that
states something. A question, a heading and a fragment without two words are not claims.
"""

import re
from bisect import bisect_right
from dataclasses import dataclass
from typing import Final, Literal

VERSION: Final = "1"
MAX_ANSWER_CHARS: Final = 20_000
FailureReason = Literal["empty_answer", "no_claim", "too_many_claims", "answer_too_long"]

_FENCE: Final = re.compile(r"^[ \t]*(?:```|~~~)")
_BULLET: Final = re.compile(r"^[ \t]*(?:[-*+\u2022]|\d{1,3}[.)])[ \t]+")
_HEADING: Final = re.compile(r"^[ \t]*#{1,6}[ \t]")
_CITATION: Final = re.compile(r"[ \t]*\[[^\[\]\s]{1,200}#\d{1,6}\]")
# The end of a sentence: a mark, closing quotes or brackets, then a space or the end of the line.
_END: Final = re.compile(
    r"[.!?\u3002\uff01\uff1f]+[\"'\u201d\u2019)\]]*(?=\s|$)|[\u3002\uff01\uff1f]"
)
_ABBREVIATION: Final = re.compile(
    r"(?:\b(?:e\.g|i\.e|etc|vs|cf|approx|incl|resp|fig|sec|dr|mr|ms|mrs)|(?:^|\s)[A-Za-z])\.$",
    re.IGNORECASE,
)
_WORD: Final = re.compile(r"[^\W_]+")
_ABSTAINS: Final = re.compile(
    r"^(?:(?:sorry|unfortunately)[, ]+)?(?:the|these|those)\s+(?:\w+\s+)?"
    r"(?:passages?|documents?|context|sources?)\s+(?:do(?:es)?\s+not|don't|doesn't)\s+"
    r"(?:contain|include|provide|mention|state|give|answer|say)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class Extraction:
    claims: tuple[str, ...]
    failure: FailureReason | None = None


def extract(answer: str, max_claims: int) -> Extraction:
    """The claims, or the reason why there are none. More than the limit is never cut silently."""
    if len(answer) > MAX_ANSWER_CHARS:
        return Extraction((), "answer_too_long")
    if not answer.strip():
        return Extraction((), "empty_answer")
    claims = tuple(dict.fromkeys(_statements(answer)))
    if not claims:
        return Extraction((), "no_claim")
    if len(claims) > max_claims:
        return Extraction((), "too_many_claims")
    return Extraction(claims)


def abstains(answer: str) -> bool:
    """Whether the whole answer only says that the passages hold no answer."""
    statements = list(_statements(answer))
    return len(statements) == 1 and _ABSTAINS.match(statements[0]) is not None


def sentences(text: str) -> list[str]:
    """Every statement of a text without a limit, for texts that are already bounded."""
    return _statements(text)


def _statements(answer: str) -> list[str]:
    found: list[str] = []
    paragraph: list[str] = []
    fenced = False

    def close() -> None:
        found.extend(_sentences(" ".join(paragraph)))
        paragraph.clear()

    for line in answer.replace("\r\n", "\n").split("\n"):
        if _FENCE.match(line):
            close()
            fenced = not fenced
        elif fenced or _HEADING.match(line) or not line.strip():
            close()
        else:
            entry = _BULLET.sub("", line, count=1)
            if entry != line:
                close()
            paragraph.append(entry.strip())
    close()
    return found


def _sentences(text: str) -> list[str]:
    text = _CITATION.sub("", text)
    parts: list[str] = []
    start = 0
    marks = [at for at, char in enumerate(text) if char == "`"]
    if len(marks) % 2:
        marks.pop()  # A mark without a partner opens nothing.
    for end in _END.finditer(text):
        inside = bisect_right(marks, end.start()) % 2 == 1  # Between two backticks: code.
        # The text before the mark is looked at in a window, so that the time stays linear.
        if inside or _ABBREVIATION.search(text[max(start, end.end() - 12) : end.end()]):
            continue
        parts.append(text[start : end.end()])
        start = end.end()
    parts.append(text[start:])
    return [part for part in (" ".join(p.split()) for p in parts) if _states_something(part)]


def _states_something(part: str) -> bool:
    if part.rstrip("\"'\u201d\u2019)]").endswith(("?", "\uff1f", ":")):
        return False
    return len(_WORD.findall(part)) >= 2 or any(ord(char) > 0x2E80 for char in part)
