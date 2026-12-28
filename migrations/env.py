"""Alembic environment. Connection details come from settings; a migration runs online only.

It connects as the owner of the tables. After every migration, in the same transaction, the role
of the application is set up again (P6-D27).
"""

from alembic import context
from driftwatch_core.settings import load_settings
from driftwatch_ingest import roles
from driftwatch_ingest.connections import make_owner_engine
from driftwatch_ingest.store import metadata

if context.is_offline_mode():
    raise SystemExit("offline migrations are not supported; run against a database")

connectable = context.config.attributes.get("connection")
if connectable is None:
    settings = load_settings()
    engine = make_owner_engine(settings)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
            roles.apply(connection, settings)
    engine.dispose()
else:
    context.configure(connection=connectable, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
