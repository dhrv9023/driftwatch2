"""Alembic environment. Connection details come from settings; a migration runs online only."""

from alembic import context
from driftwatch_core.settings import load_settings
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.store import metadata

if context.is_offline_mode():
    raise SystemExit("offline migrations are not supported; run against a database")

connectable = context.config.attributes.get("connection")
if connectable is None:
    engine = make_engine(load_settings())
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
else:
    context.configure(connection=connectable, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
