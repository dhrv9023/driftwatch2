"""Evaluation runs in PostgreSQL (roadmap Phase 5 E, ADR-0021 D15, D16).

Written by the command line, read by the API. A run is written before its first case and each
result as soon as it exists, so a killed run stays visible as ``running`` with what it had. No
claim, answer or question text is stored here; results hold ids, hashes, counts and verdicts.
"""

import uuid
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from sqlalchemy import Connection, Engine, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from driftwatch_ingest.store import (
    evaluation_cases,
    evaluation_datasets,
    evaluation_results,
    evaluation_runs,
    projects,
)


class WriteFailed(Exception):
    """PostgreSQL did not answer or refused. The message holds a type name only."""


class EvaluationWriter:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def begin(self, run: Mapping[str, Any], case_ids: Sequence[str]) -> None:
        """The dataset if it is new, its cases, and the run with the state ``running``."""
        dataset = run["dataset"]
        with self._transaction() as connection:
            connection.execute(
                insert(projects).values(project_id=run["project_id"]).on_conflict_do_nothing()
            )
            connection.execute(
                insert(evaluation_datasets)
                .values(
                    sha256=dataset["sha256"],
                    dataset_id=dataset["id"],
                    version=dataset["version"],
                    chunking_id=dataset["chunking_id"],
                )
                .on_conflict_do_nothing()
            )
            connection.execute(
                insert(evaluation_cases).on_conflict_do_nothing(),
                [
                    {
                        "dataset_sha256": dataset["sha256"],
                        "case_id": case_id,
                        "split": dataset["split"],
                    }
                    for case_id in case_ids
                ],
            )
            connection.execute(
                insert(evaluation_runs).values(
                    run_id=uuid.UUID(run["run_id"]),
                    project_id=run["project_id"],
                    dataset_sha256=dataset["sha256"],
                    split=dataset["split"],
                    kind=run["kind"],
                    state="running",
                    started_at=datetime.fromisoformat(run["started_at"]),
                    repeats=run["repeats"],
                    expected_results=run["expected_results"],
                    target=run["target"],
                    judge=run["judge"],
                    evaluators=run["evaluators"],
                    configuration_sha256=run["configuration_sha256"],
                )
            )

    def add(self, run_id: str, result: Mapping[str, Any]) -> None:
        """One result. A second one for the same case, repeat and evaluator is an error."""
        names = ("case_id", "repeat", "evaluator", "state", "numerator", "denominator")
        more = ("advisory", "reason", "details")
        row = {name: result[name] for name in (*names, *more)}
        with self._transaction() as connection:
            connection.execute(
                insert(evaluation_results).values(
                    run_id=uuid.UUID(run_id), evaluator_version=result["version"], **row
                )
            )

    def finish(self, run_id: str, finished_at: str, results_sha256: str) -> None:
        with self._transaction() as connection:
            connection.execute(
                update(evaluation_runs)
                .where(evaluation_runs.c.run_id == uuid.UUID(run_id))
                .values(
                    state="completed",
                    finished_at=datetime.fromisoformat(finished_at),
                    results_sha256=results_sha256,
                )
            )

    @contextmanager
    def _transaction(self) -> Iterator[Connection]:
        try:
            with self._engine.begin() as connection:
                yield connection
        except SQLAlchemyError as error:  # Its message can quote a value.
            raise WriteFailed(type(error).__name__) from None
