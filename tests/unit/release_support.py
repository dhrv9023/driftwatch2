"""Saved runs made in the test: every value is chosen, so every expected figure is known."""

import copy
from collections.abc import Callable
from typing import Any

from driftwatch_evaluations.files import text_hash
from driftwatch_evaluations.release import decision, saved
from driftwatch_evaluations.release.decision import Decision, JudgeRecord
from driftwatch_evaluations.release.policy import Policy, policy_of
from driftwatch_evaluations.release.verify import Checked

ScoreOf = Callable[[str, int, int], Any]  # (arm, number of the case, repeat)
PARAMETERS = {"temperature": 0, "seed": 42, "context_tokens": 4096, "max_output_tokens": 512}
VERIFIED = Checked("runner")
BINDING = {"model": "judge", "digest": "d", "prompt_version": "1"}


def part(name: str, version: int = 1) -> dict[str, Any]:
    return {"name": name, "version": version, "content_sha256": text_hash(f"{name}{version}")}


def used(version: int = 1) -> dict[str, Any]:
    return {
        "release": part("app", version),
        "prompt": part("answer", version),
        "prompt_label": str(version),
        "model": part("model"),
        "model_content": {
            "provider": "fixture",
            "model": "model",
            "digest": "sha",
            "runtime": "1",
            "parameters": dict(PARAMETERS),
        },
        "retrieval": part("search"),
        "retrieval_content": {
            "config_version": "rc1",
            "chunking_id": "c1",
            "chunk_max_chars": 1000,
            "chunk_overlap_chars": 100,
            "top_k": 4,
            "min_similarity_percent": 30,
            "embedding_model": "embed",
            "embedding_digest": "sha",
        },
    }


def score(value: float | None, of: int = 100) -> dict[str, Any]:
    if value is None:
        return {"state": "not_applicable", "n": 0, "d": 0}
    return {"state": "ok", "n": round(value * of), "d": of}


def answer(case_id: str, repeat: int, results: dict[str, Any], **changes: Any) -> dict[str, Any]:
    cost = {"amount": "0.001", "state": "estimated", "basis": "catalog", "currency": "USD"}
    base = {
        "case_id": case_id,
        "repeat": repeat,
        "error": None,
        "latency_ms": 100.0,
        "input_tokens": 10,
        "output_tokens": 5,
        "cost": cost,
        "results": results,
    }
    return base | changes


def sealed(run: dict[str, Any]) -> dict[str, Any]:
    """With hashes that fit, so that only the change under test is wrong."""
    if run["format"] == saved.FORMAT:
        return saved.sealed(run)
    return run | {"answers_sha256": saved.answers_hash(run["arms"])}


def in_use(version: int = 1) -> dict[str, str]:
    parts = used(version)
    return {name: parts[name]["content_sha256"] for name in ("prompt", "model", "retrieval")}


def as_format_1(run: dict[str, Any]) -> dict[str, Any]:
    """The same run as the first version of the gate wrote it."""
    old: dict[str, Any] = copy.deepcopy(run) | {"format": saved.FORMAT_1}
    del old["provider"], old["run_sha256"]
    for arm in old["arms"].values():
        del arm["in_use"]
    return sealed(old)


def decide(
    run: dict[str, Any],
    under: Policy,
    record: JudgeRecord | None = None,
    checked: Checked | None = VERIFIED,
) -> Decision:
    """The engine on a run that was found to be what it says."""
    return decision.decide(run, under, record, checked)


def saved_run(
    value: ScoreOf = lambda arm, case, repeat: 0.8,
    *,
    cases: int = 40,
    repeats: int = 3,
    metric: str = "quality",
    more: Callable[[str, int, int], dict[str, Any]] = lambda arm, case, repeat: {},
    **changes: Any,
) -> dict[str, Any]:
    names = [f"c{n:03}" for n in range(cases)]
    arms = {
        arm: {
            "used": used(2 if arm == "candidate" else 1),
            "in_use": [in_use(2 if arm == "candidate" else 1)] * 2,
            "answers": [
                answer(name, r, {metric: score(value(arm, n, r))}) | more(arm, n, r)
                for r in range(1, repeats + 1)
                for n, name in enumerate(names)
            ],
        }
        for arm in ("baseline", "candidate", "repeat")
    }
    run = {
        "format": "driftwatch-release-run/2",
        "run_id": "00000000-0000-4000-8000-000000000001",
        "project_id": "p",
        "kind": "fixture",
        "state": "completed",
        "started_at": "2026-12-28T00:00:00.000+00:00",
        "finished_at": "2026-12-28T00:01:00.000+00:00",
        "asked": {"baseline": "app@1", "candidate": "app@2"},
        "dataset": {
            "id": "d",
            "version": "1",
            "sha256": text_hash("d"),
            "chunking_id": "c1",
            "cases": names,
            "drafts": names[:2],
        },
        "evaluators": [{"name": metric, "version": "1", "advisory": False}],
        "judge": {"state": "off"},
        "provider": "fixture",
        "runtime": {"system": "any", "python": "3.14", "determinism": "made up"},
        "repeats": repeats,
        "order": ["baseline", "candidate", "repeat"] * repeats,
        "problems": [],
        "arms": arms,
    }
    return sealed(run | changes)


def policy(**changes: Any) -> Policy:
    content = {
        "format": "driftwatch-policy/1",
        "policy_id": "test",
        "version": "1",
        "min_repeats": 3,
        "min_cases": 30,
        "max_failure_rate": 0.05,
        "interval_level": 0.95,
        "resamples": 1000,
        "seed": 7,
        "quality": [{"metric": "quality", "max_regression": 0.15}],
    }
    return policy_of(content | changes, "policy")


def changed(run: dict[str, Any], change: Callable[[dict[str, Any]], object]) -> dict[str, Any]:
    """A copy with one change and a hash that fits it."""
    own = copy.deepcopy(run)
    change(own)
    return sealed(own)
