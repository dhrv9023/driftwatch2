"""The rules of a policy applied to a pair of arms (gates P6-2, P6-3, P6-7; P6-D10 to P6-D17).

The same code judges the candidate and the A/A comparison. A rule answers ``pass``, ``fail`` or
``inconclusive``; if its data are missing or too few it is ``not_evaluated``, which makes the
decision invalid. Figures are rounded to nine places before they are compared, so that a value on
a threshold does not depend on the last bit of a float.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final, Literal

from driftwatch_evaluations.release.bootstrap import (
    Interval,
    mean_interval,
    paired_intervals,
    percentile,
)
from driftwatch_evaluations.release.policy import PolicyContent, QualityRule
from driftwatch_evaluations.release.saved import Answered, Arm

Verdict = Literal["pass", "fail", "inconclusive", "not_evaluated"]
CURRENCY: Final = "USD"
P95: Final = 0.95
WORST: Final = 10
_MILLION: Final = 1_000_000


@dataclass(frozen=True, slots=True)
class Judged:
    """One rule with everything that led to its verdict."""

    rule: str
    metric: str
    verdict: Verdict
    reason: str | None
    threshold: float
    baseline: float | None
    candidate: float | None
    value: float | None
    interval: Interval | None
    cases: int
    excluded: int
    worst_cases: tuple[dict[str, Any], ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "metric": self.metric,
            "verdict": self.verdict,
            "reason": self.reason,
            "threshold": self.threshold,
            "baseline": self.baseline,
            "candidate": self.candidate,
            "value": self.value,
            "interval": None if self.interval is None else list(self.interval),
            "cases": self.cases,
            "excluded_cases": self.excluded,
            "worst_cases": list(self.worst_cases),
        }


def tidy(value: float) -> float:
    return round(value, 9) + 0.0  # Adding zero turns -0.0 into 0.0.


def mean(values: Sequence[float]) -> float:
    return math.fsum(values) / len(values)


# ----- the three-way answers


def regression(change: float, interval: Interval, tolerance: float) -> Verdict:
    """``change`` below zero is worse."""
    if change < -tolerance and interval[1] < 0:
        return "fail"
    return "pass" if interval[0] >= -tolerance else "inconclusive"


def at_least(interval: Interval, minimum: float) -> Verdict:
    if interval[1] < minimum:
        return "fail"
    return "pass" if interval[0] >= minimum else "inconclusive"


def at_most(interval: Interval, limit: float) -> Verdict:
    if interval[0] > limit:
        return "fail"
    return "pass" if interval[1] <= limit else "inconclusive"


def ratio_at_most(ratio: float, interval: Interval, limit: float) -> Verdict:
    if ratio > limit and interval[0] > 1:
        return "fail"
    return "pass" if interval[1] <= limit else "inconclusive"


# ----- the values of a case


def by_case(arm: Arm) -> dict[str, list[Answered]]:
    found: dict[str, list[Answered]] = {}
    for answer in arm.answers:
        found.setdefault(answer.case_id, []).append(answer)
    return found


def metric_values(arm: Arm, metric: str) -> dict[str, float | None] | None:
    """The mean over the repeats of each case. None for a case: never applies. None at all: an
    answer has no result for this metric. A failed answer counts as 0 and stays (P6-D10)."""
    values: dict[str, float | None] = {}
    for case_id, answers in by_case(arm).items():
        scores = [answer.results.get(metric) for answer in answers]
        applied: list[float] = []
        for score in scores:
            if score is None:
                return None
            if score.value is not None:
                applied.append(score.value)
        values[case_id] = mean(applied) if applied else None
    return values


@dataclass(frozen=True, slots=True)
class Paired:
    pairs: tuple[tuple[str, float, float], ...]
    excluded: int


def pair(arms: tuple[Arm, Arm], metric: str, cases: Sequence[str]) -> Paired | None:
    one, two = metric_values(arms[0], metric), metric_values(arms[1], metric)
    if one is None or two is None:
        return None
    pairs = []
    for case_id in cases:
        a, b = one.get(case_id), two.get(case_id)
        if a is not None and b is not None:
            pairs.append((case_id, a, b))
    return Paired(tuple(pairs), len(cases) - len(pairs))


# ----- the rules


class Comparison:
    """A baseline and another arm under one policy. ``name`` keeps the random streams apart."""

    def __init__(
        self, policy: PolicyContent, name: str, baseline: Arm, other: Arm, cases: Sequence[str]
    ) -> None:
        self._policy = policy
        self._name = name
        self._arms = (baseline, other)
        self._cases = cases

    def judged(self) -> list[Judged]:
        found: list[Judged] = []
        for rule in self._policy.quality:
            found += self._quality(rule)
        if self._policy.cost is not None:
            found += self._cost(self._policy.cost.max_per_request, self._policy.cost.max_per_batch)
        if self._policy.latency is not None:
            found += self._latency(
                self._policy.latency.max_p95_ratio, self._policy.latency.max_p95_ms
            )
        return found

    def shown(self, metric: str) -> dict[str, Any]:
        """A metric that no rule names: figures without a verdict."""
        paired = pair(self._arms, metric, self._cases)
        if paired is None or not paired.pairs:
            missing = {"baseline": None, "candidate": None, "value": None, "interval": None}
            return {"metric": metric, **missing, "cases": 0, "excluded_cases": len(self._cases)}
        change, interval = self._change(metric, paired)
        return {
            "metric": metric,
            "baseline": tidy(mean([a for _, a, _ in paired.pairs])),
            "candidate": tidy(mean([b for _, _, b in paired.pairs])),
            "value": change,
            "interval": list(interval),
            "cases": len(paired.pairs),
            "excluded_cases": paired.excluded,
        }

    def _mean_interval(self, values: Sequence[float], name: str) -> Interval:
        low, high = mean_interval(
            values,
            level=self._policy.interval_level,
            resamples=self._policy.resamples,
            seed=self._policy.seed,
            name=f"{self._name}:{name}",
        )
        return tidy(low), tidy(high)

    def _change(self, metric: str, paired: Paired) -> tuple[float, Interval]:
        differences = [b - a for _, a, b in paired.pairs]
        name = f"quality:{metric}:regression"
        return tidy(mean(differences)), self._mean_interval(differences, name)

    def _too_few(self, rule: str, metric: str, threshold: float, reason: str, cases: int) -> Judged:
        excluded = len(self._cases) - cases
        return Judged(
            rule,
            metric,
            "not_evaluated",
            reason,
            threshold,
            None,
            None,
            None,
            None,
            cases,
            excluded,
        )

    def _quality(self, rule: QualityRule) -> Iterable[Judged]:
        wanted = [
            (f"quality:{rule.metric}:{kind}", threshold)
            for kind, threshold in (
                ("regression", rule.max_regression),
                ("minimum", rule.min_value),
            )
            if threshold is not None
        ]
        paired = pair(self._arms, rule.metric, self._cases)
        reason, count = "metric_missing", 0
        if paired is not None:
            reason, count = "insufficient_sample", len(paired.pairs)
        if paired is None or count < self._policy.min_cases:
            for name, threshold in wanted:
                yield self._too_few(name, rule.metric, threshold, reason, count)
            return
        before = tidy(mean([a for _, a, _ in paired.pairs]))
        after = tidy(mean([b for _, _, b in paired.pairs]))
        for name, threshold in wanted:
            worst: tuple[dict[str, Any], ...] = ()
            if name.endswith(":regression"):
                value, interval = self._change(rule.metric, paired)
                verdict = regression(value, interval, threshold)
                code = "quality_regression"
                worst = _worst(paired)
            else:
                value = after
                interval = self._mean_interval([b for _, _, b in paired.pairs], name)
                verdict = at_least(interval, threshold)
                code = "quality_below_minimum"
            yield Judged(
                name,
                rule.metric,
                verdict,
                _reason(verdict, code),
                threshold,
                before,
                after,
                value,
                interval,
                count,
                paired.excluded,
                worst,
            )

    def _cost(self, per_request: str | None, per_batch: str | None) -> Iterable[Judged]:
        """In millionths, so that rounding to nine places does not touch a small price."""
        wanted = [
            (name, float(Decimal(limit)), factor)
            for name, limit, factor in (
                ("cost:per_request", per_request, 1),
                ("cost:per_batch", per_batch, len(self._cases)),
            )
            if limit is not None
        ]
        both = [_costs(arm, self._cases, self._policy.missing_cost) for arm in self._arms]
        own = both[1]
        if own is None or both[0] is None or len(own) < self._policy.min_cases:
            unknown = own is None or both[0] is None
            reason = "cost_unknown" if unknown else "insufficient_sample"
            for name, limit, _ in wanted:
                yield self._too_few(name, "cost", limit, reason, 0 if unknown else len(own or ()))
            return
        for name, limit, factor in wanted:
            values = [value * factor for value in own]
            interval = self._mean_interval(values, name)
            verdict = at_most(interval, tidy(limit * _MILLION))
            before = mean(both[0]) * factor / _MILLION if both[0] else None
            after = mean(values) / _MILLION
            yield Judged(
                name,
                "cost",
                verdict,
                _reason(verdict, "cost_above_limit"),
                limit,
                None if before is None else _fine(before),
                _fine(after),
                _fine(after),
                (_fine(interval[0] / _MILLION), _fine(interval[1] / _MILLION)),
                len(own),
                len(self._cases) - len(own),
            )

    def _latency(self, ratio: float | None, limit_ms: float | None) -> Iterable[Judged]:
        wanted: list[tuple[str, float]] = []
        if ratio is not None:
            wanted.append(("latency:p95_ratio", ratio))
        if limit_ms is not None:
            wanted.append(("latency:p95_ms", limit_ms))
        pairs = _times(self._arms, self._cases)
        reason = "latency_unknown" if pairs is None else "insufficient_sample"
        if pairs is None or len(pairs) < self._policy.min_cases:
            for name, threshold in wanted:
                yield self._too_few(name, "latency", threshold, reason, len(pairs or ()))
            return

        def figures(one: list[float], two: list[float]) -> tuple[float, float]:
            before, after = percentile(one, P95), percentile(two, P95)
            return after / before, after

        before = tidy(percentile(sorted(t for one, _ in pairs for t in one), P95))
        after = tidy(percentile(sorted(t for _, two in pairs for t in two), P95))
        intervals = [
            (tidy(low), tidy(high))
            for low, high in paired_intervals(
                pairs,
                figures,
                level=self._policy.interval_level,
                resamples=self._policy.resamples,
                seed=self._policy.seed,
                name=f"{self._name}:latency",
            )
        ]
        for name, threshold in wanted:
            if name == "latency:p95_ratio":
                value, interval = tidy(after / before), intervals[0]
                verdict = ratio_at_most(value, interval, threshold)
                code = "latency_regression"
            else:
                value, interval = after, intervals[1]
                verdict = at_most(interval, threshold)
                code = "latency_above_limit"
            yield Judged(
                name,
                "latency",
                verdict,
                _reason(verdict, code),
                threshold,
                before,
                after,
                value,
                interval,
                len(pairs),
                len(self._cases) - len(pairs),
            )


def _fine(amount: float) -> float:
    """Money keeps fifteen places."""
    return round(amount, 15) + 0.0


def _reason(verdict: Verdict, code: str) -> str | None:
    return {"fail": code, "inconclusive": "interval_too_wide"}.get(verdict)


def _worst(paired: Paired) -> tuple[dict[str, Any], ...]:
    """The cases that lost most, at most ten."""
    lost = [(b - a, case_id, a, b) for case_id, a, b in paired.pairs if b < a]
    return tuple(
        {"case_id": case_id, "baseline": tidy(a), "candidate": tidy(b)}
        for _, case_id, a, b in sorted(lost)[:WORST]
    )


def _costs(arm: Arm, cases: Sequence[str], missing: str) -> list[float] | None:
    """The mean cost of each case, in millionths. None: a cost is unknown and must not be.

    An answer that failed often has no cost; it is left out here and counted as a failure. An
    unknown cost of a completed answer is ``fail`` or, if the policy says so, ``exclude``.
    """
    known: list[float] = []
    answers = by_case(arm)
    for case_id in cases:
        amounts: list[Decimal] = []
        for answer in answers.get(case_id, []):
            if answer.cost.amount is not None and answer.cost.currency == CURRENCY:
                amounts.append(Decimal(answer.cost.amount))
            elif answer.error is None and missing == "fail":
                return None
        if amounts:
            known.append(float(sum(amounts, Decimal(0)) * _MILLION / len(amounts)))
    return known


def _times(
    arms: tuple[Arm, Arm], cases: Sequence[str]
) -> list[tuple[list[float], list[float]]] | None:
    """The times of the completed answers, for each case that both arms completed. None: a
    completed answer has no time, or one of zero."""
    sides = []
    for arm in arms:
        times: dict[str, list[float]] = {}
        for answer in arm.answers:
            if answer.error is None:
                if not answer.latency_ms:
                    return None
                times.setdefault(answer.case_id, []).append(answer.latency_ms)
        sides.append(times)
    return [(sides[0][c], sides[1][c]) for c in cases if c in sides[0] and c in sides[1]]
