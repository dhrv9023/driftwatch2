"""The requests of one virtual run and the fault in them (gates P7-1 and P7-2).

A request is drawn from recorded numbers or made up, then the fault changes it, then it becomes
two rows as the worker would store them. **The rows say nothing about the scenario** (P7-D9): no
id, level or label is in them. The text in a row is marked fixture text; the production evaluator
scores it and finds exactly the recorded number of supported statements (P7-D11).
"""

import json
import random
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Final

from driftwatch_benchmark.schema import Scenario, Source
from driftwatch_evaluations.files import Refused, file_hash, parse_json, read_text

BASIS: Final = "groundedness_lexical"
JITTER_S: Final = 2.0
SUPPORTED_SHARE: Final = 0.80  # Of made-up answers without a fault.
MIX_WEIGHT: Final = 3.0
OTHER: Final = "Fixture text: the harbour ferry leaves twice before noon."


@dataclass(frozen=True, slots=True)
class Answer:
    """One request in numbers. ``statements`` 0: an answer that states nothing. None is unknown:
    Phase 6 stored no duration and no tokens for some calls that failed."""

    duration_ms: float | None
    input_tokens: int | None
    output_tokens: int | None
    supported: int
    statements: int
    fits: bool = True  # False: the passages belong to another question.
    error: str | None = None


Pool = Mapping[str, Sequence[Answer]]  # By question.


def load_pool(root: Path, sources: Sequence[Source], questions: Sequence[str]) -> Pool:
    """Recorded answers to the questions of one split. Each file must have its hash."""
    found: dict[str, list[Answer]] = {q: [] for q in questions}
    for source in sources:
        path = root / source.file
        if file_hash(path) != source.sha256:
            raise Refused(f"{path.name}: not the recorded file that the scenario names")
        arms = parse_json(read_text(path), path.name)["arms"]
        for arm in source.arms:
            for answer in arms[arm]["answers"]:
                if answer["case_id"] in found:
                    found[answer["case_id"]].append(_recorded(answer))
    if not all(found.values()):
        raise Refused("a question of the split has no recorded answer")
    return found


def _recorded(answer: Mapping[str, Any]) -> Answer:
    basis = answer["results"][BASIS]
    # An answer without a claim has no statement; it counts as 0 there and here.
    good = basis["state"] == "ok"
    return Answer(
        duration_ms=None if answer["latency_ms"] is None else float(answer["latency_ms"]),
        input_tokens=answer["input_tokens"],
        output_tokens=answer["output_tokens"],
        supported=basis["n"] if good else 0,
        statements=basis["d"] if good else 0,
        error=answer["error"],
    )


def _made_up(chance: random.Random) -> Answer:
    return Answer(
        duration_ms=chance.uniform(500, 850),
        input_tokens=chance.randint(700, 1100),
        output_tokens=chance.randint(25, 60),
        supported=int(chance.random() < SUPPORTED_SHARE),
        statements=1,
    )


def changed(answer: Answer, fault: str, level: float, chance: random.Random) -> Answer:
    """The answer with the fault. ``question_mix`` and ``prompt_regression`` act on the draw."""
    if fault == "latency_increase":
        known = answer.duration_ms
        return replace(answer, duration_ms=None if known is None else known + level)
    if fault == "token_increase_input":
        return replace(answer, input_tokens=_times(answer.input_tokens, level))
    if fault == "token_increase_output":
        return replace(answer, output_tokens=_times(answer.output_tokens, level))
    if fault in ("groundedness_regression", "weaker_model"):
        if chance.random() < level:
            return replace(answer, supported=0, statements=max(1, answer.statements))
        return answer
    if fault == "retrieval_degradation":
        return replace(answer, fits=False) if chance.random() < level else answer
    raise Refused("fault.type: this fault cannot be injected here")


def _times(count: int | None, factor: float) -> int | None:
    return None if count is None else round(count * factor)


@dataclass(frozen=True, slots=True)
class Request:
    at: datetime
    answer: Answer


@dataclass(frozen=True, slots=True)
class Plan:
    """When everything happens in one run. The start of the fault is a whole second."""

    baseline_start: datetime
    watch_start: datetime
    watch_end: datetime
    fault_start: datetime | None
    fault_end: datetime | None


def plan(scenario: Scenario, seed: str, begin: datetime) -> Plan:
    time = scenario.timeline
    watch = begin + timedelta(seconds=time.baseline_s)
    end = watch + timedelta(seconds=time.watch_s)
    if time.fault_earliest_s is None or time.fault_latest_s is None:
        return Plan(begin, watch, end, None, None)
    chance = random.Random(f"{seed}:start")  # noqa: S311 - a simulation
    start = watch + timedelta(seconds=chance.randint(time.fault_earliest_s, time.fault_latest_s))
    length = time.fault_length_s
    return Plan(begin, watch, end, start, end if length is None else start + _s(length))


def _s(seconds: float) -> timedelta:
    return timedelta(seconds=seconds)


def requests(
    scenario: Scenario,
    level: float | str | None,
    seed: str,
    course: Plan,
    pool: Pool | None,
    other: Pool | None,
) -> list[Request]:
    """Every request of a run, oldest first. Two calls with the same input give the same list.

    ``pool`` is None for made-up requests; ``other`` holds the answers to a degraded prompt.
    """
    chance = random.Random(f"{seed}:traffic")  # noqa: S311 - a simulation
    questions = sorted(pool or ())
    asked_more = set(chance.sample(questions, len(questions) // 2))
    pause = 60 / scenario.timeline.requests_per_minute
    count = int((course.watch_end - course.baseline_start).total_seconds() / pause)
    jitter = min(JITTER_S, pause / 2)
    fault = scenario.fault
    found = []
    for number in range(count):
        at = course.baseline_start + _s((number + 0.5) * pause + chance.uniform(-jitter, jitter))
        during = (
            fault is not None
            and course.fault_start is not None
            and course.fault_end is not None
            and course.fault_start <= at < course.fault_end
        )
        kind = fault.type if during and fault is not None else None
        if pool is None:
            answer = _made_up(chance)
        else:
            weights = [
                MIX_WEIGHT if kind == "question_mix" and q in asked_more else 1.0 for q in questions
            ]
            question = chance.choices(questions, weights)[0]
            source = other if kind == "prompt_regression" and other is not None else pool
            answer = chance.choice(source[question])
        if kind not in (None, "question_mix", "prompt_regression"):
            assert kind is not None and isinstance(level, float)  # noqa: S101 - the schema's rule
            answer = changed(answer, kind, level, chance)
        found.append(Request(at, answer))
    return sorted(found, key=lambda request: request.at)


# ----- the rows


def texts(answer: Answer) -> tuple[str, str]:
    """(answer, passage), marked as fixture text, with the wanted number of supported claims."""
    if not answer.statements:
        return "Fixture.", "Fixture text: nothing is stated here."
    good = [f"Fixture valve number {n} holds steady pressure." for n in range(answer.supported)]
    bad = [
        f"Fixture elephants wander toward savanna number {n}."
        for n in range(answer.supported, answer.statements)
    ]
    passage = " ".join(["Fixture text for a benchmark.", *good])
    return " ".join([*good, *bad]), passage if answer.fits else OTHER


def rows(found: Sequence[Request], project: str, seed: str) -> list[dict[str, Any]]:
    """Two rows for each request. The ids come from the seed, because the sample of the quality
    detector is chosen by them, and a run must give the same result again."""
    chance = random.Random(f"{seed}:ids")  # noqa: S311 - ids of a simulation
    made = []
    for request in found:
        answer = request.answer
        said, passage = texts(answer)
        status = "success" if answer.error is None else "error"
        content = {
            "input_text": "Fixture question?",
            "output_text": said,
            "retrieved_passages": [{"source_id": "fixture#0", "text": passage}],
        }
        common = {
            "project": project,
            "at": request.at,
            "received": request.at + _s(1),
            "request_id": f"req-{chance.getrandbits(48):012x}",
            "status": status,
            "error_type": None if answer.error is None else "internal",
            "trace_id": f"{chance.getrandbits(128):032x}",
            "duration": answer.duration_ms,
            "input": None,
            "output": None,
            "citations": "[]",
            "content": None,
        }
        made.append(
            common
            | {
                "event_id": uuid.UUID(int=chance.getrandbits(128), version=4),
                "event_type": "request",
                "operation": "rag.ask",
                "content": json.dumps(content) if status == "success" else None,
            }
        )
        made.append(
            common
            | {
                "event_id": uuid.UUID(int=chance.getrandbits(128), version=4),
                "event_type": "model_invocation",
                "operation": "rag.generate",
                "input": answer.input_tokens,
                "output": answer.output_tokens,
            }
        )
    return made
