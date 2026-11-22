import pytest

from database import get_connection


@pytest.fixture(autouse=True)
def test_database(monkeypatch):
    monkeypatch.setenv("DB_NAME", "task_tracker_test")

    with get_connection() as connection:
        if connection.info.dbname != "task_tracker_test":
            raise RuntimeError("Refusing to clear a non-test database")

        connection.execute("TRUNCATE TABLE tasks RESTART IDENTITY")

    yield
