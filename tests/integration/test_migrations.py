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
    assert stack.psql("SELECT version_num FROM alembic_version") == "0002"
