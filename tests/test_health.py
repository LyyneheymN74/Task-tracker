from fastapi.testclient import TestClient
from main import app  
import main
import psycopg
import logging

client = TestClient(app)


def test_health_check():
  response = client.get("/health")
  assert response.status_code == 200
  assert response.json() == {"status": "ok"}

def test_readiness_check(test_database):
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "ready": True}

def test_readiness_database_unavailable(monkeypatch, caplog):
    def failing_connection():
        raise psycopg.OperationalError("Simulated database failure")

    monkeypatch.setattr(main, "get_connection", failing_connection)

    with caplog.at_level(logging.INFO, logger="task_tracker"):
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    request_id = response.headers["X-Request-ID"]

    warnings = [
        record
        for record in caplog.records
        if record.name == "task_tracker"
        and record.getMessage().startswith("database_readiness_failed ")
    ]
    completions = [
        record
        for record in caplog.records
        if record.name == "task_tracker.requests"
    ]

    assert len(warnings) == 1
    assert warnings[0].levelno == logging.WARNING
    assert warnings[0].request_id == request_id
    assert f"request_id={request_id}" in warnings[0].getMessage()

    assert len(completions) == 1
    assert completions[0].request_id == request_id
    assert completions[0].http_method == "GET"
    assert completions[0].path == "/ready"
    assert completions[0].status_code == 503
    assert "Simulated database failure" not in caplog.text
