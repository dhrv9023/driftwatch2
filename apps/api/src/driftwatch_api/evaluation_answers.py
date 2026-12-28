"""The answers about evaluation runs (ADR-0021 D13, D16; docs/phase-5/evaluation.md).

The figures follow the rule of the runner: a case without a result, an incomplete one and a failed
extraction count as 0; only a case that does not apply is left out, and it is counted.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from driftwatch_ingest.queries import MAX_RESULTS, MAX_RUNS

from driftwatch_api.responses import API_VERSION

Row = Mapping[str, Any]


def runs(project: str, rows: Sequence[Row]) -> dict[str, Any]:
    return {
        "api_version": API_VERSION,
        "project_id": project,
        "truncated": len(rows) > MAX_RUNS,
        "runs": [_run(row) for row in rows[:MAX_RUNS]],
    }


def one_run(project: str, row: Row) -> dict[str, Any]:
    results = row["results"]
    return {
        "api_version": API_VERSION,
        "project_id": project,
        "run": _run(row),
        "truncated": len(results) > MAX_RESULTS,
        "results": [
            result | {"value": _share(result["numerator"], result["denominator"], result["state"])}
            for result in results[:MAX_RESULTS]
        ],
    }


def _share(numerator: int, denominator: int, state: str) -> float | None:
    return numerator / denominator if state == "ok" and denominator else None


def _run(row: Row) -> dict[str, Any]:
    finished = row["finished_at"]
    return {
        "run_id": str(row["run_id"]),
        "kind": row["kind"],
        "state": row["state"],
        "started_at": row["started_at"].isoformat(),
        "finished_at": finished.isoformat() if finished else None,
        "dataset": {
            "id": row["dataset_id"],
            "version": row["dataset_version"],
            "sha256": row["dataset_sha256"],
            "chunking_id": row["chunking_id"],
            "split": row["split"],
        },
        "target": row["target"],
        "judge": row["judge"],
        "repeats": row["repeats"],
        "expected_results": row["expected_results"],
        "configuration_sha256": row["configuration_sha256"],
        "results_sha256": row["results_sha256"],
        "summary": _summary(row),
    }


def _summary(row: Row) -> list[dict[str, Any]]:
    """One line for every evaluator of the run, also for one that has stored nothing yet."""
    stored = {figures["evaluator"]: figures for figures in row["figures"]}
    planned = row["evaluators"]
    expected = row["expected_results"] // max(1, len(planned))
    lines = []
    for evaluator in planned:
        own = stored.get(evaluator["name"], {})
        states = ("ok", "incomplete", "extraction_failed", "not_applicable")
        counts = {state: int(own.get(state, 0)) for state in states}
        missing = max(0, expected - int(own.get("stored", 0)))
        applicable = int(own.get("stored", 0)) + missing - counts["not_applicable"]
        total = float(own.get("value_sum", 0.0))
        lines.append(
            {
                "name": evaluator["name"],
                "version": evaluator["version"],
                "advisory": bool(evaluator["advisory"]),
                "expected": expected,
                "missing": missing,
                "applicable": applicable,
                **counts,
                "numerator": int(own.get("numerator", 0)),
                "denominator": int(own.get("denominator", 0)),
                "score": round(total / applicable, 6) if applicable else None,
                "score_of_complete": round(total / counts["ok"], 6) if counts["ok"] else None,
            }
        )
    return lines
