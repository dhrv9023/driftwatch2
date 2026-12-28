"""The decision of the release gate (gates P6-4, P6-5, P6-8, P6-9, P6-11, P6-13).

``decide`` is a function of the saved run, the policy and the judge's validation record. It reads
no clock, no file and no database, so the same inputs give the same bytes. It fails closed: what
is missing, broken or not known makes the decision ``invalid``, never ``pass``.
"""

import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final, Literal

from driftwatch_evaluations import judge as judging
from driftwatch_evaluations.files import value_hash
from driftwatch_evaluations.release.bootstrap import percentile
from driftwatch_evaluations.release.policy import Policy
from driftwatch_evaluations.release.rules import P95, Comparison, Judged, tidy
from driftwatch_evaluations.release.saved import (
    ARMS,
    Arm,
    SavedRun,
    answers_hash,
    parse_run,
    run_hash,
)
from driftwatch_evaluations.release.verify import Checked

FORMAT: Final = "driftwatch-decision/2"
FORMAT_1: Final = "driftwatch-decision/1"  # The two decisions of test 1.
_NAMESPACE: Final = uuid.UUID("6f0f3a52-5d0c-5f5e-9d0e-0d1f7a6b0006")

Outcome = Literal["pass", "regression", "invalid", "inconclusive"]
Check = Literal["PASS", "FAIL", "NOT_RUN", "INVALID"]
EXIT_CODES: Final[dict[Outcome, int]] = {
    "pass": 0,
    "regression": 10,
    "invalid": 11,
    "inconclusive": 12,
}
# In the order in which they are listed; the first that is there decides the outcome (P6-D13).
MIN_ALWAYS: Final = 2  # Repeats from which on "always" means something (O2).
REASONS: Final[dict[str, Outcome]] = {
    "run_corrupt": "invalid",
    "run_incomplete": "invalid",
    "unknown_baseline": "invalid",
    "unknown_candidate": "invalid",
    "release_not_registered": "invalid",
    "release_content_mismatch": "invalid",
    "dataset_mismatch": "invalid",
    "evaluator_mismatch": "invalid",
    "evidence_kind_mismatch": "invalid",
    "pairing_broken": "invalid",
    "metadata_mismatch": "invalid",
    "metadata_unverified": "invalid",
    "insufficient_repeats": "invalid",
    "failure_rate_exceeded": "invalid",
    "insufficient_sample": "invalid",
    "metric_missing": "invalid",
    "cost_unknown": "invalid",
    "latency_unknown": "invalid",
    "judge_not_validated": "invalid",
    "aa_failed": "inconclusive",
    "aa_not_run": "inconclusive",
    "question_always_fails": "regression",
    "quality_regression": "regression",
    "quality_below_minimum": "regression",
    "cost_above_limit": "regression",
    "latency_regression": "regression",
    "latency_above_limit": "regression",
    "interval_too_wide": "inconclusive",
    "within_policy": "pass",
}


@dataclass(frozen=True, slots=True)
class JudgeRecord:
    """The validation record as it is now: read again for every decision (condition C1)."""

    status: str
    labelled_by: str | None
    binding: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Decision:
    artifact: dict[str, Any]

    @property
    def outcome(self) -> Outcome:
        found: Outcome = self.artifact["outcome"]
        return found

    @property
    def exit_code(self) -> int:
        return EXIT_CODES[self.outcome]


def judge_state(run: SavedRun, record: JudgeRecord | None) -> dict[str, Any]:
    """Whether results of the judge may gate: only TRUSTED, labelled by a person, same judge."""
    used = run.judge.get("binding")
    matches = record is not None and isinstance(used, dict) and record.binding == used
    gates = (
        run.judge.get("state") == "on"
        and matches
        and record is not None
        and record.status == "TRUSTED"
        and record.labelled_by == "human"
    )
    return {
        "used": run.judge.get("state") == "on",
        "record": None if record is None else record.status,
        "labelled_by": None if record is None else record.labelled_by,
        "matches": matches,
        "status": "TRUSTED" if gates else "ADVISORY",
    }


def decide(
    value: dict[str, Any], policy: Policy, record: JudgeRecord | None, checked: Checked | None
) -> Decision:
    """``value`` is the saved run as plain JSON. Raises BadRun if it is no saved run at all.

    ``checked`` is what ``verify`` found out about the run. None only makes a decision of format 1
    again, as the committed ones of test 1 are; the command never does that.
    """
    run = parse_run(value)
    if checked is None and run.whole:
        raise ValueError("a run of format 2 is verified before it is decided")
    judge = judge_state(run, record)
    run_sha256 = value_hash(value)
    found = _Reasons()
    _structure(value, run, found)
    whole = not found.codes
    for code, where in () if checked is None else checked.findings:
        found.add(code, where)
    _conditions(run, policy, judge, found)
    always = _always_failing(run, policy) if whole else None
    if always is not None and policy.content.block_always_failing:
        for case_id in always["blocking"]:
            found.add("question_always_fails", case_id)

    cases = run.dataset.cases
    rules: list[Judged] = []
    repeated: list[Judged] = []
    shown: list[dict[str, Any]] = []
    status: Check = "NOT_RUN"
    if whole:
        baseline = run.arms["baseline"]
        against = Comparison(policy.content, "candidate", baseline, run.arms["candidate"], cases)
        rules = against.judged()
        gated = {rule.metric for rule in policy.content.quality}
        shown = [
            against.shown(e.name) | {"advisory": e.advisory or e.name == judging.EVALUATOR}
            for e in run.evaluators
            if e.name not in gated
        ]
        if "repeat" in run.arms:
            itself = Comparison(policy.content, "aa", baseline, run.arms["repeat"], cases)
            repeated = itself.judged()
            status = _repeat_status(repeated)
    for item in rules:
        if item.reason is not None:
            found.add(item.reason, item.rule)
    for item in repeated:
        if item.verdict == "not_evaluated" and item.reason is not None:
            found.add(item.reason, f"aa:{item.rule}")
        elif item.verdict == "fail":
            found.add("aa_failed", f"aa:{item.rule}")
    if status == "NOT_RUN":
        found.add("aa_not_run")
    outcome = found.outcome()
    if checked is not None and outcome == "invalid" and status != "NOT_RUN":
        status = "INVALID"  # Beside an invalid decision a PASS would prove nothing (P6-D34).
    about = [run.project_id, run_sha256, policy.sha256, judge]
    kind = run.kind
    if checked is not None:
        about.append(checked.as_dict())
        kind = "fixture" if checked.fixture_only else run.kind
    artifact: dict[str, Any] = {
        "format": FORMAT_1 if checked is None else FORMAT,
        "decision_id": str(uuid.uuid5(_NAMESPACE, value_hash(about))),
        "project_id": run.project_id,
        "outcome": outcome,
        "exit_code": EXIT_CODES[outcome],
        "reasons": found.listed(),
        "evidence_kind": kind,
        "asked": dict(run.asked),
        "same_release": run.asked.get("baseline") == run.asked.get("candidate"),
        "releases": {
            name: run.arms[name].used.as_dict()
            for name in ("baseline", "candidate")
            if name in run.arms
        },
        "run": {
            "run_id": run.run_id,
            "sha256": run_sha256,
            "state": run.state,
            "started_at": run.started_at,
            "finished_at": run.finished_at,
            "repeats": run.repeats,
            "order": list(run.order),
            "runtime": run.runtime.as_dict(),
        },
        "dataset": {
            "id": run.dataset.id,
            "version": run.dataset.version,
            "sha256": run.dataset.sha256,
            "chunking_id": run.dataset.chunking_id,
            "cases": len(cases),
            "unreviewed_draft_cases": len(run.dataset.drafts),
        },
        "evaluators": [item.as_dict() for item in run.evaluators],
        "policy": policy.content.as_dict() | {"sha256": policy.sha256},
        "aa": {
            "status": status,
            "repeats": run.repeats,
            "rules": [item.as_dict() for item in repeated],
        },
        "rules": [item.as_dict() for item in rules],
        "shown_only": shown,
        "judge": judge,
        "arms": {name: _about(run.arms[name]) for name in ARMS if name in run.arms},
    }
    if checked is not None:
        artifact["verified"] = checked.as_dict() | {
            "run_format": run.format,
            "hash_covers": "whole run" if run.whole else "answers only",
        }
    if policy.content.block_always_failing is not None:
        artifact["always_failing"] = always
    return Decision(artifact)


def _always_failing(run: SavedRun, policy: Policy) -> dict[str, Any]:
    """PREREGISTRATION-v2 section 3. The baseline is both of its arms.

    ``blocking``: every answer of the candidate failed and none of the baseline."""
    found: dict[str, Any] = {
        "blocks": policy.content.block_always_failing,
        "applies": run.repeats >= MIN_ALWAYS,
        "blocking": [],
        "pre_existing": [],
        "sometimes_in_baseline": [],
    }
    if not found["applies"]:
        return found
    failed: dict[str, list[bool]] = {}
    before: dict[str, list[bool]] = {}
    for name, arm in run.arms.items():
        side = failed if name == "candidate" else before
        for answer in arm.answers:
            side.setdefault(answer.case_id, []).append(answer.error is not None)
    for case_id in run.dataset.cases:
        if not all(failed[case_id]):
            continue
        if not any(before[case_id]):
            found["blocking"].append(case_id)
        elif all(before[case_id]):
            found["pre_existing"].append(case_id)
        else:
            found["sometimes_in_baseline"].append(case_id)
    return found


class _Reasons:
    def __init__(self) -> None:
        self.codes: list[tuple[str, str | None]] = []

    def add(self, code: str, where: str | None = None) -> None:
        if code not in REASONS:
            raise ValueError("unknown reason code")
        if (code, where) not in self.codes:
            self.codes.append((code, where))

    def listed(self) -> list[dict[str, Any]]:
        order = list(REASONS)
        found = sorted(self.codes, key=lambda item: (order.index(item[0]), item[1] or ""))
        return [{"code": code, "where": where} for code, where in found]

    def outcome(self) -> Outcome:
        """The first reason decides. Without any reason the candidate is within the policy."""
        if not self.codes:
            self.add("within_policy")
        return REASONS[self.listed()[0]["code"]]


def _structure(value: dict[str, Any], run: SavedRun, found: _Reasons) -> None:
    """What must hold before a figure can be computed at all."""
    if answers_hash(value["arms"]) != run.answers_sha256:
        found.add("run_corrupt")
    if run.whole and run_hash(value) != run.run_sha256:
        found.add("run_corrupt")
    for problem in run.problems:
        found.add(problem)
    if run.problems:
        return  # Found before the first question, so there is nothing to pair.
    if run.state != "completed" or not {"baseline", "candidate"} <= set(run.arms):
        found.add("run_incomplete")
        return
    cases = run.dataset.cases
    wanted = Counter((case, n) for case in cases for n in range(1, run.repeats + 1))
    if not cases or len(set(cases)) != len(cases):
        found.add("pairing_broken", "dataset")
    for name in ARMS:
        if name not in run.arms:
            continue
        arm = run.arms[name]
        if Counter((a.case_id, a.repeat) for a in arm.answers) != wanted or not arm.answers:
            found.add("pairing_broken", name)
    if "repeat" in run.arms and run.arms["repeat"].used != run.arms["baseline"].used:
        found.add("pairing_broken", "repeat")  # Not the baseline again.


def _conditions(run: SavedRun, policy: Policy, judge: dict[str, Any], found: _Reasons) -> None:
    if run.repeats < policy.content.min_repeats:
        found.add("insufficient_repeats")
    for name in ARMS:
        arm = run.arms.get(name)
        if arm is None:
            continue
        if not arm.used.verifiable:
            found.add("metadata_unverified", name)
        if run.whole:
            _in_use(arm, name, found)
        failed = sum(answer.error is not None for answer in arm.answers)
        if arm.answers and failed / len(arm.answers) > policy.content.max_failure_rate:
            found.add("failure_rate_exceeded", name)
    advisory = {e.name for e in run.evaluators if e.advisory} | {judging.EVALUATOR}
    for rule in policy.content.quality:
        if rule.metric in advisory and judge["status"] != "TRUSTED":
            found.add("judge_not_validated", rule.metric)


def _in_use(arm: Arm, name: str, found: _Reasons) -> None:
    """What really ran, before and after, against what is registered (P6-D35)."""
    seen = arm.in_use or []
    if len(seen) != 2:
        found.add("metadata_unverified", name)
    parts = (arm.used.prompt, arm.used.model, arm.used.retrieval)
    wanted = tuple(part.content_sha256 for part in parts)
    if any((one.prompt, one.model, one.retrieval) != wanted for one in seen):
        found.add("metadata_mismatch", name)


def _repeat_status(rules: Sequence[Judged]) -> Check:
    """PASS: no rule tells the baseline from itself. A rule without data proves nothing."""
    if any(item.verdict == "not_evaluated" for item in rules):
        return "NOT_RUN"
    return "FAIL" if any(item.verdict == "fail" for item in rules) else "PASS"


def _about(arm: Arm) -> dict[str, Any]:
    """Counts of one arm, and its failed answers. Unknown stays None, never 0."""
    done = [answer for answer in arm.answers if answer.error is None]
    times = sorted(a.latency_ms for a in done if a.latency_ms is not None)
    costs = [answer.cost for answer in arm.answers]
    known = [Decimal(cost.amount) for cost in costs if cost.amount is not None]
    return {
        "answers": len(arm.answers),
        "failed": len(arm.answers) - len(done),
        "p95_ms": tidy(percentile(times, P95)) if times else None,
        "input_tokens": _total([answer.input_tokens for answer in done]),
        "output_tokens": _total([answer.output_tokens for answer in done]),
        "cost": {
            "known_total": format(sum(known, Decimal(0)), "f") if known else None,
            "unknown_answers": len(costs) - len(known),
            "states": sorted({cost.state for cost in costs}),
            "bases": sorted({cost.basis for cost in costs}),
        },
        "failed_answers": [
            {"case_id": a.case_id, "repeat": a.repeat, "error": a.error}
            for a in arm.answers
            if a.error is not None
        ],
    }


def _total(counts: Sequence[int | None]) -> int | None:
    """One unknown count makes the total unknown."""
    known = [count for count in counts if count is not None]
    return sum(known) if known and len(known) == len(counts) else None
