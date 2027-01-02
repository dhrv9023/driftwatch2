"""What the documents of Phase 6 say in words, against the facts (audit finding F3, P6-D38).

Three kinds of comparison, all part of ``poe check-docs`` through ``phase6_facts.mistakes``:

1. ``sentences``: sentences that are made here from the raw results, the policies and the code. Each
   must be in its document word for word, so any change of a figure in it is noticed.
2. patterns: forms such as "exit code 12 (inconclusive)", "48 of 49 changes", "`1df3e98`" or "the
   judge is TRUSTED", wherever they are written.
3. tables: every row of a gate matrix, of the owner's decisions, of the traceability matrix and of
   the manifest.

Not noticed: a wrong sentence of another form. The list of what is known not to be checkable is in
tests/contract/test_phase6_statements.py.
"""

import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Final

from driftwatch_evaluations.files import file_hash, value_hash
from driftwatch_evaluations.release.decision import EXIT_CODES
from driftwatch_evaluations.release.policy import PolicyContent, load_policy
from driftwatch_ingest import integrity

ROOT: Final = Path(__file__).resolve().parents[1]
POLICIES: Final = ROOT / "release" / "policies"
EVIDENCE: Final = "docs/evidence/phase-6"
RAW: Final = ROOT / EVIDENCE / "release"
REPORT: Final = f"{EVIDENCE}/completion-report.md"
RESULTS: Final = f"{EVIDENCE}/results.md"
LISTING: Final = f"{EVIDENCE}/release-v2/registry.json"
MANIFEST: Final = f"{EVIDENCE}/MANIFEST.md"
GATE: Final = "docs/phase-6/release-gate.md"
PLAN: Final = "docs/phase-6/PLAN.md"
RTM: Final = "docs/phase-6/RTM.md"
STATUS: Final = "docs/PROJECT_STATUS.md"
ADR: Final = "docs/ADR/0022-phase-6-decisions.md"

Read = Callable[[str], str]
NUMBERS: Final = {3: "Three", 7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten", 11: "Eleven"}


# ----- 1. sentences made from the sources


def _by_case(folder: str) -> tuple[int, int, int]:
    """For groundedness of a check: how many questions stayed the same, got better, got worse."""
    run = json.loads((RAW / folder / "saved-run.json").read_text("utf-8"))
    means: dict[str, dict[str, float]] = {}
    for arm in ("baseline", "candidate"):
        for answer in run["arms"][arm]["answers"]:
            score = answer["results"]["groundedness_lexical"]
            value = score["n"] / score["d"] if score["state"] == "ok" and score["d"] else 0.0
            case = means.setdefault(answer["case_id"], {})
            case[arm] = case.get(arm, 0.0) + value / run["repeats"]
    changes = [round(case["candidate"] - case["baseline"], 9) for case in means.values()]
    better, worse = sum(c > 0 for c in changes), sum(c < 0 for c in changes)
    return len(changes) - better - worse, better, worse


def _single_results() -> tuple[int, int]:
    """How many questions had the same scores and the same length in all answers of the trials."""
    seen: dict[str, set[str]] = {}
    for line in (RAW / "i1-aa-trials.jsonl").read_text("utf-8").splitlines():
        for arm in json.loads(line)["run"]["arms"].values():
            for answer in arm["answers"]:
                found = json.dumps([answer["results"], answer["output_tokens"]], sort_keys=True)
                seen.setdefault(answer["case_id"], set()).add(found)
    return sum(len(found) == 1 for found in seen.values()), len(seen)


def _values(policy: PolicyContent) -> str:
    """The values of a policy as the report lists them."""
    assert policy.cost is not None  # noqa: S101 - both policies have these rules
    assert policy.latency is not None  # noqa: S101
    quality = {rule.metric: rule for rule in policy.quality}["groundedness_lexical"]
    return (
        f"{policy.min_repeats} repeats; {policy.min_cases} cases; "
        f"{policy.interval_level * 100:.0f} %; {policy.resamples:,} resamples; "
        f"tolerance {quality.max_regression:.2f}; minimum {quality.min_value:.2f}; "
        f"P95 at most {policy.latency.max_p95_ratio} times and {policy.latency.max_p95_ms:,.0f} ms;"
        f" {policy.cost.max_per_request} USD; {policy.max_failure_rate * 100:.0f} % failures"
    )


def sentences(facts: dict[str, Any]) -> Iterator[tuple[str, str]]:
    derived, recorded = facts["derived"], facts["recorded"]
    one, two = (load_policy(POLICIES / f"sample-rag-{n}.json").content for n in (1, 2))
    old, new = (f"{policy.quality[0].max_regression:.2f}" for policy in (one, two))
    for name, code in EXIT_CODES.items():
        yield GATE, f"| {code} | `{name}` |"
    codes = [EXIT_CODES[name] for name in ("pass", "regression", "invalid", "inconclusive")]
    yield (
        "README.md",
        "exit code {} (pass), {} (regression), {} (invalid) or {} (inconclusive)".format(*codes),
    )
    yield (
        PLAN,
        "Exit codes: {} pass, {} policy regression, {} invalid or incomplete, {} "
        "inconclusive.".format(*codes),
    )
    yield ADR, "Exit codes {}, {}, {}, {} (D18)".format(*codes)
    yield GATE, f"Version 1 has a tolerance of {old} and decided test 1; version 2 has {new}"
    yield ADR, f"the quality tolerance is {new} instead of {old}"
    yield PLAN, f"The quality tolerance changes from {old} to {new}"
    yield REPORT, _values(one)
    adr = recorded["adr"]
    yield ADR, f"- Status: {adr['status']}"
    yield "docs/ADR/README.md", adr["index"]
    if not derived:
        return
    bound = derived["aa"]["bounds"][1]
    yield REPORT, f"upper bound {bound:.3f}"
    same, better, worse = _by_case("i2-degraded")
    cases = same + better + worse
    yield (
        RESULTS,
        f"was the same for {same} of the {cases} cases, better for {better} and worse for {worse}",
    )
    single, cases = _single_results()
    yield (
        RESULTS,
        f"{single} of the {cases} cases had the same scores and the same length in all 180 answers",
    )
    second = derived["checks"]["i3-within-policy"]
    failed, answers = second["failed"]["candidate"], second["answers"]["candidate"]
    yield RESULTS, f"That is {failed} failed answers of {answers}, below the limit"
    yield RESULTS, f"Kind: `{second['evidence_kind']}`."
    losses = {rule["rule"]: rule["value"] for rule in derived["checks"]["i2-degraded"]["rules"]}
    ground = -losses["quality:groundedness_lexical:regression"]
    support = -losses["quality:citation_support:regression"]
    yield (
        "docs/phase-6/audit-triage.md",
        f"cost only {ground:.3f} (groundedness) and {support:.3f} (citation support)",
    )
    proof = json.loads((ROOT / EVIDENCE / "outputs" / "proof-release.json").read_text("utf-8"))
    hits = proof["scenarios"]["privacy, capture off and on"]["hits"]
    any_hit = any(count for counts in hits.values() for count in counts.values())
    yield (
        REPORT,
        f"{NUMBERS[len(hits)]} channels, capture off and on: {'a' if any_hit else 'no'} hit",
    )


# ----- 2. patterns


_WORDS: Final = {
    "pass": "pass",
    "policy regression": "regression",
    "regression": "regression",
    "invalid": "invalid",
    "inconclusive": "inconclusive",
}
_CODE: Final = [
    r"(?<![\d.,-])(?P<code>\d{1,2}) \(?`?(?P<word>policy regression|regression|pass|invalid"
    r"|inconclusive)\b`?(?! (?:rule|test|run|decision|check)s)",
    r"\b(?P<word>policy regression|regression|pass|invalid|inconclusive)`?\*{0,2},? \(?exit code "
    r"(?P<code>\d+)",
    r"exit code (?P<code>\d+)[^|\n;.,]{0,12}?\b(?P<word>pass|regression|invalid|inconclusive)\b",
]
_ABOUT_A_COUNT: Final = re.compile(
    r"kill proof|mutation|mutant|\bchanges?\b[^|\n]{0,60}caught|false statement|noticed", re.I
)
_JUDGE: Final = [
    r"\bjudge (?:is|was|has been|became|status(?: is)?:?) (?:now )?(?:TRUSTED|trusted|validated)\b",
    r"\blabels?\b[^.|\n]{0,25} (?:is|are|was|were) (?:all )?(?:made|written|checked|validated)"
    r" by (?!an? AI\b|the builder|an AI)",
    r"(?i)\bhuman[- ](?:validated|labelled|made)\b",
    r"\bq21 to q40\b[^.|\n]{0,60}\b(?:is|are|were|was) (?:now )?(?:reviewed|approved|validated)\b"
    r"(?! by nobody)",
]
_NOT: Final = re.compile(r"\b(?:not|nothing|never|no|nobody|only|until|unless|without)\b", re.I)


def _patterns(path: str, text: str, recorded: dict[str, Any]) -> Iterator[str]:
    for pattern in _CODE:
        for match in re.finditer(pattern, text):
            code, name = int(match["code"]), _WORDS[match["word"]]
            if EXIT_CODES[name] != code:  # type: ignore[index]
                yield f"{path}: {match[0]!r}: {name} has the exit code {EXIT_CODES[name]}"  # type: ignore[index]
    for line in text.splitlines():
        if _ABOUT_A_COUNT.search(line):
            for told, whole in re.findall(r"(?<![\d,.])(\d+ of (\d+))(?![\d,.]*\d)", line):
                if int(told.split()[0]) <= int(whole) and told not in recorded["counts"]:
                    yield f"{path}: {told}: no such count of caught changes is recorded"
        runs = re.findall(r"\b\d{11}\b", line)
        states = set(re.findall(r"\b(green|red|cancelled)\b", line))
        if len(runs) == 1 and states and runs[0] in recorded["ci_runs"]:
            known = recorded["ci_runs"][runs[0]]["result"]
            if known not in states or ("|" in line and states - {known, "cancelled"}):
                yield f"{path}: CI run {runs[0]} was {known}, not {', '.join(sorted(states))}"
        for commit, run in re.findall(r"`([0-9a-f]{7})` \(run (\d{11})\b", line):
            if run in recorded["ci_runs"] and recorded["ci_runs"][run]["commit"] != commit:
                yield f"{path}: CI run {run} does not belong to {commit}"
        for commit in re.findall(r"`([0-9a-f]{7})`", line):
            if commit not in recorded["commits"] and not commit.isdigit():
                yield f"{path}: {commit} is not a recorded commit"
        if re.search(r"ADR-0022", line):
            for told in re.findall(r"ADR-0022[^|;\n]{0,60}?\b(?:is|as) (\w+ed)\b", line):
                if told.lower() != "accepted":
                    yield f"{path}: ADR-0022 is accepted, not {told}"
        if "P6-" in line or "Phase 6" in line or "phase-6" in path:
            yield from _closed(path, line, recorded)
    for pattern in _JUDGE:
        for match in re.finditer(pattern, text):
            begin = max(text.rfind(mark, 0, match.start()) for mark in (". ", "\n", "| ", ": "))
            if not _NOT.search(text[begin + 1 : match.end()]):
                yield f"{path}: {match[0]!r}: the judge is ADVISORY, its labels are an AI's"


def gate_map(recorded: dict[str, Any]) -> dict[str, str]:
    """The state of each gate. The owner's record is the only source (P6-D40)."""
    return dict(recorded["owner_gate_decisions"]["gates"])


_TOLD: Final = re.compile(
    r"(?i)\b((?:P\d+|6A)-\d+)\b[^|.\n]{0,40}?\b(?:is|are|was|were)\b( (?:not|never|still))?"
    r" (closed|open)\b"
)


def told_states(path: str, line: str, states: dict[str, str]) -> Iterator[str]:
    """ "6A-1 is closed" against the owner's record, for the checks of the later phases."""
    for match in _TOLD.finditer(line):
        state = states.get(match[1].upper())
        denied = re.search(r"(?i)\b(?:no|not|none|never|nobody)\b", match[0]) is not None
        if state is not None and state.startswith("closed") == (
            (match[3].lower() == "closed") == denied
        ):
            yield f"{path}: {match[0]!r}: {match[1]} is {state}"


def _closed(path: str, line: str, recorded: dict[str, Any]) -> Iterator[str]:
    """How many gates are closed. An ADR and a plan may tell of another phase in another line."""
    closed = sum(state.startswith("closed") for state in gate_map(recorded).values())
    pattern = r"(?i)\b(\d+|no|one|all|every) gates? (?:is|are|was|were) closed\b"
    for told in re.findall(pattern, line):
        if told.lower() not in (str(closed), "no" if closed == 0 else ""):
            yield f"{path}: says that {told} gates are closed; {closed} are"


_MET: Final = re.compile(r"\b(P6-\d+)(?: \w+)? is (not met|met|ready|limited|closed|open)\b")


def _met(path: str, text: str, recorded: dict[str, Any]) -> Iterator[str]:
    """The state of a gate in a sentence. Results of a test keep what that test said."""
    for gate, told in _MET.findall(text):
        known = {recorded["gate_states"][gate].split(":")[0], gate_map(recorded)[gate]}
        known |= {state for name, state in recorded["said"].get(path, []) if name == gate}
        if told not in known:
            yield f"{path}: {gate} is {', '.join(sorted(known))}, not {told}"


def _bounds(path: str, text: str, derived: dict[str, Any]) -> Iterator[str]:
    """Every upper bound of an A/A test, also where the right one is written a second time."""
    if not derived:
        return
    known = {f"{one['aa']['bounds'][1]:.3f}" for one in (derived, derived.get("v2")) if one}
    for told in re.findall(r"\bupper bound (\d\.\d+)", text):
        if told not in known:
            yield f"{path}: upper bound {told}: the trials give {', '.join(sorted(known))}"


# ----- 3. tables


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]


def _tables(read: Read, recorded: dict[str, Any]) -> Iterator[str]:
    """The gate matrices of the report: for each heading, each gate has the recorded words."""
    heading, seen = "", Counter[str]()
    for line in read(REPORT).replace("**", "").splitlines():
        if line.startswith("## "):
            heading = line[3:]
        cells = _cells(line) if line.startswith("| P6-") else []
        known = recorded["matrices"].get(heading)
        if len(cells) >= 3 and re.match(r"P6-\d+\b", cells[0]) and known is not None:
            gate = cells[0].split()[0]
            seen[heading] += 1
            if known.get(gate) != cells[1]:
                yield f"{REPORT}: {heading}: {gate} is {known.get(gate)!r}, not {cells[1]!r}"
    for name, known in recorded["matrices"].items():
        if seen[name] != len(known):
            yield f"{REPORT}: {name}: {seen[name]} rows, {len(known)} are recorded"


def _matrix(read: Read, recorded: dict[str, Any]) -> Iterator[str]:
    """Which rows of the traceability matrix are not finished, and how many there are."""
    states = {
        cells[0]: cells[8]
        for line in read(RTM).splitlines()
        if line.startswith("|") and not line.startswith("|---")
        for cells in [_cells(line)]
        if len(cells) == 10 and cells[0] != "Id"
    }
    known = recorded["rtm"]
    if len(states) != known["rows"]:
        yield f"{RTM}: {len(states)} rows, {known['rows']} are recorded"
    built = sum(state == "built" for state in states.values())
    if built != known["built"]:
        yield f"{RTM}: {built} rows are built, {known['built']} are recorded"
    for name in ("open", "planned"):
        there = sorted(row for row, state in states.items() if state == name)
        if there != sorted(known[name]):
            changed = sorted(set(there) ^ set(known[name]))
            yield f"{RTM}: not the recorded rows are {name}: {', '.join(changed)}"
    for path in (REPORT, STATUS, "docs/phase-6/PROGRESS.md"):
        for told in re.findall(r"RTM[^|\n]{0,60}? has (\d+) rows", read(path)):
            if int(told) not in (len(states), known["rows_first_report"]):
                yield f"{path}: the RTM has {len(states)} rows, not {told}"


def _manifest(read: Read, recorded: dict[str, Any]) -> Iterator[str]:
    """Every file: its hash, and the kind and the commit that the file itself names (F6)."""
    folder = ROOT / EVIDENCE
    named = set()
    for line in read(MANIFEST).splitlines():
        cells = _cells(line) if line.startswith("| [") else []
        match = re.match(r"\[([^\]]+)\]\(([^)]+)\)", cells[0]) if len(cells) == 5 else None
        if match is None:
            continue
        name, path = match[2], folder / match[2]
        named.add(name)
        if match[1] != name:
            yield f"{MANIFEST}: {match[1]} links to {name}"
        if not path.is_file():
            yield f"{MANIFEST}: {name} is not there"
            continue
        if file_hash(path) != cells[2].strip("`"):
            yield f"{MANIFEST}: {name} has another SHA-256"
        kind, commit = _own(path)
        if kind is not None and not cells[1].startswith(kind):
            yield f"{MANIFEST}: {name} says that its kind is {kind}, not {cells[1]}"
        if commit is not None and cells[4].strip("`") != commit:
            yield f"{MANIFEST}: {name} says that it was made at {commit}, not {cells[4]}"
    raw = {
        path.relative_to(folder).as_posix()
        for part in ("outputs", "release", "release-v2")
        for path in (folder / part).rglob("*")
        if path.is_file()
    }
    for name in sorted(raw - named):
        yield f"{MANIFEST}: {name} is not listed"


def _registry(read: Read) -> Iterator[str]:
    """The listing of the registry of the last measurement (P6-D30): its digest fits it and is the
    one that the report states, and the releases and runs of the saved runs beside it are in it."""
    path = ROOT / LISTING
    if not path.exists():
        return
    listing = json.loads(read(LISTING))
    now = integrity.digest(listing)
    if listing.get("digest") != now:
        yield f"{LISTING}: the digest is {now}, not {listing.get('digest')}"
    if f"registry digest `{now}`" not in read(REPORT).replace("**", "").lower():
        yield f"{REPORT}: must say: Registry digest `{now}`"
    versions = {tuple(item) for item in listing["versions"]}
    runs = {tuple(item) for item in listing["runs"]}
    for folder in sorted(path.parent.glob("*/saved-run.json")):
        value = json.loads(folder.read_text("utf-8"))
        project = value["project_id"]
        for arm in value["arms"].values():
            for kind in ("release", "prompt", "model", "retrieval"):
                part = arm["used"][kind]
                if (
                    project,
                    kind,
                    part["name"],
                    part["version"],
                    part["content_sha256"],
                ) not in versions:
                    yield f"{LISTING}: {kind} {part['name']} of {folder.parent.name} is not in it"
        if (project, value["run_id"], value_hash(value)) not in runs:
            yield f"{LISTING}: the run of {folder.parent.name} is not in it"


def _own(path: Path) -> tuple[str | None, str | None]:
    """What an artifact says about itself. The files of a run of decisions name no commit; the
    sessions of the measurement beside them do."""
    if path.suffix not in (".json", ".jsonl"):
        return None, None
    value = json.loads(path.read_text("utf-8").splitlines()[0]) if path.suffix == ".jsonl" else {}
    if path.suffix == ".json":
        value = json.loads(path.read_text("utf-8"))
    if not isinstance(value, dict):
        return None, None
    kind = value.get("evidence_kind")
    commit = value.get("commit")
    if commit is None:
        for folder in path.parents:
            if (folder / "sessions.jsonl").exists():
                lines = (folder / "sessions.jsonl").read_text("utf-8").splitlines()
                commit = json.loads(lines[-1])["commit"]
                break
    if not isinstance(commit, str):
        return kind, None
    match = re.match(r"([0-9a-f]{7})[0-9a-f]*(.*)", commit)
    return kind, commit if match is None else match[1] + match[2]


def mistakes(read: Read, facts: dict[str, Any], documents: tuple[str, ...]) -> Iterator[str]:
    recorded = facts["recorded"]
    for path, wanted in sentences(facts):
        if wanted not in read(path).replace("**", ""):
            yield f"{path}: must say: {wanted}"
    for path, wanted in recorded["must_say"]:
        if wanted not in read(path).replace("**", ""):
            yield f"{path}: must say: {wanted}"
    for path, sha256 in recorded["locked"].items():
        if text_hash_of(read, path) != sha256:
            yield f"{path}: must never change, and did"
    for path in documents:
        if not (ROOT / path).exists():
            continue
        text = read(path).replace("**", "")
        for quotation in recorded["quotations"].get(path, []):
            text = text.replace(quotation, "")
        yield from _patterns(path, text, recorded)
        yield from _met(path, text, recorded)
        yield from _bounds(path, text, facts["derived"])
    yield from _tables(read, recorded)
    yield from _matrix(read, recorded)
    yield from _manifest(read, recorded)
    yield from _registry(read)


def text_hash_of(read: Read, path: str) -> str:
    return hashlib.sha256(read(path).replace("\r\n", "\n").encode("utf-8")).hexdigest()
