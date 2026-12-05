from datetime import datetime
from pathlib import Path
from uuid import uuid4

from psycopg import sql

from database import get_connection


def test_existing_tasks_survive_created_at_migration(monkeypatch):
    monkeypatch.setenv("DB_NAME", "task_tracker_test")

    with get_connection() as connection:
        if connection.info.dbname != "task_tracker_test":
            raise RuntimeError(
                "Refusing to test migrations in a non-test database"
            )

        schema_name = f"migration_test_{uuid4().hex}"

        with connection.transaction(force_rollback=True):
            connection.execute(
                sql.SQL("CREATE SCHEMA {}").format(
                    sql.Identifier(schema_name)
                )
            )
            connection.execute(
                sql.SQL("SET LOCAL search_path TO {}").format(
                    sql.Identifier(schema_name)
                )
            )

            row = connection.execute(
                "SELECT current_schema() AS schema_name, "
                "to_regclass('tasks') AS tasks_table"
            ).fetchone()

            assert row["schema_name"] == schema_name
            assert row["tasks_table"] is None

            migrations_dir = (
                Path(__file__).resolve().parents[1] / "migrations"
            )

            connection.execute(
                (migrations_dir / "001_create_tasks.sql").read_text(
                    encoding="utf-8"
                )
            )

            connection.execute(
                "INSERT INTO tasks (title, completed) "
                "VALUES (%s, %s), (%s, %s)",
                ("Learn migrations", False, "Review yesterday's notes", True),
            )

            before = connection.execute(
                "SELECT id, title, completed FROM tasks ORDER BY id"
            ).fetchall()

            assert len(before) == 2

            connection.execute(
                (migrations_dir / "002_add_task_created_at.sql").read_text(
                    encoding="utf-8"
                )
            )

            after = connection.execute(
                "SELECT id, title, completed FROM tasks ORDER BY id"
            ).fetchall()

            assert after == before

            expected_timestamp = connection.execute(
                "SELECT CURRENT_TIMESTAMP AS timestamp"
            ).fetchone()["timestamp"]

            existing_tasks = connection.execute(
                "SELECT created_at FROM tasks ORDER BY id"
            ).fetchall()

            for task in existing_tasks:
                timestamp = task["created_at"]
                assert isinstance(timestamp, datetime)
                assert timestamp.utcoffset() is not None
                assert timestamp == expected_timestamp

            new_task = connection.execute(
                "INSERT INTO tasks (title) VALUES (%s) "
                "RETURNING id, title, completed, created_at",
                ("Created after upgrade",),
            ).fetchone()

            assert new_task["id"] == max(
                task["id"] for task in before
            ) + 1
            assert new_task["title"] == "Created after upgrade"
            assert new_task["completed"] is False
            assert isinstance(new_task["created_at"], datetime)
            assert new_task["created_at"].utcoffset() is not None
            assert new_task["created_at"] == expected_timestamp

        leftover_schema = connection.execute(
            "SELECT 1 FROM pg_namespace WHERE nspname = %s",
            (schema_name,),
        ).fetchone()

        assert leftover_schema is None
