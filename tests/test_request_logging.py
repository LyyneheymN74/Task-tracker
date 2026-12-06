import logging
from uuid import UUID

from fastapi.testclient import TestClient
import psycopg
import pytest

import task_repository as repository
import main
import request_logging

client = TestClient(main.app, raise_server_exceptions=False)


def test_health_requests_get_unique_request_ids():
    first = client.get("/health")
    second = client.get("/health")

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == {"status": "ok"}
    assert second.json() == {"status": "ok"}

    first_id = first.headers["X-Request-ID"]
    second_id = second.headers["X-Request-ID"]

    assert UUID(first_id).version == 4
    assert UUID(second_id).version == 4
    assert first_id != second_id

def test_request_completion_log_matches_response(caplog):
    with caplog.at_level(logging.INFO, logger="task_tracker.requests"):
        response = client.get("/health?token=private-query-value")

    records = [
        record
        for record in caplog.records
        if record.name == "task_tracker.requests"
    ]

    assert response.status_code == 200
    assert len(records) == 1

    record = records[0]
    assert record.getMessage().startswith("request_completed ")
    assert record.request_id == response.headers["X-Request-ID"]
    assert record.http_method == "GET"
    assert record.path == "/health"
    assert record.status_code == 200
    assert isinstance(record.duration_ms, float)
    assert record.duration_ms >= 0
    assert "private-query-value" not in record.getMessage()

@pytest.mark.parametrize(
    "path,error_type,expected_status",
    [
        ("/missing-route", None, 404),
        ("/tasks/not-an-integer", None, 422),
        ("/tasks", psycopg.OperationalError, 503),
        ("/tasks", psycopg.errors.UndefinedTable, 500),
    ],
)
def test_error_responses_have_request_logs(
    monkeypatch, caplog, path, error_type, expected_status
):
    if error_type is not None:
        def failing_list_tasks(limit=20, offset=0):
            raise error_type("Private database details")

        monkeypatch.setattr(repository, "list_tasks", failing_list_tasks)

    with caplog.at_level(logging.INFO, logger="task_tracker.requests"):
        response = client.get(path)

    assert response.status_code == expected_status
    request_id = response.headers["X-Request-ID"]
    assert UUID(request_id).version == 4

    records = [
        record
        for record in caplog.records
        if record.name == "task_tracker.requests"
    ]

    assert len(records) == 1
    record = records[0]
    assert record.request_id == request_id
    assert record.http_method == "GET"
    assert record.path == path
    assert record.status_code == expected_status
    assert record.duration_ms >= 0
    assert "Private database details" not in caplog.text
    assert "Private database details" not in response.text

    if expected_status == 503:
        warnings = [
            record
            for record in caplog.records
            if record.name == "task_tracker"
            and record.getMessage().startswith("database_connection_failed ")
        ]

        assert len(warnings) == 1
        assert warnings[0].request_id == request_id
        assert f"request_id={request_id}" in warnings[0].getMessage()

def test_request_duration_is_measured_in_milliseconds(monkeypatch, caplog):
    clock_readings = iter([100.0, 100.125])

    monkeypatch.setattr(
        request_logging,
        "perf_counter",
        lambda: next(clock_readings),
    )

    with caplog.at_level(logging.INFO, logger="task_tracker.requests"):
        response = client.get("/health")

    assert response.status_code == 200

    records = [
        record
        for record in caplog.records
        if record.name == "task_tracker.requests"
    ]

    assert len(records) == 1
    record = records[0]
    assert record.duration_ms == pytest.approx(125.0)
    assert "duration_ms=125.000" in record.getMessage()
    assert record.request_id == response.headers["X-Request-ID"]

@pytest.mark.parametrize(
    "method,path,repository_function,event,expected_status",
    [
        ("POST", "/tasks", "create_task", "task_created", 201),
        ("PATCH", "/tasks/7", "update_task", "task_updated", 200),
        ("DELETE", "/tasks/7", "delete_task", "task_deleted", 204),
    ],
)
def test_task_event_matches_request_log(
    monkeypatch, caplog, method, path, repository_function,
    event, expected_status,
):
    def fake_repository_call(*args, **kwargs):
        return {
            "id": 7,
            "title": "Private task title",
            "completed": False,
        }

    monkeypatch.setattr(
        repository, repository_function, fake_repository_call
    )

    payload = None if method == "DELETE" else {
        "title": "Private task title"
    }

    with caplog.at_level(logging.INFO, logger="task_tracker"):
        response = client.request(method, path, json=payload)

    assert response.status_code == expected_status
    request_id = response.headers["X-Request-ID"]

    event_records = [
        record
        for record in caplog.records
        if record.name == "task_tracker"
        and record.getMessage().startswith(f"{event} ")
    ]
    completion_records = [
        record
        for record in caplog.records
        if record.name == "task_tracker.requests"
    ]

    assert len(event_records) == 1
    assert len(completion_records) == 1
    assert event_records[0].request_id == request_id
    assert f"request_id={request_id}" in event_records[0].getMessage()
    assert "id=7 " in event_records[0].getMessage()
    assert completion_records[0].request_id == request_id
    assert completion_records[0].http_method == method
    assert completion_records[0].status_code == expected_status
    assert "Private task title" not in caplog.text
