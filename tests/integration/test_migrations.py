"""The migrations: up and down on a clean database, and the same tables as the code
(ADR-0018 D15, gate P2-12)."""

from collections.abc import Iterator

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from driftwatch_core.settings import load_settings
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.store import metadata
from sqlalchemy import Engine, inspect
from stack import Stack

pytestmark = pytest.mark.integration


@pytest.fixture
def engine(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    for name, value in stack.settings_env().items():
        monkeypatch.setenv(name, value)
    built = make_engine(load_settings(env_file=None))
    yield built
    built.dispose()


def _alembic(stack: Stack, *args: str) -> None:
    stack.compose("run", "--rm", "--no-deps", "migrate", "alembic", *args)


def test_the_tables_match_the_code(engine: Engine) -> None:
    with engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), metadata)
    assert differences == []


def test_the_indexes_cover_the_planned_queries(engine: Engine) -> None:
    indexes = {
        index["name"]: index["column_names"]
        for index in inspect(engine).get_indexes("request_observations")
        if "duplicates_constraint" not in index  # The unique constraint's own index.
    }
    assert indexes == {
        "ix_request_observations_project_time": ["project_id", "occurred_at"],
        "ix_request_observations_time": ["occurred_at"],
        "ix_request_observations_request": ["request_id"],
        "ix_request_observations_trace": ["trace_id"],
        "ix_request_observations_model_time": ["model_version_id", "occurred_at"],
        "ix_request_observations_prompt_time": ["prompt_version_id", "occurred_at"],
    }
    unique = inspect(engine).get_unique_constraints("request_observations")
    assert [c["column_names"] for c in unique] == [["event_id"]]


def test_down_then_up_on_the_database(stack: Stack) -> None:
    _alembic(stack, "downgrade", "base")
    assert (
        stack.psql(
            "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'"
            " AND table_name <> 'alembic_version'"
        )
        == "0"
    )
    # 0002: the sample schema and the extension are gone as well.
    assert stack.psql("SELECT count(*) FROM pg_namespace WHERE nspname = 'sample_rag'") == "0"
    assert stack.psql("SELECT count(*) FROM pg_extension WHERE extname = 'vector'") == "0"
    _alembic(stack, "upgrade", "head")
    assert stack.psql("SELECT version_num FROM alembic_version") == "0006"


INSERT_THREE_FORMS = """
INSERT INTO projects (project_id) VALUES ('migration-0003');
INSERT INTO request_observations (event_id, project_id, event_type, occurred_at, received_at,
    request_id, environment, operation, status, content)
SELECT gen_random_uuid(), 'migration-0003', 'request', now(), now(), 'r', 'test', 'o', 'success', c
FROM (VALUES ('null'::jsonb), (NULL), ('{"input_text": "kept"}')) AS forms (c)
"""
COUNT_FORMS = """
SELECT count(*) FILTER (WHERE content IS NULL),
       count(*) FILTER (WHERE content = 'null'::jsonb),
       count(*) FILTER (WHERE content ->> 'input_text' = 'kept')
FROM request_observations WHERE project_id = 'migration-0003'
"""
REMOVE_THEM = """
DELETE FROM request_observations WHERE project_id = 'migration-0003';
DELETE FROM projects WHERE project_id = 'migration-0003'
"""


def test_0003_leaves_one_form_of_no_content(stack: Stack) -> None:
    """JSON null becomes SQL NULL, captured content stays, and going down changes nothing."""
    _alembic(stack, "downgrade", "0002")
    stack.psql(INSERT_THREE_FORMS)
    assert stack.psql(COUNT_FORMS) == "1|1|1"
    for direction, target in (("upgrade", "head"), ("downgrade", "0002"), ("upgrade", "head")):
        _alembic(stack, direction, target)
        assert stack.psql(COUNT_FORMS) == "2|0|1"
    stack.psql(REMOVE_THEM)


ADDED_BY_0004 = """
SELECT count(*) FROM information_schema.columns WHERE table_name = 'request_observations'
    AND (column_name LIKE 'estimated\\_%' OR column_name LIKE 'billed\\_%')
"""


def test_0004_adds_columns_and_keeps_every_row(stack: Stack) -> None:
    """Contract 1.1: up adds five empty columns; down removes them and keeps the events."""
    _alembic(stack, "downgrade", "0003")
    assert stack.psql(ADDED_BY_0004) == "0"
    stack.psql(INSERT_THREE_FORMS)
    _alembic(stack, "upgrade", "0004")
    assert stack.psql(ADDED_BY_0004) == "5"
    rows = "SELECT count(*) FROM request_observations WHERE project_id = 'migration-0003'"
    assert stack.psql(f"{rows} AND billed_cost_amount IS NULL") == "3"
    stack.psql(
        "UPDATE request_observations SET billed_cost_amount = 999999999999.999999999999,"
        " billed_cost_currency = 'USD' WHERE project_id = 'migration-0003'"
    )
    _alembic(stack, "downgrade", "0003")
    assert (stack.psql(ADDED_BY_0004), stack.psql(rows)) == ("0", "3")
    _alembic(stack, "upgrade", "head")
    stack.psql(REMOVE_THEM)


def test_0005_adds_the_evaluation_tables_and_keeps_every_event(stack: Stack) -> None:
    """Down loses the stored runs, as the migration says, and nothing else."""
    tables = "SELECT count(*) FROM information_schema.tables WHERE table_name LIKE 'evaluation\\_%'"
    stack.psql(INSERT_THREE_FORMS)
    assert stack.psql(tables) == "4"
    _alembic(stack, "downgrade", "0004")
    rows = "SELECT count(*) FROM request_observations WHERE project_id = 'migration-0003'"
    assert (stack.psql(tables), stack.psql(rows)) == ("0", "3")
    _alembic(stack, "upgrade", "head")
    assert (stack.psql(tables), stack.psql(rows)) == ("4", "3")
    stack.psql(REMOVE_THEM)


def test_0006_adds_the_release_tables_and_keeps_everything_else(stack: Stack) -> None:
    """Down loses the versions and decisions, as the migration says, and the function with them."""
    tables = (
        "SELECT count(*) FROM information_schema.tables"
        " WHERE table_name IN ('registry_versions', 'release_decisions')"
    )
    function = "SELECT count(*) FROM pg_proc WHERE proname = 'refuse_change'"
    triggers = "SELECT count(*) FROM pg_trigger WHERE tgname LIKE '%\\_append\\_only'"
    others = "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"
    rows = "SELECT count(*) FROM request_observations WHERE project_id = 'migration-0003'"
    stack.psql(INSERT_THREE_FORMS)
    all_tables = int(stack.psql(others))
    assert [stack.psql(sql) for sql in (tables, function, triggers)] == ["2", "1", "3"]
    _alembic(stack, "downgrade", "0005")
    assert [stack.psql(sql) for sql in (tables, function, triggers)] == ["0", "0", "0"]
    assert int(stack.psql(others)) == all_tables - 3  # Also release_runs of 0007.
    _alembic(stack, "upgrade", "head")
    assert [stack.psql(sql) for sql in (tables, function, triggers)] == ["2", "1", "3"]
    assert stack.psql(rows) == "3"
    stack.psql(REMOVE_THEM)
