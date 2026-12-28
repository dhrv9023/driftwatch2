"""The saved runs that the runner of the release gate made (audit finding F2, P6-D32).

Append only. A run that is here was put here by the runner, before its decision; a file that is
not here is an imported one. Whoever has the password of the application can still add a made-up
run: this tells runs apart, it does not sign them.
"""

import hashlib

from sqlalchemy import Engine, func, select
from sqlalchemy.dialects.postgresql import insert

from driftwatch_ingest.registry import transaction
from driftwatch_ingest.store import MAX_RUN_BYTES, projects, release_runs


class RunRefused(ValueError):
    """The run must not be stored. The message names the rule only."""


class RunStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def add(self, project_id: str, run_id: str, content: str) -> str:
        """The hash of the content. The same run a second time changes nothing."""
        raw = content.encode("utf-8")
        if len(raw) > MAX_RUN_BYTES:
            raise RunRefused(f"run larger than {MAX_RUN_BYTES} bytes")
        sha256 = hashlib.sha256(raw).hexdigest()
        with transaction(self._engine) as connection:
            connection.execute(
                insert(projects).values(project_id=project_id).on_conflict_do_nothing()
            )
            connection.execute(
                insert(release_runs)
                .values(
                    project_id=project_id, content_sha256=sha256, run_id=run_id, content=content
                )
                .on_conflict_do_nothing(constraint="pk_release_runs")
            )
        return sha256

    def has(self, project_id: str, sha256: str) -> bool:
        """Whether exactly this run is in this project, whatever other projects have."""
        table = release_runs.c
        with transaction(self._engine) as connection:
            found = connection.scalar(
                select(func.count()).where(
                    table.project_id == project_id, table.content_sha256 == sha256
                )
            )
        return bool(found)
