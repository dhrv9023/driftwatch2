"""The application's own database role, and what it cannot do (audit finding F1; P6-D26 to P6-D30).

The rows FC1 to FC9 of the traceability matrix. The scratch databases are inside the throwaway
stack of the test session and have a role of their own, so nothing here can disturb other tests.
"""

# ruff: noqa: S608 - the statements are constants of this file; no text from outside is in them.

import json
import os
import secrets
import subprocess
import sys
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from driftwatch_core.settings import ConfigurationError, Settings, load_settings
from driftwatch_ingest import roles
from driftwatch_ingest.connections import make_engine, make_owner_engine
from driftwatch_ingest.evaluations import WriteFailed
from driftwatch_ingest.queries import make_query_engine
from driftwatch_ingest.registry import Registry
from driftwatch_sample_rag.store import make_engine as make_sample_engine
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError, OperationalError
from stack import ROOT, Stack

pytestmark = pytest.mark.integration

_DENIED = "42501"  # insufficient_privilege
_TWICE = "23505"  # unique_violation


@pytest.fixture
def app(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    for name, value in stack.settings_env().items():
        monkeypatch.setenv(name, value)
    built = make_engine(load_settings(env_file=None))
    yield built
    built.dispose()


class Scratch:
    """An empty database of its own with an application role of its own."""

    def __init__(self, stack: Stack) -> None:
        mark = secrets.token_hex(4)
        self.name, self.role = f"scratch_{mark}", f"app_{mark}"
        self.stack = stack
        self.password = secrets.token_urlsafe(24)
        stack.psql(f"CREATE DATABASE {self.name}")

    def env(self, **more: str) -> dict[str, str]:
        own = {
            "DRIFTWATCH_DATABASE_NAME": self.name,
            "DRIFTWATCH_DATABASE_USER": self.role,
            "DRIFTWATCH_DATABASE_PASSWORD": self.password,
        }
        return self.stack.owner_env() | own | more

    def settings(self, **more: str) -> Settings:
        with pytest.MonkeyPatch.context() as patch:
            for name, value in self.env(**more).items():
                patch.setenv(name, value)
            return load_settings(env_file=None)

    def alembic(self, *args: str, **more: str) -> subprocess.CompletedProcess[str]:
        kept = {k: v for k, v in os.environ.items() if not k.startswith("DRIFTWATCH_")}
        return subprocess.run(  # noqa: S603 - fixed program, arguments of this file
            [sys.executable, "-m", "alembic", *args],
            cwd=ROOT,
            env=kept | self.env(**more),
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    def upgrade(self, revision: str = "head") -> None:
        assert self.alembic("upgrade", revision).returncode == 0

    def check_registry(self, *args: str | Path) -> subprocess.CompletedProcess[str]:
        kept = {k: v for k, v in os.environ.items() if not k.startswith("DRIFTWATCH_")}
        env = self.env()
        env.pop("DRIFTWATCH_DATABASE_OWNER_PASSWORD")  # The command must not need it.
        return subprocess.run(  # noqa: S603 - fixed program, arguments of this file
            [sys.executable, "scripts/check_registry.py", *map(str, args)],
            cwd=ROOT,
            env=kept | env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    def close(self) -> None:
        self.stack.psql(f"DROP DATABASE {self.name} WITH (FORCE)")
        self.stack.psql(f"DROP ROLE IF EXISTS {self.role}")


@pytest.fixture
def scratch(stack: Stack) -> Iterator[Scratch]:
    made = Scratch(stack)
    yield made
    made.close()


def _state(error: DBAPIError) -> str | None:
    found = getattr(error.orig, "sqlstate", None)
    return found if isinstance(found, str) else None


# ----- what the application cannot do

_CONTENT = "content = 'x', content_sha256 = encode(sha256('x'), 'hex')"


@pytest.mark.parametrize("table", ["registry_versions", "release_runs", "release_decisions"])
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE {t} SET project_id = project_id",
        "DELETE FROM {t}",
        "TRUNCATE {t}",
        "ALTER TABLE {t} ADD COLUMN more text",
        "ALTER TABLE {t} DISABLE TRIGGER USER",
        "ALTER TABLE {t} OWNER TO CURRENT_USER",
        "DROP TRIGGER {t}_append_only ON {t}",
        "CREATE TRIGGER mine BEFORE INSERT ON {t} FOR EACH ROW EXECUTE FUNCTION refuse_change()",
        "CREATE RULE mine AS ON INSERT TO {t} DO INSTEAD NOTHING",
        "DROP TABLE {t}",
        "COPY {t} FROM '/tmp/rows'",
        "COPY {t} TO '/tmp/rows'",
        "COPY {t} FROM PROGRAM 'true'",
        "SET LOCAL session_replication_role = replica; UPDATE {t} SET project_id = project_id",
        "SELECT * FROM {t} FOR UPDATE",
    ],
)
def test_the_application_cannot_change_an_append_only_table(
    app: Engine, table: str, statement: str
) -> None:
    with pytest.raises(DBAPIError) as caught, app.begin() as connection:
        connection.exec_driver_sql(statement.format(t=table))
    assert _state(caught.value) == _DENIED


@pytest.mark.parametrize(
    "statement",
    [
        f"UPDATE registry_versions SET {_CONTENT}",
        "SET session_replication_role = replica",
        "SET ROLE driftwatch",
        "SET SESSION AUTHORIZATION driftwatch",
        "CREATE ROLE another",
        "ALTER ROLE CURRENT_USER SUPERUSER",
        "ALTER ROLE CURRENT_USER BYPASSRLS",
        "GRANT driftwatch TO CURRENT_USER",
        "GRANT pg_write_server_files TO CURRENT_USER",
        "CREATE SCHEMA mine",
        "CREATE TABLE public.mine (a int)",
        "CREATE TEMPORARY TABLE mine (a int)",
        "CREATE EXTENSION file_fdw",
        "CREATE OR REPLACE FUNCTION public.refuse_change() RETURNS trigger LANGUAGE plpgsql"
        " AS 'BEGIN RETURN NEW; END'",
        "ALTER FUNCTION public.refuse_change() RENAME TO other",
        "CREATE FUNCTION public.mine() RETURNS void LANGUAGE sql SECURITY DEFINER"
        " AS 'UPDATE registry_versions SET version = 9'",
        "CREATE FUNCTION pg_temp.mine() RETURNS void LANGUAGE sql"
        " AS 'UPDATE registry_versions SET version = 9'",
        "DO $$ BEGIN EXECUTE 'UPDATE registry_versions SET version = 9'; END $$",
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT lo_import('/etc/passwd')",
        "SELECT lo_export(0, '/tmp/x')",
        "DELETE FROM projects",
        "UPDATE projects SET project_id = project_id",
        "DELETE FROM request_observations",
        "UPDATE request_observations SET project_id = project_id",
        "UPDATE evaluation_runs SET project_id = project_id",
        "DELETE FROM evaluation_results",
        "UPDATE evaluation_results SET state = state",
        "UPDATE evaluation_cases SET case_id = case_id",
        "UPDATE alembic_version SET version_num = '0001'",
    ],
)
def test_the_application_cannot_get_more_power(app: Engine, statement: str) -> None:
    with pytest.raises(DBAPIError) as caught, app.begin() as connection:
        connection.exec_driver_sql(statement)
    assert _state(caught.value) == _DENIED


def test_the_application_cannot_give_itself_a_right(app: Engine) -> None:
    """PostgreSQL answers such a GRANT with a warning only, so the effect is what counts."""
    may = "SELECT has_table_privilege('registry_versions', 'UPDATE, DELETE, TRUNCATE, TRIGGER')"
    with app.begin() as connection:
        connection.exec_driver_sql("GRANT ALL ON registry_versions TO CURRENT_USER")
        connection.exec_driver_sql("GRANT ALL ON registry_versions TO PUBLIC")
        assert connection.scalar(text(may)) is False


def test_the_application_cannot_make_a_database(app: Engine) -> None:
    with (
        app.connect().execution_options(isolation_level="AUTOCOMMIT") as connection,
        pytest.raises(DBAPIError) as caught,
    ):
        connection.exec_driver_sql("CREATE DATABASE another")
    assert _state(caught.value) == _DENIED


def test_a_second_row_with_the_same_id_is_refused(app: Engine) -> None:
    project = f"roles-{secrets.token_hex(6)}"
    kept = Registry(app).register(project, "prompt", "answer", '{"a":1}')[0]
    with pytest.raises(DBAPIError) as caught, app.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO registry_versions"
                " (project_id, kind, name, version, content, content_sha256)"
                " VALUES (:p, 'prompt', 'answer', 1, 'x', encode(sha256('x'), 'hex'))"
            ),
            {"p": project},
        )
    assert _state(caught.value) == _TWICE
    assert Registry(app).get(project, "prompt", "answer", 1) == kept


def test_the_role_has_exactly_the_listed_rights(app: Engine) -> None:
    """Read from PostgreSQL itself, so a right given by hand or by a later migration is seen."""
    with app.connect() as connection:
        tables = connection.execute(
            text(
                "SELECT table_schema || '.' || table_name AS name, privilege_type AS what"
                " FROM information_schema.role_table_grants WHERE grantee = current_user"
                " AND table_schema <> 'detection'"  # test_detection_store.py looks after it.
            )
        ).all()
        columns = connection.execute(
            text(
                "SELECT table_schema || '.' || table_name AS name, column_name AS what"
                " FROM information_schema.role_column_grants"
                " WHERE grantee = current_user AND privilege_type = 'UPDATE'"
                " AND table_schema <> 'detection'"
            )
        ).all()
    found: dict[str, set[str]] = {}
    for name, what in tables:
        found.setdefault(name, set()).add(what)
    assert found == {name: {"SELECT", "INSERT"} for name in roles.RIGHTS}
    assert {(name, what) for name, what in columns} == {
        ("public.request_observations", "content"),
        ("public.evaluation_runs", "state"),
        ("public.evaluation_runs", "finished_at"),
        ("public.evaluation_runs", "results_sha256"),
    }


def test_every_table_that_nobody_may_change_has_a_trigger_that_always_fires(stack: Stack) -> None:
    found = stack.psql(
        "SELECT tgrelid::regclass, tgenabled FROM pg_trigger"
        " WHERE tgname LIKE '%\\_append\\_only' ORDER BY 1"
    )
    assert sorted(found.splitlines()) == [
        "registry_versions|A",
        "release_decisions|A",
        "release_runs|A",
    ]


# ----- setting the role up


def test_the_role_is_set_up_twice_without_a_change(scratch: Scratch) -> None:
    scratch.upgrade()
    rights = (
        "SELECT string_agg(relname || relacl::text, ' ' ORDER BY relname) FROM pg_class"
        " WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'"
    )
    settings = scratch.settings()
    owner = make_owner_engine(settings)
    try:
        with owner.connect() as connection:
            before = connection.scalar(text(rights))
        scratch.upgrade()
        with owner.connect() as connection:
            assert connection.scalar(text(rights)) == before
    finally:
        owner.dispose()
    _registers(settings)


def _registers(settings: Settings) -> None:
    engine = make_engine(settings)
    try:
        assert Registry(engine).register("p", "prompt", secrets.token_hex(4), "{}")[1]
    finally:
        engine.dispose()


def test_two_migrations_at_the_same_time_take_turns(scratch: Scratch) -> None:
    scratch.upgrade()
    with ThreadPoolExecutor(3) as pool:
        codes = list(pool.map(lambda _: scratch.alembic("upgrade", "head").returncode, range(3)))
    assert codes == [0, 0, 0]
    _registers(scratch.settings())


def test_a_database_from_before_the_roles_keeps_its_rows(scratch: Scratch) -> None:
    """As in an old Compose volume: the tables are there, their owner is the superuser."""
    scratch.upgrade("0006")
    settings = scratch.settings()
    engine = make_engine(settings)
    kept = Registry(engine).register("old", "prompt", "answer", '{"a":1}')[0]
    engine.dispose()
    owner = make_owner_engine(settings)
    with owner.begin() as connection:
        connection.exec_driver_sql(f"DROP OWNED BY {scratch.role}")
        connection.exec_driver_sql(f"DROP ROLE {scratch.role}")
    owner.dispose()
    scratch.upgrade()
    engine = make_engine(settings)
    assert Registry(engine).get("old", "prompt", "answer", 1) == kept
    engine.dispose()
    # Down and up again: the older schema has its rights too.
    assert scratch.alembic("downgrade", "0005").returncode == 0
    scratch.upgrade()
    _registers(settings)


def test_a_role_with_too_much_power_is_corrected(scratch: Scratch) -> None:
    scratch.stack.psql(
        f"CREATE ROLE {scratch.role} SUPERUSER CREATEDB CREATEROLE BYPASSRLS REPLICATION"
    )
    scratch.upgrade()
    _registers(scratch.settings())
    found = scratch.stack.psql(
        "SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls, rolreplication"
        f" FROM pg_roles WHERE rolname = '{scratch.role}'"
    )
    assert found == "f|f|f|f|f"


def test_a_role_that_is_in_another_role_stops_the_migration(scratch: Scratch) -> None:
    """Taking it out of a role that somebody put it in is not for a migration to decide."""
    scratch.stack.psql(f"CREATE ROLE {scratch.role}")
    scratch.stack.psql(f"GRANT pg_write_all_data TO {scratch.role}")
    made = scratch.alembic("upgrade", "head")
    assert made.returncode != 0
    assert "TooMuchPower" in made.stderr
    left = "SELECT to_regclass('public.projects') IS NULL"
    owner = make_owner_engine(scratch.settings())
    with owner.connect() as connection:
        assert connection.scalar(text(left)) is True  # The whole migration was taken back.
    owner.dispose()
    assert scratch.password not in made.stdout + made.stderr


def test_a_new_password_is_taken_over_and_never_sent_as_text(scratch: Scratch) -> None:
    scratch.upgrade()
    old = scratch.settings()
    scratch.password = secrets.token_urlsafe(24)
    # Without this the server logs no statement, and nothing could be found in its log.
    scratch.stack.psql(f"ALTER DATABASE {scratch.name} SET log_statement = 'all'")
    scratch.upgrade()
    _registers(scratch.settings())
    engine = make_engine(old)
    with pytest.raises(OperationalError):
        engine.connect()
    engine.dispose()
    logs = scratch.stack.compose("logs", "postgres")
    assert f'ALTER ROLE "{scratch.role}" WITH LOGIN' in logs
    assert scratch.password not in logs
    stored = scratch.stack.psql(
        f"SELECT left(rolpassword, 14) FROM pg_authid WHERE rolname = '{scratch.role}'"
    )
    assert stored == "SCRAM-SHA-256$"


# ----- the owner's role at the wrong place


@pytest.mark.parametrize("make", [make_engine, make_query_engine, make_sample_engine])
def test_the_application_refuses_to_run_with_a_powerful_role(
    stack: Stack, monkeypatch: pytest.MonkeyPatch, make: Callable[[Settings], Engine]
) -> None:
    changed = {
        "DRIFTWATCH_DATABASE_USER": "driftwatch",
        "DRIFTWATCH_DATABASE_OWNER_USER": "somebody_else",
        "DRIFTWATCH_DATABASE_PASSWORD": stack.owner_password,
    }
    for name, value in (stack.settings_env() | changed).items():
        monkeypatch.setenv(name, value)
    engine = make(load_settings(env_file=None))
    try:
        with pytest.raises(OperationalError, match="too much power"):
            engine.connect()
        if make is make_engine:
            with pytest.raises(WriteFailed):
                Registry(engine).register("p", "prompt", "n", "{}")
    finally:
        engine.dispose()


def test_a_right_that_was_given_by_hand_is_found_at_the_next_connection(scratch: Scratch) -> None:
    scratch.upgrade()
    settings = scratch.settings()
    owner = make_owner_engine(settings)
    with owner.begin() as connection:
        connection.exec_driver_sql(f"GRANT UPDATE (content) ON registry_versions TO {scratch.role}")
    engine = make_engine(settings)
    with pytest.raises(OperationalError, match="too much power"):
        engine.connect()
    engine.dispose()
    owner.dispose()
    scratch.upgrade()  # Sets the rights again.
    _registers(settings)


def test_the_services_do_not_get_the_password_of_the_owner(stack: Stack) -> None:
    every = ("--profile", "sample", "--profile", "observe")
    services = json.loads(stack.compose(*every, "config", "--format", "json"))["services"]
    assert {"api", "worker", "migrate", "postgres", "sample-app"} <= set(services)
    having = {
        name
        for name, service in services.items()
        if stack.owner_password in (service.get("environment") or {}).values()
    }
    assert having == {"postgres", "migrate"}


def test_the_same_role_or_password_twice_is_a_configuration_error(scratch: Scratch) -> None:
    with pytest.raises(ConfigurationError):
        scratch.settings(DRIFTWATCH_DATABASE_USER="driftwatch")
    with pytest.raises(ConfigurationError):
        scratch.settings(DRIFTWATCH_DATABASE_PASSWORD=scratch.stack.owner_password)


# ----- the audit's attack, and the command that finds what a role cannot prevent


def test_before_the_fix_a_version_and_its_hash_could_be_rewritten(scratch: Scratch) -> None:
    """The attack of audit finding F1 on the schema and the role as they were at 1df3e98."""
    scratch.upgrade("0006")
    owner = make_owner_engine(scratch.settings())
    registry = Registry(owner)
    registry.register("p", "prompt", "answer", '{"a":1}')
    attack = (
        "SET LOCAL session_replication_role = replica;"
        f"UPDATE registry_versions SET {_CONTENT} WHERE project_id = 'p'"
    )
    with owner.begin() as connection:
        connection.exec_driver_sql(attack)
    changed = registry.get("p", "prompt", "answer", 1)
    assert changed is not None
    assert changed.content == "x"  # Rewritten, and no read noticed it.
    scratch.upgrade()
    # Now the trigger fires for the owner too, and the application has no right to begin with.
    with pytest.raises(DBAPIError, match="append only"), owner.begin() as connection:
        connection.exec_driver_sql(attack)
    owner.dispose()
    engine = make_engine(scratch.settings())
    with pytest.raises(DBAPIError, match="permission denied"), engine.begin() as connection:
        connection.exec_driver_sql(attack)
    engine.dispose()


def test_the_command_finds_a_version_that_the_owner_wrote_anew(
    scratch: Scratch, tmp_path: Path
) -> None:
    scratch.upgrade()
    settings = scratch.settings()
    engine, owner = make_engine(settings), make_owner_engine(settings)
    Registry(engine).register("p", "prompt", "answer", '{"a":1}')
    kept = tmp_path / "registry.json"
    made = scratch.check_registry("--write", kept)
    assert (made.returncode, "0 mistakes" in made.stdout) == (0, True)
    # A new version is no mistake.
    Registry(engine).register("p", "prompt", "answer", '{"a":2}')
    assert scratch.check_registry("--expect", kept).returncode == 0
    with owner.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE registry_versions DISABLE TRIGGER USER")
        connection.exec_driver_sql(f"UPDATE registry_versions SET {_CONTENT} WHERE version = 1")
        connection.exec_driver_sql(
            "ALTER TABLE registry_versions ENABLE ALWAYS TRIGGER registry_versions_append_only"
        )
    # Honest limit: every hash in the database fits again, so only the listing tells.
    assert scratch.check_registry().returncode == 0
    found = scratch.check_registry("--expect", kept)
    assert found.returncode == 1
    assert "p: prompt answer@1: has other content since the listing" in found.stdout
    # Without its hash the change is found by itself.
    with owner.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE registry_versions DISABLE TRIGGER USER")
        connection.exec_driver_sql(
            "ALTER TABLE registry_versions DROP CONSTRAINT ck_registry_versions_hash"
        )
        connection.exec_driver_sql("UPDATE registry_versions SET content = 'y' WHERE version = 2")
    found = scratch.check_registry()
    assert found.returncode == 1
    assert "p: prompt answer@2: does not match its hash" in found.stdout
    with owner.begin() as connection:
        connection.exec_driver_sql("DELETE FROM registry_versions")
    assert "answer@1: is gone since the listing" in scratch.check_registry("--expect", kept).stdout
    kept.write_text(kept.read_text(encoding="utf-8").replace("answer", "other"), encoding="utf-8")
    assert scratch.check_registry("--expect", kept).returncode == 2
    engine.dispose()
    owner.dispose()
