"""Whether a database role has more power than the application may have (P6-D26, P6-D28).

The application must not be able to change a released version, so it must not run as a superuser
or as the owner of anything. The question is asked in SQL on a connection of the caller; this
package itself needs no database driver.
"""

from typing import Any, Final

# Nobody may change these after a row was written (migrations 0006 and 0007).
APPEND_ONLY: Final = ("registry_versions", "release_runs", "release_decisions")

# True if the current role is a superuser, may make roles or databases, goes around row security,
# may replicate, is in another role (it could take on that role's rights), owns anything (an owner
# can switch a trigger off or replace its function), or may change an append-only table.
_POWER: Final = f"""
SELECT r.rolsuper OR r.rolcreaterole OR r.rolcreatedb OR r.rolbypassrls OR r.rolreplication
    OR EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.member = r.oid)
    OR EXISTS (
        SELECT 1 FROM pg_catalog.pg_shdepend d
        WHERE d.refclassid = 'pg_catalog.pg_authid'::pg_catalog.regclass
            AND d.refobjid = r.oid AND d.deptype = 'o'
    )
    OR EXISTS (
        SELECT 1 FROM pg_catalog.pg_class c
        JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relname IN {APPEND_ONLY!r}
            AND (
                pg_catalog.has_any_column_privilege(c.oid, 'UPDATE')
                OR pg_catalog.has_table_privilege(c.oid, 'DELETE, TRUNCATE, TRIGGER')
            )
    )
FROM pg_catalog.pg_roles r WHERE r.rolname = current_user
"""  # noqa: S608 - constants of this file only


def is_powerful(connection: Any) -> bool:
    """Asks on a plain driver connection. Anything but a clear "no" counts as yes."""
    with connection.cursor() as cursor:
        cursor.execute(_POWER)
        row = cursor.fetchone()
    return row is None or row[0] is not False
