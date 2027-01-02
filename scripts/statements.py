"""What the documents say of gates, phases, commits, figures and kinds (P6-D41).

Part of ``poe check-docs``. The older checks compare sentences of one phase that they know. This one
reads every document of Phases 6 and later, and the three entry documents, sentence by sentence:

1. **Gates.** A sentence or a table row that gives a gate, or "all gates", a state must agree with
   the one source of that phase: ``owner_gate_decisions`` in its ``facts.json``, or ``gates`` in
   that of Phase 5.
2. **Forbidden phrases** (``FORBIDDEN``), such as "signed off", "human-validated" or "superior".
   They are allowed in a *denial* only. A denial is, and nothing else is: a word of ``_DENIES``
   before the phrase in the same sentence; quotation marks around the phrase; or a sentence that is
   recorded as a quotation in a ``facts.json``, or with its reason under ``allowed`` in
   the register. To deny something, write the "not" first.
3. **Headline figures.** docs/evidence/statements.json names each one once: the file and the place
   in it that gives the value, and the words around the figure. Every place where a document writes
   those words must give the same value.
4. **Kinds.** A number of runs or of false alerts must name its kind of evidence, in the sentence
   or in the heading above it, in a table also in a column "Kind", and numbers of two kinds are
   never added up.
5. **References:** commits are in the history, CI runs and numbers of passed tests are recorded,
   phases and migrations exist, and headings and numbered
   lists count up by one.

It cannot understand a text. A false sentence in words that no rule knows is not noticed; what was
missed in a measurement is in docs/evidence/fix-close-audit-2027-01/mutation-results.md.
"""

import json
import re
import subprocess
import sys
from collections.abc import Callable, Iterator
from functools import cache
from pathlib import Path
from typing import Any, Final

import phase6_statements

ROOT: Final = Path(__file__).resolve().parents[1]
REGISTER: Final = "docs/evidence/statements.json"
GATES: Final = "docs/PHASE_GATES.md"
STATUS: Final = "docs/PROJECT_STATUS.md"
# mutation-results.md beside these quotes false sentences, so it is not read.
RECORD: Final = "docs/evidence/fix-close-audit-2027-01"
CLOSED: Final = "docs/evidence/close-records-2027-01/SUMMARY.md"
METHODOLOGY: Final = "docs/benchmark-methodology.md"
FACTS: Final = {p: f"docs/evidence/phase-{p.lower()}/facts.json" for p in ("5", "6", "6A", "7")}
FOLDERS: Final = ("6", "6a", "7")
# Written before their results and never edited: a frozen file cannot be corrected.
FROZEN: Final = re.compile(r"(?:PREREGISTRATION|FREEZE)[\w-]*\.md$|MANIFEST\.md$")
PHASES: Final = frozenset((*map(str, range(12)), "6A", "7B", "10A", "10B", "11A", "11B", "11C"))
Read = Callable[[str], str]

_DENIES: Final = re.compile(
    r"(?i)\b(?:no|not|none|never|nothing|nobody|neither|nor|without|cannot|only|until|unless|if"
    r"|whether|before|must|forbidden|refuses?d?)\b"
)
_KIND: Final = re.compile(
    r"(?i)\b(?:synthetic|made[- ]up|stub|fixture|recorded|replayed|live(?:-model)?)\b"
)


def documents() -> list[str]:
    paths = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / STATUS, ROOT / GATES]
    paths += [ROOT / METHODOLOGY, *sorted((ROOT / "docs/ADR").glob("002[2-9]-*.md"))]
    for phase in FOLDERS:
        paths += sorted((ROOT / f"docs/phase-{phase}").glob("*.md"))
        paths += sorted((ROOT / f"docs/evidence/phase-{phase}").glob("*.md"))
    paths += [ROOT / RECORD / name for name in ("SUMMARY.md", "decisions.md", "seed-sweep.md")]
    paths.append(ROOT / CLOSED)
    return [
        path.relative_to(ROOT).as_posix()
        for path in paths
        if path.exists() and not FROZEN.search(path.name)
    ]


def _register(read: Read) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(read(REGISTER))
    return found


def _facts(read: Read) -> dict[str, dict[str, Any]]:
    found = {}
    for phase, path in FACTS.items():
        if (ROOT / path).exists():
            value = json.loads(read(path))
            found[phase] = value.get("recorded", value)
    return found


def gate_states(read: Read) -> dict[str, str]:
    """ "closed", "closed as limited" or "open" for every gate that has a source."""
    states: dict[str, str] = {}
    for recorded in _facts(read).values():
        if "owner_gate_decisions" in recorded:
            states |= phase6_statements.gate_map(recorded)
            continue
        for gate, told in recorded["gates"].items():
            state = told if isinstance(told, str) else told["state"]
            # The builder's words, such as "evidence ready", close nothing.
            states[gate] = state if state.startswith("closed") else "open"
    return states


# ----- reading a text


def sentences(text: str) -> Iterator[tuple[str, str, str]]:
    """(heading, line, sentence) without the marks for bold. A cell of a table is a sentence."""
    heading, top, code = "", "", False
    for line in text.replace("**", "").splitlines():
        if line.startswith("```"):
            code = not code
        if code or line.startswith(("<!--", "|---", "| ---")):
            continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            title = line.lstrip("# ")
            top, heading = (title, title) if level <= 2 else (top, f"{top} / {title}")
        for one in re.split(r"(?<=[.;!?])\s+|(?<!\\)\|", line):
            if one.strip():
                yield heading, line, one.strip()


def _denied(sentence: str, match: re.Match[str]) -> bool:
    before = sentence[: match.start()]
    if _DENIES.search(before) or before.count('"') % 2:
        return True
    # "no" and "not" may also stand inside the phrase, where the pattern allows a gap.
    return bool(_DENIES.search(match[0])) and not _NO_IS_THE_CLAIM.search(match[0])


# ----- 1. gates

_ID: Final = r"(?:P\d+|6A)-\d+"
_IDS: Final = rf"{_ID}(?:(?:, and |, | and | to |/){_ID})*"
_DONE: Final = (
    r"closed as limited|closed|signed off|accepted|approved|passed|met|complete|completed|done"
)
_AFTER: Final = re.compile(rf"\b({_IDS})\b([^|;:]{{0,60}}?)\b({_DONE}|open)\b", re.I)
_BEFORE: Final = re.compile(rf"\b({_DONE}|open)((?: the)?(?: gates?)?:? )({_IDS})\b", re.I)
_MAYBE: Final = re.compile(
    r"(?i)\b(?:decides?|decided|until|unless|if|whether|before|can|could|may|must|should|to be"
    r"|review|requires?|asks?|when|once|waits?)\b"
)
_NEGATION: Final = re.compile(r"(?i)\b(?:no|not|none|never|nobody|nothing|neither|cannot)\b")
_NUMBER: Final = {
    word: n
    for n, word in enumerate(
        (
            *("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"),
            *("ten", "eleven", "twelve", "thirteen", "fourteen"),
        )
    )
}
_ALL: Final = re.compile(
    rf"\b(?P<many>all|every|each|both|none|{'|'.join(_NUMBER)}|\d+)\b"
    rf"(?P<gap>(?: of| its| the| these| them| \w+)?(?: \w+)?) gates?\b(?P<mid>[^.;|]{{0,50}}?)"
    rf"\b(?P<state>{_DONE}|open)\b",
    re.I,
)
_LABEL: Final = re.compile(rf"\bgates?: (?P<mid>[^.;|]{{0,25}}?)\b(?P<state>{_DONE}|open)\b", re.I)


def _expand(names: str) -> list[str]:
    found: list[str] = []
    for one, two in re.findall(rf"({_ID})(?: to ({_ID}))?", names, re.I):
        prefix, first = one.upper().rsplit("-", 1)
        last = two.rsplit("-", 1)[1] if two else first
        found += [f"{prefix}-{n}" for n in range(int(first), int(last) + 1)]
    return found


def _phase_of(path: str, line: str, at: int) -> str | None:
    """The phase named last before a sentence, else the one of the document."""
    named = re.findall(r"\bPhase (\d+[AB]?)\b", line[:at])
    if named:
        return str(named[-1])
    if match := re.match(r"\| (\d+[AB]?) ", line):
        return match[1]
    if match := re.search(r"phase-(\d+a?)", path):
        return match[1].upper()
    return None


def gates(path: str, text: str, states: dict[str, str]) -> Iterator[str]:
    for heading, line, sentence in sentences(text):
        claims = [(m[1], m[2], m[3]) for m in _AFTER.finditer(sentence)]
        claims += [(m[3], sentence[: m.start()][-25:], m[1]) for m in _BEFORE.finditer(sentence)]
        for names, between, told in claims:
            if _MAYBE.search(between) or _KIND.search(between):
                continue
            no, state = bool(_NEGATION.search(between)), told.lower()
            for gate in _expand(names):
                if (known := states.get(gate)) is None:
                    continue
                says_open = (state == "open") != no
                if state in ("met", "passed") and known != "open":
                    continue  # A closed gate may be "not met in test 1"; nothing else follows.
                if says_open != (known == "open"):
                    yield f"{path}: {gate} is {known}, not {'not ' * no}{told}: {sentence[:80]!r}"
        where = line.find(sentence)
        for match in (*_ALL.finditer(sentence), *_LABEL.finditer(sentence)):
            yield from _collective(path, heading, line, sentence, where, match, states)
    if path == GATES:
        for gate, told in re.findall(rf"^\| \*\*({_ID})\*\* \| ([^|]+?) \|", text, re.M):
            known = states.get(gate)
            if known is not None and re.sub(r" \(.*", "", told).lower() != known:
                yield f"{path}: the table of decisions says {told} of {gate}, which is {known}"


def _collective(
    path: str,
    heading: str,
    line: str,
    sentence: str,
    where: int,
    match: re.Match[str],
    states: dict[str, str],
) -> Iterator[str]:
    """ "All gates are closed", "nine gates closed", "Gates: all met"."""
    groups = match.groupdict()
    before = sentence[: match.start()]
    if _MAYBE.search(before[-30:]) or _MAYBE.search(groups["mid"]) or before.count('"') % 2:
        return
    after = re.match(r"[^.;|]{0,40}?\bof Phase (\d+[AB]?)", sentence[match.start() :])
    inside = re.search(r"\bPhase (\d+[AB]?)\b", match[0])
    phase = (
        after[1]
        if after
        else inside[1]
        if inside
        else _phase_of(path, line, where + match.start()) or _phase_of(path, heading, len(heading))
    )
    prefix = "6A-" if phase == "6A" else f"P{phase}-"
    known = [state for gate, state in states.items() if gate.startswith(prefix)]
    if phase is not None and not known:
        return  # A phase without a source of its own; its gates were decided before Phase 5.
    if phase is None:
        known = list(states.values())
    many = (groups.get("many") or "all").lower()
    is_open = (groups["state"].lower() == "open") != bool(_NEGATION.search(groups["mid"]))
    limited = groups["state"].lower() == "closed as limited"
    count = sum(
        state == "open" if is_open else state.startswith("closed as") if limited
        else state.startswith("closed")
        for state in known
    )  # fmt: skip
    if groups["state"].lower() in ("met", "passed") and many in _NUMBER:
        return  # "One gate not met" counts something else than the gates that are open.
    exact = sum(state == "closed" for state in known)
    if many in ("all", "every", "each", "both"):
        right = count == len(known)
    elif many in ("no", "none", "0"):
        right = count == 0
    else:
        said = _NUMBER.get(many, -1) if not many.isdigit() else int(many)
        right = said in (count, exact if not is_open and not limited else count)
    if not right:
        yield f"{path}: {match[0]!r}: {count} of {len(known)} are"


# ----- 2. forbidden phrases

_TOOL: Final = r"\b(?:detectors?|gate|DriftWatch|benchmark|checks?)\b"
FORBIDDEN: Final[dict[str, str]] = {
    r"\bsign(?:ed|s)?[- ]off\b": "only the owner decides a gate, and says closed",
    r"\bhuman[- ](?:validated|labelled|checked|made)\b": "the labels are an AI's",
    r"\b(?:persons?|people|humans?) (?:has |have )?(?:validated|checked|labelled|reviewed)\b"
    r"[^.;|]{0,30}\b(?:labels?|judge)\b": "the labels are an AI's",
    r"\bjudge\b[^.;|]{0,60}(?<![-\w])(?:trusted|validated|confirmed|confirms|reliable"
    r"|relied on)\b": "the judge is ADVISORY",
    r"\b(?:trusted|validated|reliable) (?:local )?judge\b": "the judge is ADVISORY",
    r"\bno longer advisory\b": "the judge is ADVISORY",
    r"\bindependent(?:ly)? validat(?:ion|ed)\b": "only the builder validated this",
    r"\bsuperior(?:ity)?\b|\boutperform\w*|\bbeats?\b|\bstate[- ]of[- ]the[- ]art\b"
    r"|\bbest[- ]in[- ]class\b|\bbest (?:available|tool|detectors?)\b"
    r"|\bbetter than (?:any|every|all|other)\b|\bno other (?:tool|product|detector)\b"
    r"|\bleaderboard\b": "nothing is compared with another product",
    r"\bguarantee[sd]?\b": "a test shows, it does not guarantee",
    r"\bnever (?:raises?|gives?|has|have|had|causes?) (?:an? |any )?false (?:alert|alarm)s?\b"
    r"|\b(?:no|zero) false (?:alert|alarm)s? (?:at all|ever|in any|on all|anywhere)\b"
    r"|\bfalse (?:alert|alarm)s? (?:do|does|did) not (?:occur|happen)\b"
    r"|\bfalse[- ](?:alert|alarm)s? rate (?:is|was) (?:zero|0)\b"
    r"|\bzero false (?:alert|alarm)s?\b": "a count of 0 is written with its runs and its kind",
    rf"{_TOOL}[^.;|]{{0,40}}\b(?:find|finds|catch|catches|detects?|stops|blocks)\b"
    r"(?: \w+)? (?:all|every|any)\b": "an absolute claim; say what was found, and where",
}
# Here "no" and "never" are the claim and not its denial.
_NO_IS_THE_CLAIM: Final = re.compile(
    r"(?i)no longer advisory|no other|never (?:raise|give|ha|cause)|no false|do(?:es)? not (?:occur"
    r"|happen)|did not (?:occur|happen)"
)
_FORBIDDEN: Final = [(re.compile(p, re.I), why) for p, why in FORBIDDEN.items()]


def phrases(path: str, text: str) -> Iterator[str]:
    for _, _, sentence in sentences(text):
        for pattern, why in _FORBIDDEN:
            for match in pattern.finditer(sentence):
                if not _denied(sentence, match):
                    yield f"{path}: {match[0]!r} in {sentence[:80]!r}: {why}"


# ----- 3. headline figures


def _value(source: dict[str, Any]) -> float:
    """The value at a place of a stored JSON file; ``where`` is a list of keys and indices."""
    return _stored(source["file"], json.dumps(source["where"])) * float(source.get("times", 1))


@cache
def _stored(file: str, where: str) -> float:
    value: Any = json.loads((ROOT / file).read_text("utf-8"))
    for key in json.loads(where):
        if isinstance(key, dict):  # {"count": {...}}: how many entries have these values.
            value = sum(all(one.get(k) == v for k, v in key["count"].items()) for one in value)
        else:
            value = value[key]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(f"{file}: {where} is no number")
    return float(value)


def figures(read: Read, register: dict[str, Any]) -> Iterator[str]:
    """Each registered figure wherever its words are written, rounded as the document rounds it."""
    for one in register["figures"]:
        wanted = [_value(source) for source in one["sources"]]
        found = 0
        for path in one["documents"]:
            text = read(path).replace("**", "")
            for match in re.finditer(one["words"], text):
                found += 1
                for told, value in zip(match.groups(), wanted, strict=True):
                    plain = told.replace(",", "")
                    digits = len(plain.partition(".")[2])
                    if abs(float(plain) - value) > 0.5 * 10**-digits + 1e-9:
                        yield f"{path}: {match[0][:80]!r}: {one['id']} is {value:g}, not {told}"
        if not found:
            yield f"{REGISTER}: {one['id']}: no document has these words"


# ----- 4. kinds

_RUNS: Final = re.compile(
    r"(?i)(?<![\d.,-])(?:\d[\d,]*|zero|no|one|two|three|four|five|six|seven|eight|nine|ten)"
    r"(?: of (?:the )?\d[\d,]*)?(?: (?:held-out|valid|planned|scenario|separate))?"
    r" (?:runs?\b(?! (?:each|for each))|false (?:alert|alarm)s?\b)"
)
_TOTAL: Final = re.compile(
    r"(?i)\b(?:in total|altogether|together|combined|across (?:both|all)|over (?:both|all)"
    r"|a total is)\b"
)
# The documents in which results of several kinds stand side by side.
SEVERAL_KINDS: Final = (
    "docs/evidence/phase-7/completion-report.md",
    "docs/evidence/phase-7/results.md",
    "docs/phase-7/benchmark.md",
    METHODOLOGY,
)
_KIND_NAMES: Final = {
    "fixture": r"fixture|recorded|replayed",
    "synthetic": r"synthetic|made[- ]up|stub",
    "live-model": r"live(?:-model)?",
}


def _kinds(text: str) -> set[str]:
    return {kind for kind, words in _KIND_NAMES.items() if re.search(rf"(?i)\b(?:{words})\b", text)}


def kinds(path: str, text: str) -> Iterator[str]:
    header: list[str] = []
    for heading, line, sentence in sentences(text):
        if line.startswith("|"):  # A table may name its kind in a column (P7-D28).
            header = header or [cell.strip() for cell in line.lower().split("|")]
            if "kind" in header:
                continue
        else:
            header = []
        total = _TOTAL.search(sentence)
        figure = _RUNS.search(sentence)
        if total and not _denied(sentence, total) and (figure or "kind" in sentence.lower()):
            if len(_kinds(sentence)) != 1:
                yield f"{path}: {sentence[:90]!r}: kinds of evidence are never added up"
        elif figure and not _kinds(sentence) and len(_kinds(heading)) != 1:
            yield f"{path}: {figure[0]!r} in {sentence[:80]!r}: of which kind?"


# ----- 5. references


@cache
def _commits() -> frozenset[str]:
    done = subprocess.run(
        ["git", "rev-list", "HEAD", "--all"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return frozenset(line[:7] for line in done.stdout.splitlines())


def references(path: str, text: str, runs: set[str], passed: set[str]) -> Iterator[str]:
    for commit in sorted(set(re.findall(r"`([0-9a-f]{7})(?:[0-9a-f]{33})?`", text))):
        if commit not in _commits():
            yield f"{path}: {commit} is no commit of this history"
    for run in sorted(set(re.findall(r"(?<![\w.])\d{11}(?![\w.]\w)", text)) - runs):
        yield f"{path}: CI run {run} is not recorded"
    for phase in re.findall(r"\bPhases? (\d+[AB]?)\b", text):
        if phase not in PHASES:
            yield f"{path}: there is no Phase {phase}"
    for number in re.findall(r"\b[Mm]igration (\d+)\b", text):
        if not list((ROOT / "migrations/versions").glob(f"*{number}*")) or len(number) != 4:
            yield f"{path}: there is no migration {number}"
    told = [int(n) for n in re.findall(r"^## (\d+)\. ", text, re.M)]
    if told and told != list(range(told[0], told[0] + len(told))):
        yield f"{path}: the headings count {told}"
    last = 0
    for number in re.findall(r"^(\d+\. |#|$)", text, re.M):
        now = int(number[:-2]) if number.endswith(". ") else 0
        if now and now not in (1, last + 1):
            yield f"{path}: a numbered list goes from {last} to {now}"
        last = now or (0 if number == "#" else last)
    if re.search(r"phase-(?:6a|7)", path):  # Phase 6 compares its own.
        for count in re.findall(r"(?<![\d.,])(\d[\d,]*) (?:tests )?passed\b", text):
            if count.replace(",", "") not in passed:
                yield f"{path}: {count} passed: no such test run is recorded"


_MERGED: Final = re.compile(
    r"\bPhase (\d+[AB]?)\b[^.;|]{0,40}?\b(?:is|was|has been|were) (?:now )?(merged|tagged)\b"
)
_TAG: Final = re.compile(
    r"`phase-(\d+a?)-complete`[^.;|]{0,20}\b(?:is|was|has been) set\b|"
    r"\btagged `phase-(\d+a?)-complete`"
)


def merges(path: str, text: str, merged: dict[str, str]) -> Iterator[str]:
    """Which phases are in ``main``. Only the register says so."""
    for _, _, sentence in sentences(text):
        for pattern in (_MERGED, _TAG):
            for match in pattern.finditer(sentence):
                phase = (match[1] or match[2]).upper()
                if phase not in merged and not _denied(sentence, match):
                    yield f"{path}: {match[0]!r}: Phase {phase} is not merged and has no tag"


# ----- all of it


def mistakes(read: Read) -> Iterator[str]:
    register, facts = _register(read), _facts(read)
    states = gate_states(read)
    runs = {run for recorded in facts.values() for run in recorded["ci_runs"]}
    passed = {str(n) for n in register["passed"]}
    for phase in ("6A", "7"):
        if phase in facts:
            told = json.dumps(facts[phase]["tests"])
            passed |= {n.replace(",", "") for n in re.findall(r"(\d[\d,]*) passed", told)}
    quotations: dict[str, list[str]] = {}
    for recorded in facts.values():
        for path, quoted in recorded.get("quotations", {}).items():
            quotations.setdefault(path, []).extend(quoted)
    for one in register["allowed"]:
        quotations.setdefault(one["document"], []).append(one["text"])
    for path in documents():
        text = read(path).replace("**", "") if path != GATES else read(path)
        for quotation in quotations.get(path, []):
            if quotation not in text:
                yield f"{path}: a recorded quotation is gone: {quotation[:60]}"
            text = text.replace(quotation, "")
        yield from gates(path, text, states)
        yield from phrases(path, text)
        yield from references(path, text, runs, passed)
        yield from merges(path, text, register["merged"])
        if path in SEVERAL_KINDS:
            yield from kinds(path, text)
    yield from figures(read, register)


def main() -> int:
    found = list(mistakes(lambda path: (ROOT / path).read_text("utf-8")))
    print("\n".join([*found, f"{len(found)} mistakes"]))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
