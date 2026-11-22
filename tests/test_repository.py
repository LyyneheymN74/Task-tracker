from task_repository import create_task, get_task, list_tasks
from datetime import datetime
from database import get_connection

def test_created_task_is_saved(test_database):
    assert list_tasks() == []

    created = create_task("Database test task")

    assert created == {
        "id": 1,
        "title": "Database test task",
        "completed": False,
    }

    stored = get_task(created["id"])
    assert stored == created

def test_created_task_has_timestamp(test_database):
    created = create_task("Task with a timestamp")

    with get_connection() as connection:
        stored = connection.execute(
            "SELECT created_at FROM tasks WHERE id = %s",
            (created["id"],),
        ).fetchone()

    assert stored is not None
    assert isinstance(stored["created_at"], datetime)
    assert stored["created_at"].utcoffset() is not None
