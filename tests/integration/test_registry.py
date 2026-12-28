"""Registered versions in PostgreSQL (gate P6-1, ADR-0022 D1 to D3)."""

import hashlib
import secrets
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from driftwatch_core.settings import load_settings
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.evaluations import WriteFailed
from driftwatch_ingest.registry import Corrupt, NotRegistrable, Registry, read_version
from driftwatch_ingest.store import MAX_CONTENT_BYTES
from sqlalchemy import Engine, text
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
    return f"registry-{secrets.token_hex(6)}"


def test_the_registry_numbers_the_versions(engine: Engine, project: str) -> None:
    registry = Registry(engine)
    first, new = registry.register(project, "prompt", "answer", '{"system":"one"}')
    assert (first.version, new) == (1, True)
    second, new = registry.register(project, "prompt", "answer", '{"system":"two"}')
    assert (second.version, new) == (2, True)
    again, new = registry.register(project, "prompt", "answer", '{"system":"one"}')
    assert (again, new) == (first, False)
    assert registry.get(project, "prompt", "answer", 1) == first
    assert registry.get(project, "prompt", "answer", 2) == second
    # Another kind or name counts for itself.
    assert registry.register(project, "model", "answer", '{"system":"one"}')[0].version == 1
    assert registry.register(project, "prompt", "Answer", '{"system":"one"}')[0].version == 1


def test_an_unknown_version_and_one_of_another_project_look_the_same(
    engine: Engine, project: str
) -> None:
    registry = Registry(engine)
    registry.register(project, "prompt", "answer", "{}")
    other = f"{project}-b"
    assert registry.get(other, "prompt", "answer", 1) is None
    assert registry.get(project, "prompt", "answer", 2) is None
    assert registry.get(project, "prompt", "nothing", 1) is None
    # The same name in two projects: two contents, each with the number 1.
    mine = registry.register(other, "prompt", "answer", '{"other":1}')[0]
    assert mine.version == 1
    found = registry.get(project, "prompt", "answer", 1)
    assert found is not None
    assert found.content == "{}"


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE registry_versions SET content = '{}' WHERE project_id = :p",
        "UPDATE registry_versions SET created_at = now() WHERE project_id = :p",
        "DELETE FROM registry_versions WHERE project_id = :p",
        "TRUNCATE registry_versions",
        "INSERT INTO registry_versions (project_id, kind, name, version, content, content_sha256)"
        " SELECT project_id, kind, name, version, 'x', encode(sha256('x'), 'hex')"
        " FROM registry_versions WHERE project_id = :p"
        " ON CONFLICT (project_id, kind, name, version) DO UPDATE SET content = 'x'",
    ],
)
def test_sql_cannot_change_a_version(
    engine: Engine, owner: Engine, project: str, statement: str
) -> None:
    """The application has no right to it; for the owner of the table the trigger says no."""
    registry = Registry(engine)
    kept = registry.register(project, "prompt", "answer", '{"a":1}')[0]
    values = {"p": project} if ":p" in statement else {}
    with pytest.raises(ProgrammingError, match="permission denied"), engine.begin() as connection:
        connection.execute(text(statement), values)
    with pytest.raises(IntegrityError, match="append only"), owner.begin() as connection:
        connection.execute(text(statement), values)
    assert registry.get(project, "prompt", "answer", 1) == kept


@pytest.mark.parametrize(
    ("kind", "version", "content", "sha256", "rule"),
    [
        ("prompt", 1, "{}", "0" * 64, "ck_registry_versions_hash"),
        ("other", 1, "{}", None, "ck_registry_versions_kind"),
        ("prompt", 0, "{}", None, "ck_registry_versions_version"),
        ("prompt", 1, "x" * (MAX_CONTENT_BYTES + 1), None, "ck_registry_versions_size"),
    ],
)
def test_the_database_checks_a_row_itself(
    engine: Engine,
    project: str,
    kind: str,
    version: int,
    content: str,
    sha256: str | None,
    rule: str,
) -> None:
    Registry(engine).register(project, "prompt", "first", "{}")
    row = {
        "p": project,
        "k": kind,
        "v": version,
        "c": content,
        "s": sha256 or hashlib.sha256(content.encode()).hexdigest(),
    }
    with pytest.raises(IntegrityError, match=rule), engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO registry_versions"
                " (project_id, kind, name, version, content, content_sha256)"
                " VALUES (:p, :k, 'n', :v, :c, :s)"
            ),
            row,
        )


def test_the_size_limit_counts_bytes(engine: Engine, project: str) -> None:
    registry = Registry(engine)
    for size in (MAX_CONTENT_BYTES - 1, MAX_CONTENT_BYTES):
        assert registry.register(project, "prompt", "long", "x" * size)[1]
    for content in ("x" * (MAX_CONTENT_BYTES + 1), "é" * (MAX_CONTENT_BYTES // 2 + 1)):
        with pytest.raises(NotRegistrable, match="larger"):
            registry.register(project, "prompt", "long", content)


@pytest.mark.parametrize("content", ["a\0b", "half \ud800"])
def test_text_that_postgresql_cannot_keep_is_refused(
    engine: Engine, project: str, content: str
) -> None:
    with pytest.raises(NotRegistrable, match="not valid text"):
        Registry(engine).register(project, "prompt", "n", content)


def test_an_unknown_kind_is_refused(engine: Engine, project: str) -> None:
    with pytest.raises(NotRegistrable, match="kind"):
        Registry(engine).register(project, "dataset", "n", "{}")


def test_registrations_at_the_same_time_take_turns(engine: Engine, project: str) -> None:
    registry = Registry(engine)
    contents = [f'{{"n":{n % 4}}}' for n in range(16)]
    with ThreadPoolExecutor(8) as pool:
        made = list(
            pool.map(lambda content: registry.register(project, "prompt", "n", content), contents)
        )
    assert sorted(version.version for version, new in made if new) == [1, 2, 3, 4]
    assert len({(version.content, version.version) for version, _ in made}) == 4


def test_a_row_changed_behind_the_triggers_is_found(
    engine: Engine, owner: Engine, project: str
) -> None:
    """The owner of the database can switch a trigger off and drop a rule. The hash tells.

    All in one transaction that is taken back."""
    Registry(engine).register(project, "prompt", "n", '{"a":1}')
    with owner.connect() as connection:
        outer = connection.begin()
        connection.execute(text("ALTER TABLE registry_versions DISABLE TRIGGER USER"))
        connection.execute(
            text("ALTER TABLE registry_versions DROP CONSTRAINT ck_registry_versions_hash")
        )
        connection.execute(
            text("UPDATE registry_versions SET content = :c WHERE project_id = :p"),
            {"p": project, "c": '{"a":2}'},
        )
        try:
            with pytest.raises(Corrupt):
                read_version(connection, project, "prompt", "n", 1)
        finally:
            outer.rollback()
    kept = Registry(engine).get(project, "prompt", "n", 1)
    assert kept is not None
    assert kept.content == '{"a":1}'


def test_an_unreachable_database_gives_a_name_only(
    stack: Stack, engine: Engine, project: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DRIFTWATCH_DATABASE_PASSWORD", secrets.token_urlsafe(24))
    wrong = make_engine(load_settings(env_file=None))
    try:
        with pytest.raises(WriteFailed) as failure:
            Registry(wrong).register(project, "prompt", "n", "{}")
    finally:
        wrong.dispose()
    assert str(failure.value) == "OperationalError"
