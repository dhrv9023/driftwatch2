"""Registered versions in PostgreSQL (gate P6-1, ADR-0022 D1 to D3).

The registry gives the version numbers: content that is already there under a name keeps its
number, other content gets the next one. There is no function that changes or removes a version,
and the database refuses it too. Every read is within one project and checks the content's hash.
"""

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import Connection, Engine, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from driftwatch_ingest.evaluations import WriteFailed
from driftwatch_ingest.store import MAX_CONTENT_BYTES, REGISTRY_KINDS, projects, registry_versions


class NotRegistrable(ValueError):
    """The content cannot be stored. The message names the rule only."""


class Corrupt(Exception):
    """A stored row does not match its own hash: somebody went around the triggers."""


@dataclass(frozen=True, slots=True)
class Version:
    kind: str
    name: str
    version: int
    content: str
    content_sha256: str


class Registry:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def register(self, project_id: str, kind: str, name: str, content: str) -> tuple[Version, bool]:
        """The version that holds this content, and whether it is new."""
        if kind not in REGISTRY_KINDS:
            raise NotRegistrable("unknown kind")
        raw = content.encode("utf-8", "surrogatepass")
        if len(raw) > MAX_CONTENT_BYTES:
            raise NotRegistrable(f"content larger than {MAX_CONTENT_BYTES} bytes")
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            raise NotRegistrable("content is not valid text") from None
        if "\0" in content:
            raise NotRegistrable("content is not valid text")
        sha256 = hashlib.sha256(raw).hexdigest()
        table = registry_versions.c
        same_name = (table.project_id == project_id) & (table.kind == kind) & (table.name == name)
        with _transaction(self._engine) as connection:
            connection.execute(
                insert(projects).values(project_id=project_id).on_conflict_do_nothing()
            )
            # Two registrations under one name take turns, so both see the newest number.
            lock = func.hashtextextended("\n".join(("registry", project_id, kind, name)), 0)
            connection.execute(select(func.pg_advisory_xact_lock(lock)))
            known = connection.scalar(
                select(table.version).where(same_name, table.content_sha256 == sha256)
            )
            if known is not None:
                return Version(kind, name, known, content, sha256), False
            newest = connection.scalar(select(func.max(table.version)).where(same_name)) or 0
            connection.execute(
                insert(registry_versions).values(
                    project_id=project_id,
                    kind=kind,
                    name=name,
                    version=newest + 1,
                    content=content,
                    content_sha256=sha256,
                )
            )
        return Version(kind, name, newest + 1, content, sha256), True

    def get(self, project_id: str, kind: str, name: str, version: int) -> Version | None:
        """None: unknown in this project, whatever other projects have."""
        with _transaction(self._engine) as connection:
            return read_version(connection, project_id, kind, name, version)


def read_version(
    connection: Connection, project_id: str, kind: str, name: str, version: int
) -> Version | None:
    table = registry_versions.c
    row = connection.execute(
        select(table.content, table.content_sha256).where(
            table.project_id == project_id,
            table.kind == kind,
            table.name == name,
            table.version == version,
        )
    ).one_or_none()
    if row is None:
        return None
    if hashlib.sha256(row.content.encode("utf-8")).hexdigest() != row.content_sha256:
        raise Corrupt("a registered version does not match its hash")
    return Version(kind, name, version, row.content, row.content_sha256)


@contextmanager
def _transaction(engine: Engine) -> Iterator[Connection]:
    try:
        with engine.begin() as connection:
            yield connection
    except SQLAlchemyError as error:  # Its message can quote a value.
        raise WriteFailed(type(error).__name__) from None
