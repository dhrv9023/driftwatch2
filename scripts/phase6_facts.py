"""The facts of Phase 6 and the comparison of its documents with them (AR-8, AR-16).

    uv run --locked python scripts/phase6_facts.py --write    # facts.json again, then the check
    uv run --locked python scripts/phase6_facts.py --tables   # the tables of results.md

``derived`` in docs/evidence/phase-6/facts.json is computed from the saved answers of the
measurements: every trial and every check is decided again by the real engine. The check does the
same, so neither the file nor a table can drift. ``recorded`` holds what no file can give again:
test runs, CI runs and the gate states, each with its source.

``mistakes`` is part of ``poe check-docs``. It runs no test and no model. It knows figures of the
forms below and in phase6_statements.py only; a wrong sentence of another form is not noticed.
"""

import json
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterator
from functools import cache
from pathlib import Path
from typing import Any, Final

import phase6_statements
from driftwatch_evaluations.files import read_text, write_text
from driftwatch_evaluations.release.bootstrap import rate_bounds
from driftwatch_evaluations.release.decision import REASONS, decide
from driftwatch_evaluations.release.policy import load_policy
from driftwatch_evaluations.release.report import json_text
from driftwatch_evaluations.release.verify import Checked

ROOT: Final = Path(__file__).resolve().parents[1]
RAW: Final = ROOT / "docs" / "evidence" / "phase-6" / "release"
POLICY: Final = ROOT / "release" / "policies" / "sample-rag-1.json"
RAW_2: Final = ROOT / "docs" / "evidence" / "phase-6" / "release-v2"
POLICY_2: Final = ROOT / "release" / "policies" / "sample-rag-2.json"
RESULTS_2: Final = "docs/evidence/phase-6/results-v2.md"
FACTS: Final = "docs/evidence/phase-6/facts.json"
RESULTS: Final = "docs/evidence/phase-6/results.md"
REPORT: Final = "docs/evidence/phase-6/completion-report.md"
STATUS: Final = "docs/PROJECT_STATUS.md"
DOCUMENTS: Final = (
    "README.md",
    "CONTRIBUTING.md",
    STATUS,
    "docs/ADR/0022-phase-6-decisions.md",
    "docs/phase-6/PLAN.md",
    "docs/phase-6/PROGRESS.md",
    "docs/phase-6/RTM.md",
    "docs/phase-6/audit-triage.md",
    "docs/phase-6/release-gate.md",
    RESULTS,
    RESULTS_2,
    REPORT,
    "docs/evidence/phase-6/self-review.md",
    "docs/evidence/phase-6/self-review-fix-close.md",
)
LATER: Final = (RESULTS_2, "docs/evidence/phase-6/self-review-fix-close.md")  # Not yet there.
TOLERATED: Final = 0.10  # PREREGISTRATION section 4.
TRIALS: Final = 30
CHECKS: Final = ("i2-degraded", "i3-within-policy")

Read = Callable[[str], str]


# ----- what the raw files give


def _outcome_of_trial(artifact: dict[str, Any]) -> str:
    """The third arm is missing on purpose, so the rules are read and not the outcome."""
    verdicts = {rule["verdict"] for rule in artifact["rules"]}
    codes = {reason["code"] for reason in artifact["reasons"]}
    if any(REASONS[code] == "invalid" for code in codes):
        return "invalid"
    if "fail" in verdicts or "question_always_fails" in codes:
        return "false fail"
    return "inconclusive" if verdicts != {"pass"} else "pass"


def _rule(item: dict[str, Any]) -> dict[str, Any]:
    return {key: item[key] for key in ("rule", "threshold", "value", "interval", "verdict")}


def _trials(file: Path, policy_file: Path, checked: Checked | None) -> dict[str, Any]:
    policy = load_policy(policy_file)
    lines = file.read_text("utf-8").splitlines()
    attempts = [json.loads(line) for line in lines]
    counted: Counter[str] = Counter()
    rules: dict[str, Counter[str]] = {}
    for one in attempts:
        if one["invalid"]:
            continue
        artifact = decide(one["run"], policy, None, checked).artifact
        counted[_outcome_of_trial(artifact)] += 1
        for item in artifact["rules"]:
            rules.setdefault(item["rule"], Counter())[item["verdict"]] += 1
    trials, failed = sum(counted.values()), counted["false fail"]
    lower, upper = rate_bounds(failed, trials, 0.95)
    result = (
        "PASS"
        if upper <= TOLERATED and trials >= TRIALS
        else "FAIL"
        if lower > TOLERATED
        else "INCONCLUSIVE"
    )
    return {
        "attempts": len(attempts),
        "invalid_runs": [
            [a["trial"], a["attempt"], a["invalid"]] for a in attempts if a["invalid"]
        ],
        "trials": trials,
        "outcomes": {
            name: counted[name] for name in ("pass", "inconclusive", "false fail", "invalid")
        },
        "bounds": [round(lower, 4), round(upper, 4)],
        "tolerated": TOLERATED,
        "result": result,
        "rules": {name: dict(sorted(found.items())) for name, found in sorted(rules.items())},
    }


def _verified(kept: dict[str, Any]) -> Checked | None:
    """What was found out about the run when it was decided, as the decision holds it."""
    if "verified" not in kept:
        return None
    told = kept["verified"]
    return Checked(told["origin"], tuple((one["code"], one["where"]) for one in told["findings"]))


def _check(folder: Path, policy_file: Path) -> dict[str, Any]:
    kept = json.loads((folder / "decision.json").read_text("utf-8"))
    told = json.loads((folder / "conditions.json").read_text("utf-8"))
    run = json.loads((folder / "saved-run.json").read_text("utf-8"))
    artifact = decide(run, load_policy(policy_file), None, _verified(kept)).artifact
    # The stored decision knows the record of the judge, which changes its id and that part only.
    same = json_text(artifact | {k: kept[k] for k in ("judge", "decision_id")}) == json_text(kept)
    found: dict[str, Any] = {
        "invalid_run": told["invalid"],
        "outcome": kept["outcome"],
        "exit_code": told["exit_code"],
        "decided_again_the_same": same,
        "reasons": [[reason["code"], reason["where"]] for reason in kept["reasons"]],
        "evidence_kind": kept["evidence_kind"],
        "aa": kept["aa"]["status"],
        "rules": [_rule(item) for item in kept["rules"]],
        "failed": {name: arm["failed"] for name, arm in kept["arms"].items()},
        "answers": {name: arm["answers"] for name, arm in kept["arms"].items()},
        "p95_ms": {name: arm["p95_ms"] for name, arm in kept["arms"].items()},
        "drafts": [kept["dataset"]["unreviewed_draft_cases"], kept["dataset"]["cases"]],
    }
    if "always_failing" in kept:
        found["always_failing"] = kept["always_failing"]
    return found


def _again(file: Path) -> dict[str, Any]:
    found = json.loads(file.read_text("utf-8"))
    names = ("decision.json", "decision.md")
    repeats = [(told, repeat) for told in found.values() for repeat in told["repeats"]]
    same = sum(all(told[name] == repeat[name] for name in names) for told, repeat in repeats)
    return {"decisions": len(found), "repeats": len(repeats), "identical": same}


@cache
def derived() -> dict[str, Any]:
    """Empty until the measurements have been made."""
    if not (RAW / "i4-repeated-decisions.json").exists():
        return {}
    found = _measured(RAW, "i1", "i4", POLICY, None)
    if (RAW_2 / "m4-repeated-decisions.json").exists():
        # The runner made the trials. They are no whole checks, so no decision holds a finding.
        found["v2"] = _measured(RAW_2, "m1", "m4", POLICY_2, Checked("runner"))
        found["v2"]["post_hoc"] = _post_hoc()
    return found


def _measured(
    raw: Path, trials: str, again: str, policy: Path, checked: Checked | None
) -> dict[str, Any]:
    folders = sorted(path.parent for path in raw.glob("*/conditions.json"))
    return {
        "aa": _trials(raw / f"{trials}-aa-trials.jsonl", policy, checked),
        "checks": {folder.name: _check(folder, policy) for folder in folders},
        "again": _again(raw / f"{again}-repeated-decisions.json"),
    }


def _post_hoc() -> dict[str, Any]:
    """The saved runs of test 1 under the policy of version 2: a pure computation on old answers,
    not a pre-registered test, not evidence for any gate. The runs have format 1, so the engine
    gets them as test 1 did."""
    found = {}
    for name in CHECKS:
        run = json.loads((RAW / name / "saved-run.json").read_text("utf-8"))
        artifact = decide(run, load_policy(POLICY_2), None, None).artifact
        found[name] = {
            "outcome": artifact["outcome"],
            "exit_code": artifact["exit_code"],
            "aa": artifact["aa"]["status"],
            "reasons": [[reason["code"], reason["where"]] for reason in artifact["reasons"]],
            "rules": [_rule(item) for item in artifact["rules"]],
        }
    return found


# ----- the tables of results.md


def tables(facts: dict[str, Any]) -> list[str]:
    if not facts:
        return []
    aa, rows = facts["aa"], []
    lower, upper = aa["bounds"]
    rows.append(
        f"| {aa['trials']} | {aa['outcomes']['pass']} | {aa['outcomes']['inconclusive']} "
        f"| {aa['outcomes']['false fail']} | {aa['outcomes']['invalid']} "
        f"| {lower:.4f} to {upper:.4f} | {aa['tolerated']:.2f} | {aa['result']} |"
    )
    for name, found in aa["rules"].items():
        counts = " | ".join(str(found.get(key, 0)) for key in ("pass", "inconclusive", "fail"))
        rows.append(f"| `{name}` | {counts} |")
    for name, check in facts["checks"].items():
        failed = ", ".join(
            f"{check['failed'][arm]} of {check['answers'][arm]}"
            for arm in ("baseline", "candidate", "repeat")
        )
        rows.append(
            f"| {name} | {check['outcome']} | {check['exit_code']} | {check['aa']} | {failed} |"
        )
        for item in check["rules"]:
            interval = item["interval"]
            shown = f"{interval[0]:.4g} to {interval[1]:.4g}" if interval else "none"
            value = "none" if item["value"] is None else f"{item['value']:.4g}"
            rows.append(
                f"| {name} | `{item['rule']}` | {value} | {shown} | {item['threshold']} "
                f"| {item['verdict']} |"
            )
    for name, one in facts.get("post_hoc", {}).items():
        rows.append(
            f"| {name}, post-hoc | {one['outcome']} | {one['exit_code']} | {one['aa']} "
            f"| {'; '.join(' at '.join(filter(None, reason)) for reason in one['reasons'])} |"
        )
    again = facts["again"]
    rows.append(f"| {again['decisions']} | {again['repeats']} | {again['identical']} |")
    return rows


# ----- the comparison


def _numbers(path: str, text: str, recorded: dict[str, Any]) -> Iterator[str]:
    counts = {str(n) for run in recorded["tests"] for n in run["counts"].values()}
    pattern = (
        r"(?<![\d.,-])(\d[\d,]*) (?:(?:unit|contract|integration|and|tests?|in total) )*"
        r"(passed|failed|skipped)\b(?! calls| answers)"
    )
    for count, word in re.findall(pattern, text):
        if len(count) < 11 and count.replace(",", "") not in counts:
            yield f"{path}: {count} {word}: no such test run is recorded"
    runs = recorded["ci_runs"]
    for line in text.splitlines():
        commits = set(re.findall(r"`([0-9a-f]{7})`", line))
        for run in re.findall(r"\b\d{11}\b", line):
            if run not in runs:
                yield f"{path}: CI run {run} is not recorded"
            elif commits and runs[run]["commit"] not in commits:
                yield f"{path}: CI run {run} belongs to {runs[run]['commit']}"
    for pattern, value in recorded["figures"].items():
        for told in re.findall(pattern, text):
            if told.replace(",", "") != str(value):
                yield f"{path}: says {told} where the facts say {value} ({pattern})"


_SAID: Final = re.compile(
    r"((?:P6-\d+(?:, and |, | and | to )?)+)(?:(?!fail)[^.;|\n]){0,40}?"  # "Fails closed".
    r"\b(closed as limited|closed|open)\b",
    re.I,
)


def _gates(path: str, text: str, recorded: dict[str, Any]) -> Iterator[str]:
    """Only the owner closes a gate. A document may say of one only what the owner decided."""
    gates = phase6_statements.gate_map(recorded)
    for names, state in _SAID.findall(text):
        for one, two in re.findall(r"P6-(\d+)(?: to P6-(\d+))?", names):
            for number in range(int(one), int(two or one) + 1):
                if gates.get(f"P6-{number}") != state.lower():
                    known = gates.get(f"P6-{number}")
                    yield f"{path}: P6-{number} is {known}, not {state}"
    if "open" in gates.values() and re.search(
        r"Phase 6[^.|\n]{0,60}\b(is|was|are) (closed|complete|accepted)\b", text
    ):
        yield f"{path}: says that Phase 6 is closed"


def _judge(path: str, text: str) -> Iterator[str]:
    for word in re.findall(
        r"(?i:trusted judge|judge is trusted|judge (?:gates|decides) (?:the|a) release"
        r"|human[- ]validated)",
        text,
    ):
        yield f"{path}: says {word!r}; the judge is ADVISORY and gates nothing"


def _results(read: Read, facts: dict[str, Any]) -> Iterator[str]:
    """Each row of the facts is in the results, and the sentences agree with them."""
    if not facts:
        return
    for path, part in ((RESULTS, facts), (RESULTS_2, facts.get("v2", {}))):
        lines = read(path).splitlines() if part else []
        for row in tables(part):
            if row not in lines:
                yield f"{path}: this row of the facts is missing: {row}"
    aa = facts["aa"]
    for path in (RESULTS, REPORT, STATUS):
        text = read(path).replace("**", "")
        for told in re.findall(r"A/A (?:test|criterion)[^.|\n]{0,40}?: (PASS|FAIL|INCON\w+)", text):
            if told != aa["result"]:
                yield f"{path}: the A/A test is {aa['result']}, not {told}"
        for failed, trials in re.findall(r"(\d+) false fails? in (\d+) trials", text):
            if (int(failed), int(trials)) != (aa["outcomes"]["false fail"], aa["trials"]):
                yield f"{path}: {failed} false fails in {trials} trials is not the result"
        for name, outcome in re.findall(
            r"(degraded|reworded) prompt[^.|\n]{0,60}?: (pass|regression|invalid|inconclusive)\b",
            text,
        ):
            key = CHECKS[0] if name == "degraded" else CHECKS[1]
            known = [c["outcome"] for n, c in facts["checks"].items() if n.startswith(key)]
            if outcome not in known:
                yield f"{path}: the {name} prompt gave {known}, not {outcome}"
        for same, repeats in re.findall(r"(\d+) of (\d+) repeated decisions", text):
            if (int(same), int(repeats)) != (
                facts["again"]["identical"],
                facts["again"]["repeats"],
            ):
                yield f"{path}: {same} of {repeats} repeated decisions is not the result"


def mistakes(read: Read) -> Iterator[str]:
    facts: dict[str, Any] = json.loads(read(FACTS))
    if facts["derived"] != json.loads(json.dumps(derived())):
        yield f"{FACTS}: the derived part is not what the raw files give"
        return
    for path in DOCUMENTS:
        if not (ROOT / path).exists():
            if facts["derived"] and (path not in LATER or "v2" in facts["derived"]):
                yield f"{path} is missing"
            continue
        text = read(path).replace("**", "")
        for quotation in facts["recorded"]["quotations"].get(path, []):
            if quotation not in text:
                yield f"{path}: a recorded quotation is gone: {quotation[:60]}"
            text = text.replace(quotation, "")
        if path not in ("README.md", "CONTRIBUTING.md", STATUS):  # Phase 5 checks those figures.
            yield from _numbers(path, text, facts["recorded"])
        yield from _gates(path, text, facts["recorded"])
        yield from _judge(path, text)
    yield from _results(read, facts["derived"])
    yield from phase6_statements.mistakes(read, facts, DOCUMENTS)


def main() -> int:
    path = ROOT / FACTS
    if sys.argv[1:] == ["--tables"]:
        print(*tables(derived()), "", *tables(derived().get("v2", {})), sep="\n")
        return 0
    if sys.argv[1:] == ["--write"]:
        recorded = json.loads(read_text(path))["recorded"]
        facts = {"derived": derived(), "recorded": recorded}
        write_text(path, json.dumps(facts, indent=1, ensure_ascii=False) + "\n")
    found = list(mistakes(lambda name: read_text(ROOT / name)))
    print(*found, f"{len(found)} mistakes", sep="\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
