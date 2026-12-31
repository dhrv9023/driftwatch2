"""Throwaway databases with a virtual clock for benchmark runs (P7-D3, P7-D4).

Every database is made here, on the configured PostgreSQL server, and removed again. The user's
own database is not opened. The production store reads the time with ``clock_timestamp()`` and
``now()``; in these databases a schema that comes first on the search path has functions of those
names, which give the time of the run. No production file knows of it.
"""

import os
import secrets
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from driftwatch_core.settings import Settings
from driftwatch_evaluations.files import Refused
from driftwatch_ingest.connections import make_owner_engine
from driftwatch_ingest.detection_store import make_detector_engine
from pydantic import SecretStr
from sqlalchemy import Connection, Engine, event, text
from sqlalchemy.exc import DBAPIError

PREFIX: Final = "dwbench_"
CLOCK: Final = "benchmark_clock"
RESTART_S: Final = 60.0  # How long a restart of PostgreSQL is waited for.
_ENV: Final = "DRIFTWATCH_DATABASE_"


class SetupFailed(Exception):
    """The throwaway database could not be made. The message is a fixed text."""


class VirtualTime:
    """The clock of one run. It never goes back."""

    def __init__(self, start: datetime) -> None:
        self._now = start

    def now(self) -> datetime:
        return self._now

    def move_to(self, moment: datetime) -> None:
        if moment < self._now:
            raise ValueError("a virtual clock cannot go back")
        self._now = moment


class Server:
    """The template of a benchmark, its role, and one database for each run."""

    def __init__(self, settings: Settings, root: Path) -> None:
        self._root = root
        self.mark = f"{PREFIX}{secrets.token_hex(5)}"
        self._given = settings
        self._admin = make_owner_engine(settings).execution_options(isolation_level="AUTOCOMMIT")
        self._held: Connection | None = None
        self.settings = settings.model_copy(
            update={
                "database_name": f"{self.mark}_t",
                "database_user": self.mark,
                "database_password": SecretStr(secrets.token_urlsafe(24)),
            }
        )

    def __enter__(self) -> Server:
        try:
            # Held as long as this benchmark lives, so another one can tell it from a dead one.
            self._hold()
            self._remove_dead()
            self._create(self.settings.database_name)
            self._migrate()
            self._add_clock()
        except BaseException:
            self.close()
            raise
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        try:
            if self._held is not None:
                _remove(self._connection(), self.mark)
        finally:
            if self._held is not None:
                self._held.close()
                self._held = None
            self._admin.dispose()

    def _hold(self) -> Connection:
        found = self._admin.connect()
        found.execute(_LOCK, {"mark": self.mark})
        self._held = found
        return found

    def _connection(self) -> Connection:
        """The connection that holds the lock; a new one if PostgreSQL was restarted meanwhile."""
        if self._held is not None:
            try:
                self._held.execute(text("SELECT 1"))
                return self._held
            except DBAPIError:
                self._held.invalidate()
                self._held.close()
                self._held = None
        waited = 0.0
        while True:
            try:
                return self._hold()
            except DBAPIError:
                if waited >= RESTART_S:
                    raise
                time.sleep(1)
                waited += 1

    def _create(self, name: str, template: str | None = None) -> None:
        more = "" if template is None else f' TEMPLATE "{template}"'
        self._connection().exec_driver_sql(f'CREATE DATABASE "{name}"{more}')

    def _remove_dead(self) -> None:
        """What a benchmark that was killed left behind: nobody holds its lock any more."""
        held = self._connection()
        for mark in _marks(held):
            if mark != self.mark and held.scalar(_TRY_LOCK, {"mark": mark}):
                _remove(held, mark)
                held.execute(_UNLOCK, {"mark": mark})

    def _migrate(self) -> None:
        """The migrations of the repository, with a role that exists only for this benchmark."""
        own, owner = self.settings.database_password, self._given.database_owner_password
        assert own is not None and owner is not None  # noqa: S101 - make_owner_engine asked
        env = {k: v for k, v in os.environ.items() if not k.startswith("DRIFTWATCH_")} | {
            f"{_ENV}HOST": self._given.database_host,
            f"{_ENV}PORT": str(self._given.database_port),
            f"{_ENV}NAME": self.settings.database_name,
            f"{_ENV}USER": self.settings.database_user,
            f"{_ENV}PASSWORD": own.get_secret_value(),
            f"{_ENV}OWNER_USER": self._given.database_owner_user,
            f"{_ENV}OWNER_PASSWORD": owner.get_secret_value(),
        }
        done = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=self._root,
            env=env,
            capture_output=True,
            timeout=180,
            check=False,
        )
        if done.returncode:
            raise SetupFailed("the migrations of the throwaway database failed")

    def _add_clock(self) -> None:
        owner = make_owner_engine(self.settings)
        try:
            with owner.begin() as connection:
                connection.exec_driver_sql(f"CREATE SCHEMA {CLOCK}")
                for name in ("clock_timestamp", "now"):
                    connection.exec_driver_sql(
                        f"CREATE FUNCTION {CLOCK}.{name}() RETURNS timestamptz LANGUAGE sql STABLE"
                        " AS $$ SELECT pg_catalog.current_setting('benchmark.now')::timestamptz $$"
                    )
                connection.exec_driver_sql(f'GRANT USAGE ON SCHEMA {CLOCK} TO "{self.mark}"')
        finally:
            owner.dispose()

    def add_database(self, number: int) -> Settings:
        """A fresh copy for one run."""
        name = f"{self.mark}_{number}"
        self._create(name, self.settings.database_name)
        return self.settings.model_copy(update={"database_name": name})

    def drop_database(self, settings: Settings) -> None:
        if not settings.database_name.startswith(f"{self.mark}_"):
            raise ValueError("not a database of this benchmark")
        self._connection().exec_driver_sql(
            f'DROP DATABASE IF EXISTS "{settings.database_name}" WITH (FORCE)'
        )


_LOCK = text("SELECT pg_advisory_lock(hashtextextended(:mark, 0))")
_TRY_LOCK = text("SELECT pg_try_advisory_lock(hashtextextended(:mark, 0))")
_UNLOCK = text("SELECT pg_advisory_unlock(hashtextextended(:mark, 0))")
_NAMES = text(
    "SELECT datname FROM pg_database WHERE datname ~ :form"
    " UNION SELECT rolname FROM pg_roles WHERE rolname ~ :form"
)
_FORM: Final = f"^{PREFIX}[0-9a-f]{{10}}(_(t|[0-9]+))?$"


def _marks(connection: Connection) -> list[str]:
    names = connection.scalars(_NAMES, {"form": _FORM})
    return sorted({"_".join(name.split("_")[:2]) for name in names})


def _remove(connection: Connection, mark: str) -> None:
    """Only names of the exact form that this module makes."""
    names = connection.scalars(_NAMES, {"form": _FORM}).all()
    for name in names:
        if name.startswith(f"{mark}_"):
            connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    if mark in names:
        connection.exec_driver_sql(f'DROP ROLE IF EXISTS "{mark}"')


@contextmanager
def virtual_engine(settings: Settings, clock: VirtualTime) -> Iterator[Engine]:
    """The engine of the production runner, on which every transaction sees the time of the run."""
    if not settings.database_name.startswith(PREFIX):
        raise Refused("a virtual clock is for throwaway databases only")
    engine = make_detector_engine(settings)

    @event.listens_for(engine, "begin")
    def _begin(connection: Any) -> None:
        connection.exec_driver_sql(f"SET LOCAL search_path TO {CLOCK}, pg_catalog, public")
        connection.exec_driver_sql(
            "SELECT pg_catalog.set_config('benchmark.now', %s, true)",
            (clock.now().astimezone(UTC).isoformat(),),
        )

    try:
        yield engine
    finally:
        engine.dispose()
