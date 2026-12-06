import psycopg
import pytest
from fastapi.testclient import TestClient

import main
import task_repository as repository


client = TestClient(main.app, raise_server_exceptions=False)


@pytest.mark.parametrize(
    "method,path,payload",
    [
        ("GET", "/tasks", None),
        ("POST", "/tasks", {"title": "Connection failure test"}),
        ("GET", "/tasks/1", None),
        ("PATCH", "/tasks/1", {"completed": True}),
        ("DELETE", "/tasks/1", None),
    ],
)
def test_task_connection_failure_returns_503(
    monkeypatch, caplog, method, path, payload
):
    def failing_connection():
        raise psycopg.OperationalError("Private connection details")

    monkeypatch.setattr(repository, "get_connection", failing_connection)

    response = client.request(method, path, json=payload)

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert "database_connection_failed" in caplog.text
    assert f"method={method}" in caplog.text
    assert f"path={path!r}" in caplog.text
    assert "Private connection details" not in caplog.text


@pytest.mark.parametrize(
    "error_type,expected_status",
    [
        (psycopg.errors.ConnectionFailure, 503),
        (psycopg.errors.AdminShutdown, 503),
        (psycopg.errors.CrashShutdown, 503),
        (psycopg.errors.CannotConnectNow, 503),
        (psycopg.errors.UndefinedTable, 500),
        (psycopg.errors.DeadlockDetected, 500),
    ],
)
def test_database_errors_are_classified(
    monkeypatch, error_type, expected_status
):
    def failing_list_tasks(limit=20, offset=0):
        raise error_type("Private database details")

    monkeypatch.setattr(repository, "list_tasks", failing_list_tasks)

    response = client.get("/tasks")

    assert response.status_code == expected_status
    assert "Private database details" not in response.text

    if expected_status == 503:
        assert response.json() == {"detail": "Database unavailable"}

