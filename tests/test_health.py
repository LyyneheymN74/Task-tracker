from fastapi.testclient import TestClient
from main import app  
import main
import psycopg

client = TestClient(app)


def test_health_check():
  response = client.get("/health")
  assert response.status_code == 200
  assert response.json() == {"status": "ok", "ready": True}

def test_readiness_check():
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "ready": True}


def test_readiness_database_unavailable(monkeypatch):
    def failing_connection():
        raise psycopg.OperationalError("Simulated database failure")

    monkeypatch.setattr(main, "get_connection", failing_connection)

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
