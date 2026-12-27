"""Words in common, the only thing that the lexical evaluators know (ADR-0021 D12)."""

import re
import unicodedata
from collections.abc import Collection
from typing import Final

# A flag, path, number with unit, or name such as keep_firing_for stays one word.
_WORD: Final = re.compile(r"[^\W_]+(?:[._/:%-]+[^\W_]+)*%?|\{\{|\}\}")
_PART: Final = re.compile(r"[^\W_]+")
_NUMBER: Final = re.compile(r"\d+(?:\.\d+)*")
_STOP_WORDS: Final = """
    a about after all also an and any are as at be because been before being but by can could did
    do does each for from had has have how i if in into is it its may me might more most must my no
    nor not of on one only or other our over own same shall should so some such than that the their
    them then there these they this those through to too under until up us use used uses using very
    was we were what when where which while who why will with within without would you your
"""
_STOP: Final = frozenset(_STOP_WORDS.split())
_NEGATION: Final = re.compile(
    r"\b(?:not|no|never|none|nothing|neither|nor|cannot|without)\b|n['\u2019]t\b", re.IGNORECASE
)
_NUMBERS: Final = """
    zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen
    sixteen seventeen eighteen nineteen twenty
"""
_TENS: Final = "thirty forty fifty sixty seventy eighty ninety"
_SMALL: Final = {
    **{word: str(number) for number, word in enumerate(_NUMBERS.split())},
    **{word: str(number * 10) for number, word in enumerate(_TENS.split(), 3)},
}
_SUFFIXES: Final = ("ations", "ation", "ings", "ing", "edly", "ies", "ied", "ed", "es", "ly", "s")


def normal(text: str) -> str:
    """One spelling of the same characters: NFKC, plain dashes and quotes, single spaces."""
    text = unicodedata.normalize("NFKC", text).replace("\u2019", "'")
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    return " ".join(text.split()).casefold()


def terms(text: str) -> frozenset[str]:
    """The words that carry meaning, without their endings. Compound names count by their parts."""
    found = set()
    for part in _PART.findall(normal(text)):
        if part not in _STOP:
            found.add(_stem(_SMALL.get(part, part)))
    return frozenset(found)


def exact_terms(text: str) -> frozenset[str]:
    """Numbers, paths and names in code form: one wrong character changes the meaning."""
    text = normal(text)
    found = set(_NUMBER.findall(text))
    found |= {word for word in _WORD.findall(text) if "_" in word or "/" in word}
    # "one" is mostly a pronoun. "twenty-four" gives 20 and 4: not found is the safe side.
    found |= {_SMALL[word] for word in _PART.findall(text) if word != "one" and word in _SMALL}
    return frozenset(found)


def negations(text: str) -> int:
    return len(_NEGATION.findall(normal(text)))


def share(wanted: Collection[str], present: Collection[str]) -> float:
    """The part of ``wanted`` that is in ``present``; 0 when nothing is wanted."""
    return sum(word in present for word in wanted) / len(wanted) if wanted else 0.0


def contains(text: str, phrase: str) -> bool:
    """The phrase as whole words: ``3`` is not in ``30`` and ``fire`` is not in ``fires``."""
    phrase = normal(phrase)
    left = r"(?<![^\W_])" if phrase[:1].isalnum() else ""
    right = r"(?![^\W_])" if phrase[-1:].isalnum() else ""
    return bool(phrase) and re.search(left + re.escape(phrase) + right, normal(text)) is not None


def _stem(word: str) -> str:
    for suffix in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word.removesuffix(suffix)
            break
    if len(word) > 3:
        word = word.removesuffix("e")
    if len(word) > 5:
        word = word.removesuffix("at")  # evaluate, evaluated and evaluation
    # running and run
    return word[:-1] if len(word) > 3 and word[-1] == word[-2] else word
