from task_repository import create_task, get_task, list_tasks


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
