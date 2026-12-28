"""Stored release decisions (gates P6-9, P6-14; ADR-0022 D19 to D21)."""

import json
import secrets
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from driftwatch_core.settings import load_settings
from driftwatch_evaluations.release.decision import decide
from driftwatch_evaluations.release.report import json_text
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.decisions import DecisionRefused, DecisionStore, check_chain
from driftwatch_ingest.registry import Corrupt
from driftwatch_ingest.store import MAX_ARTIFACT_BYTES
from release_support import policy, saved_run
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from stack import Stack

pytestmark = pytest.mark.integration


@pytest.fixture
def engine(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    for name, value in stack.settings_env().items():
        monkeypatch.setenv(name, value)
    built = make_engine(load_settings(env_file=None))
    yield built
    built.dispose()


@pytest.fixture
def project() -> str:
    """Rows cannot be removed, so every test has a project of its own."""
    return f"decisions-{secrets.token_hex(6)}"


def _artifact(project: str, value: float = 0.8, **changes: Any) -> str:
    run = saved_run(lambda arm, case, repeat: value, project_id=project)
    return json_text(decide(run, policy(**changes), None).artifact)


def _id(artifact: str) -> uuid.UUID:
    return uuid.UUID(json.loads(artifact)["decision_id"])


def test_a_decision_is_stored_once_and_read_back(engine: Engine, project: str) -> None:
    store, artifact = DecisionStore(engine), _artifact(project)
    assert store.add(artifact) is True
    assert store.add(artifact) is False
    found = store.get(project, _id(artifact))
    assert found is not None
    assert found.artifact == artifact
    assert store.get(f"{project}-b", _id(artifact)) is None
    assert store.get(project, uuid.uuid4()) is None


def test_the_same_id_with_other_content_is_refused(engine: Engine, project: str) -> None:
    store, artifact = DecisionStore(engine), _artifact(project)
    store.add(artifact)
    with pytest.raises(DecisionRefused, match="other content"):
        store.add(artifact.replace('"outcome": "pass"', '"outcome": "invalid"'))


def test_a_policy_version_keeps_its_content_once_it_was_used(engine: Engine, project: str) -> None:
    store = DecisionStore(engine)
    store.add(_artifact(project))
    with pytest.raises(DecisionRefused, match="new version"):
        store.add(_artifact(project, seed=8))
    assert store.add(_artifact(project, seed=8, version="2"))
    assert store.add(_artifact(project, 0.7))
    assert store.add(_artifact(f"{project}-b", seed=8))  # Another project has its own policies.


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE release_decisions SET outcome = 'pass' WHERE project_id = :p",
        "DELETE FROM release_decisions WHERE project_id = :p",
        "TRUNCATE release_decisions",
    ],
)
def test_sql_cannot_change_a_decision(
    engine: Engine, owner: Engine, project: str, statement: str
) -> None:
    DecisionStore(engine).add(_artifact(project))
    values = {"p": project} if ":p" in statement else {}
    with pytest.raises(ProgrammingError, match="permission denied"), engine.begin() as connection:
        connection.execute(text(statement), values)
    with pytest.raises(IntegrityError, match="append only"), owner.begin() as connection:
        connection.execute(text(statement), values)


def test_decisions_at_the_same_time_make_one_chain(engine: Engine, project: str) -> None:
    store = DecisionStore(engine)
    artifacts = [_artifact(project, n / 10) for n in range(1, 9)]
    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(store.add, artifacts * 2)) == 8
    assert store.check()[1] == []  # Of every project: other tests leave good chains only.
    with engine.connect() as connection:
        numbers = connection.scalars(
            text("SELECT sequence FROM release_decisions WHERE project_id = :p ORDER BY 1"),
            {"p": project},
        ).all()
    assert numbers == list(range(1, 9))


def _unlocked(connection: Connection) -> None:
    """What the owner of the database could do. The caller takes the transaction back."""
    connection.execute(text("ALTER TABLE release_decisions DISABLE TRIGGER USER"))
    connection.execute(
        text("ALTER TABLE release_decisions DROP CONSTRAINT ck_release_decisions_hash")
    )


@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("UPDATE release_decisions SET outcome = 'invalid' WHERE {w}", "chain hash"),
        ("UPDATE release_decisions SET artifact = '{{}}' WHERE {w}", "artifact differ"),
        ("UPDATE release_decisions SET previous_sha256 = 'x' WHERE {w}", "one before"),
        ("DELETE FROM release_decisions WHERE {w}", "one before"),
        ("UPDATE release_decisions SET sequence = 9 WHERE {w}", "one before"),
    ],
)
def test_a_change_behind_the_triggers_breaks_the_chain(
    engine: Engine, owner: Engine, project: str, statement: str, expected: str
) -> None:
    store = DecisionStore(engine)
    for value in (0.1, 0.2, 0.3):
        store.add(_artifact(project, value))
    with owner.connect() as connection:
        outer = connection.begin()
        try:
            _unlocked(connection)
            assert check_chain(connection)[1] == []
            where = "project_id = :p AND sequence = 2"
            connection.execute(text(statement.format(w=where)), {"p": project})
            assert any(expected in line for line in check_chain(connection)[1])
        finally:
            outer.rollback()
    assert store.check()[1] == []


def test_a_changed_artifact_is_not_given_out(engine: Engine, owner: Engine, project: str) -> None:
    """The change is committed for the read, then put right again."""
    store, artifact = DecisionStore(engine), _artifact(project)
    store.add(artifact)
    rule = "ck_release_decisions_hash"
    condition = "artifact_sha256 = encode(sha256(convert_to(artifact, 'UTF8')), 'hex')"
    change = text("UPDATE release_decisions SET artifact = :a WHERE project_id = :p")
    with owner.begin() as connection:
        _unlocked(connection)
        connection.execute(change, {"a": artifact + " ", "p": project})
    try:
        with pytest.raises(Corrupt):
            store.get(project, _id(artifact))
    finally:
        with owner.begin() as connection:
            connection.execute(change, {"a": artifact, "p": project})
            connection.execute(
                text(f"ALTER TABLE release_decisions ADD CONSTRAINT {rule} CHECK ({condition})")
            )
            connection.execute(
                text(
                    "ALTER TABLE release_decisions"
                    " ENABLE ALWAYS TRIGGER release_decisions_append_only"
                )
            )
    assert store.get(project, _id(artifact)) is not None


def test_the_largest_artifact(engine: Engine, project: str) -> None:
    store, artifact = DecisionStore(engine), _artifact(project)
    room = MAX_ARTIFACT_BYTES - len(artifact.encode())
    with pytest.raises(DecisionRefused, match="larger"):
        store.add(artifact + " " * (room + 1))
    assert store.add(artifact + " " * room)
