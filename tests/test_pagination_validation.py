import pytest
from fastapi.testclient import TestClient

import main
import task_repository as repository


client = TestClient(main.app)


@pytest.mark.parametrize(
    "parameter,value",
    [
        ("limit", "0"),
        ("limit", "-1"),
        ("limit", "101"),
        ("limit", "abc"),
        ("limit", "1.5"),
        ("offset", "-1"),
        ("offset", "abc"),
        ("offset", "1.5"),
        ("offset", str(2**63)),
    ],
)
def test_invalid_pagination_is_rejected_before_repository(
    monkeypatch, parameter, value
):
    def unexpected_list_tasks(*args, **kwargs):
        raise AssertionError(
            "Invalid pagination must not reach the repository"
        )

    monkeypatch.setattr(
        repository, "list_tasks", unexpected_list_tasks
    )

    response = client.get(
        "/tasks",
        params={parameter: value},
    )

    assert response.status_code == 422
    errors = response.json()["detail"]
    assert any(
        error["loc"] == ["query", parameter]
        for error in errors
    )
