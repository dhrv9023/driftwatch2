"""The database role of the application: made, corrected and given its rights (P6-D26, P6-D27).

``migrations/env.py`` calls ``apply`` after every migration, in the same transaction and as the
owner of the tables. Doing it again changes nothing. The rights are the list below and no others:
whatever the role had before is taken away first.
"""

from typing import Final

from driftwatch_core.database_role import is_powerful
from driftwatch_core.settings import Settings, require_secrets
from sqlalchemy import Connection, text

_LOCK: Final = 7_203_002  # Two migrations at the same time take turns.
_NEW: Final = "SELECT, INSERT"
# What each table needs, and nothing more. UPDATE names its columns.
RIGHTS: Final[dict[str, str]] = {
    "public.projects": _NEW,
    "public.model_versions": _NEW,
    "public.prompt_versions": _NEW,
    # Clearing captured content after its retention (ADR-0019 D17).
    "public.request_observations": f"{_NEW}, UPDATE (content)",
    "public.evaluation_datasets": _NEW,
    "public.evaluation_cases": _NEW,
    # Finishing a run (ADR-0021 D16).
    "public.evaluation_runs": f"{_NEW}, UPDATE (state, finished_at, results_sha256)",
    "public.evaluation_results": _NEW,
    # Append only: driftwatch_core.database_role.APPEND_ONLY.
    "public.registry_versions": _NEW,
    "public.release_runs": _NEW,
    "public.release_decisions": _NEW,
    "sample_rag.indexes": _NEW,
    "sample_rag.chunks": _NEW,
}


class TooMuchPower(Exception):
    """The role has rights that this module does not take away, for example through another role."""


def apply(connection: Connection, settings: Settings) -> None:
    """Needs a connection of the owner. Raises if the role is still powerful afterwards."""
    require_secrets(settings, "database_password")
    assert settings.database_password is not None  # noqa: S101 - narrowed for the type checker
    role = f'"{settings.database_user}"'  # The settings allow a plain SQL name only.
    connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _LOCK})
    known = connection.scalar(
        text("SELECT count(*) FROM pg_roles WHERE rolname = :name"),
        {"name": settings.database_user},
    )
    if not known:
        connection.exec_driver_sql(f"CREATE ROLE {role}")
    # The server gets a SCRAM verifier, never the password, so no log of it can hold the password.
    driver = connection.connection.driver_connection
    assert driver is not None  # noqa: S101 - an open connection has one
    verifier = driver.pgconn.encrypt_password(
        settings.database_password.get_secret_value().encode(),
        settings.database_user.encode(),
        b"scram-sha-256",
    ).decode()
    connection.exec_driver_sql(
        f"ALTER ROLE {role} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION"
        f" NOBYPASSRLS PASSWORD '{verifier}'"
    )
    database = connection.scalar(text("SELECT quote_ident(current_database())"))
    connection.exec_driver_sql(f"REVOKE ALL ON DATABASE {database} FROM PUBLIC, {role}")
    connection.exec_driver_sql(f"GRANT CONNECT ON DATABASE {database} TO {role}")
    for schema in ("public", "sample_rag"):
        if connection.scalar(text("SELECT to_regnamespace(:name)"), {"name": schema}) is None:
            continue
        for kind in ("TABLES", "SEQUENCES", "FUNCTIONS"):
            connection.exec_driver_sql(f"REVOKE ALL ON ALL {kind} IN SCHEMA {schema} FROM {role}")
        connection.exec_driver_sql(f"REVOKE CREATE ON SCHEMA {schema} FROM PUBLIC")
        connection.exec_driver_sql(f"REVOKE ALL ON SCHEMA {schema} FROM {role}")
        connection.exec_driver_sql(f"GRANT USAGE ON SCHEMA {schema} TO {role}")
    for table, rights in RIGHTS.items():
        # A migration down can have removed a table.
        if connection.scalar(text("SELECT to_regclass(:name)"), {"name": table}) is not None:
            connection.exec_driver_sql(f"GRANT {rights} ON {table} TO {role}")
    connection.exec_driver_sql(f"SET LOCAL ROLE {role}")
    powerful = is_powerful(driver)
    connection.exec_driver_sql("RESET ROLE")
    if powerful:
        raise TooMuchPower("the role of the application still has too much power")
