import psycopg
from database import get_connection

checks = [
    (
        "create a table",
        "CREATE TABLE public.permission_probe (id integer)",
    ),
    (
        "alter the tasks table",
        "ALTER TABLE public.tasks ADD COLUMN permission_probe integer",
    ),
    (
        "create a database role",
        "CREATE ROLE task_tracker_permission_probe NOLOGIN",
    ),
]

with get_connection() as connection:
    role = connection.execute(
        """
        SELECT current_user AS name,
               rolsuper, rolcreatedb, rolcreaterole,
               rolreplication, rolbypassrls
        FROM pg_roles
        WHERE rolname = current_user
        """
    ).fetchone()

    assert role["name"] == "task_tracker_runtime", role
    for flag in (
        "rolsuper", "rolcreatedb", "rolcreaterole",
        "rolreplication", "rolbypassrls",
    ):
        assert role[flag] is False, role

    for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
        result = connection.execute(
            """
            SELECT has_table_privilege(
                current_user, 'public.tasks', %s
            ) AS allowed
            """,
            (privilege,),
        ).fetchone()
        assert result["allowed"], privilege

    for label, sql in checks:
        try:
            with connection.transaction(force_rollback=True):
                connection.execute(sql)
        except psycopg.errors.InsufficientPrivilege:
            print(f"Correctly denied: {label}")
        else:
            raise SystemExit(f"Unexpected permission: {label}")

    result = connection.execute(
        """
        SELECT has_table_privilege(
            current_user, 'public.tasks', 'TRUNCATE'
        ) AS allowed
        """
    ).fetchone()
    assert result["allowed"] is False

print("Runtime role identity, CRUD grants, and restrictions verified")
