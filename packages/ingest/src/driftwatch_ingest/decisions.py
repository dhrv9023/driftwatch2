"""Release decisions in PostgreSQL (gates P6-9, P6-14; ADR-0022 D19 to D21).

Append only, like the registry. The columns are taken from the artifact, so they cannot say
something else than it does. Each row carries a hash over itself and the row before it: a row that
was changed, removed from the middle or put in later breaks the chain. Not found: newest rows that
were removed, and a chain that the owner of the database wrote anew.
"""

import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Any, Final

from sqlalchemy import Connection, Engine, Row, func, select
from sqlalchemy.dialects.postgresql import insert

from driftwatch_ingest.registry import Corrupt, transaction
from driftwatch_ingest.store import MAX_ARTIFACT_BYTES, projects, release_decisions

FIRST: Final = "0" * 64  # What the first decision of a project has before it.


class DecisionRefused(ValueError):
    """The decision must not be stored. The message names the rule only."""


@dataclass(frozen=True, slots=True)
class StoredDecision:
    decision_id: str
    artifact: str


class DecisionStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def add(self, artifact: str) -> bool:
        """Whether it is new. The same decision a second time changes nothing."""
        raw = artifact.encode("utf-8")
        if len(raw) > MAX_ARTIFACT_BYTES:
            raise DecisionRefused(f"decision larger than {MAX_ARTIFACT_BYTES} bytes")
        value = json.loads(artifact)
        project_id, decision_id = value["project_id"], uuid.UUID(value["decision_id"])
        policy, sha256 = value["policy"], hashlib.sha256(raw).hexdigest()
        table = release_decisions.c
        with transaction(self._engine) as connection:
            connection.execute(
                insert(projects).values(project_id=project_id).on_conflict_do_nothing()
            )
            # One decision after the other within a project: the chain has no forks.
            lock = func.hashtextextended(f"decisions\n{project_id}", 0)
            connection.execute(select(func.pg_advisory_xact_lock(lock)))
            known = connection.scalar(
                select(table.artifact_sha256).where(table.decision_id == decision_id)
            )
            if known is not None:
                if known != sha256:
                    raise DecisionRefused("this decision is stored with other content")
                return False
            _refuse_policy(
                connection, project_id, policy["policy_id"], policy["version"], policy["sha256"]
            )
            last = connection.execute(
                select(table.sequence, table.chain_sha256)
                .where(table.project_id == project_id)
                .order_by(table.sequence.desc())
                .limit(1)
            ).one_or_none()
            row: dict[str, Any] = {
                "decision_id": decision_id,
                "project_id": project_id,
                "sequence": 1 if last is None else last.sequence + 1,
                "policy_id": policy["policy_id"],
                "policy_version": policy["version"],
                "policy_sha256": policy["sha256"],
                "run_sha256": value["run"]["sha256"],
                "outcome": value["outcome"],
                "artifact_sha256": sha256,
                "previous_sha256": FIRST if last is None else last.chain_sha256,
            }
            connection.execute(
                insert(release_decisions).values(artifact=artifact, chain_sha256=_link(row), **row)
            )
        return True

    def refuse_policy(self, project_id: str, policy_id: str, version: str, sha256: str) -> None:
        """Asked before a long run, and again when its decision is stored."""
        with transaction(self._engine) as connection:
            _refuse_policy(connection, project_id, policy_id, version, sha256)

    def get(self, project_id: str, decision_id: uuid.UUID) -> StoredDecision | None:
        """None: unknown in this project, whatever other projects have."""
        with transaction(self._engine) as connection:
            return read_decision(connection, project_id, decision_id)

    def check(self) -> tuple[int, list[str]]:
        """How many decisions there are, and what is wrong with them."""
        with transaction(self._engine) as connection:
            return check_chain(connection)


def read_decision(
    connection: Connection, project_id: str, decision_id: uuid.UUID
) -> StoredDecision | None:
    table = release_decisions.c
    row = connection.execute(
        select(table.artifact, table.artifact_sha256).where(
            table.project_id == project_id, table.decision_id == decision_id
        )
    ).one_or_none()
    if row is None:
        return None
    if hashlib.sha256(row.artifact.encode("utf-8")).hexdigest() != row.artifact_sha256:
        raise Corrupt("a stored decision does not match its hash")
    return StoredDecision(str(decision_id), row.artifact)


def _refuse_policy(
    connection: Connection, project_id: str, policy_id: str, version: str, sha256: str
) -> None:
    table = release_decisions.c
    other = connection.scalar(
        select(func.count()).where(
            table.project_id == project_id,
            table.policy_id == policy_id,
            table.policy_version == version,
            table.policy_sha256 != sha256,
        )
    )
    if other:
        raise DecisionRefused(
            "this policy version was used with other content; give it a new version"
        )


def check_chain(connection: Connection) -> tuple[int, list[str]]:
    """Reads one row at a time: an artifact can be a megabyte."""
    table = release_decisions
    ordered = select(table).order_by(table.c.project_id, table.c.sequence)
    rows = connection.execute(ordered.execution_options(yield_per=20))
    count, wrong = 0, []
    project, sequence, before = None, 0, FIRST
    for row in rows:
        count += 1
        if row.project_id != project:
            project, sequence, before = row.project_id, 0, FIRST
        where = f"decision {row.decision_id}"
        if row.sequence != sequence + 1 or row.previous_sha256 != before:
            wrong.append(f"{where}: does not follow the one before it")
        if _link(row._asdict()) != row.chain_sha256:
            wrong.append(f"{where}: does not match its chain hash")
        if not _columns_fit(row):
            wrong.append(f"{where}: the columns and the artifact differ")
        sequence, before = row.sequence, row.chain_sha256
    return count, wrong


def _columns_fit(row: Row[Any]) -> bool:
    if hashlib.sha256(row.artifact.encode("utf-8")).hexdigest() != row.artifact_sha256:
        return False
    try:
        value = json.loads(row.artifact)
        said = (
            value["decision_id"],
            value["project_id"],
            value["outcome"],
            value["run"]["sha256"],
            value["policy"]["policy_id"],
            value["policy"]["version"],
            value["policy"]["sha256"],
        )
    except ValueError, KeyError, TypeError:
        return False
    return said == (
        str(row.decision_id),
        row.project_id,
        row.outcome,
        row.run_sha256,
        row.policy_id,
        row.policy_version,
        row.policy_sha256,
    )


_LINKED: Final = (
    "previous_sha256",
    "project_id",
    "sequence",
    "decision_id",
    "outcome",
    "policy_id",
    "policy_version",
    "policy_sha256",
    "run_sha256",
    "artifact_sha256",
)


def _link(row: dict[str, Any]) -> str:
    text = json.dumps([str(row[name]) for name in _LINKED], ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
