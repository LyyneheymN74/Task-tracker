import pytest
from fastapi.testclient import TestClient
from main import app

pytestmark = pytest.mark.usefixtures("test_database")

client = TestClient(app)

def test_get_tasks():
    response = client.get("/tasks")
    assert response.status_code == 200
    assert response.json() == []

def test_create_tasks():
    response = client.post("/tasks", json={"title": "Practice Linux"})
    expected = {
        "id": 1,
        "title": "Practice Linux",
        "completed": False,
    }
    assert response.status_code == 201
    assert response.json() == expected

    list_response = client.get("/tasks")
    assert list_response.status_code == 200
    assert list_response.json() == [expected]

def test_id_tasks():
    response1 = client.post("/tasks", json={"title": "Practice Linux"})
    response2 = client.post("/tasks", json={"title": "Practice Git"})
    assert response1.json()['id'] == 1
    assert response2.json()['id'] == 2

    list_response = client.get("/tasks")
    assert list_response.status_code == 200
    assert list_response.json() == [response1.json(), response2.json()]

def test_blank_title():
    response1 = client.post("/tasks", json={"title": ""})
    response2 = client.post("/tasks", json={"title": " "})
    assert response1.status_code == 422
    assert response2.status_code == 422

    list_response = client.get("/tasks")
    assert list_response.status_code == 200
    assert list_response.json() == []

def test_return_id():
    expected = {
        "id": 1,
        "title": "Practice Linux",
        "completed": False,
    }
    created = client.post("/tasks", json={"title": "Practice Linux"})
    assert created.status_code == 201

    response = client.get(f"/tasks/{created.json()['id']}")    
    assert response.status_code == 200
    assert response.json() == expected

def test_get_nonexistent_task_returns_404():
    response = client.get("/tasks/999")
    
    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}

def test_delete_first_task_keeps_second():
    client.post("/tasks/", json={"title": "First Task"})
    client.post("/tasks/", json={"title": "Second Task"})
    
    response = client.delete("/tasks/1")
    
    assert response.status_code == 204
    assert response.content == b""  
    
    get_response = client.get("/tasks/") 
    assert get_response.status_code == 200
    assert len(get_response.json()) == 1
    assert get_response.json()[0]["id"] == 2

def test_delete_non_existent_task_returns_404():
    response = client.delete("/tasks/999")
    
    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}

def test_next_task_id_keeps_increasing():
    res1 = client.post("/tasks/", json={"title": "Task A"})
    id1 = res1.json()["id"]
    
    deleted = client.delete(f"/tasks/{id1}")
    assert deleted.status_code == 204
    assert client.get(f"/tasks/{id1}").status_code == 404
    
    res2 = client.post("/tasks/", json={"title": "Task B"})
    id2 = res2.json()["id"]
    
    assert id2 > id1

def test_patch_mark_complete_preserves_data():
    created = client.post("/tasks", json={"title": "Test Task"})
    assert created.status_code == 201
    task_id = created.json()["id"]
    expected = {"id": task_id, "title": "Test Task", "completed": True}

    response = client.patch(f"/tasks/{task_id}", json={"completed": True})
    
    assert response.status_code == 200
    assert response.json() == expected
    
    get_response = client.get(f"/tasks/{task_id}")
    assert get_response.status_code == 200
    assert get_response.json() == expected

def test_patch_change_completed_back_to_false():
    created = client.post("/tasks", json={"title": "Test Task"})
    assert created.status_code == 201
    task_id = created.json()["id"]

    completed = client.patch(f"/tasks/{task_id}", json={"completed": True})
    assert completed.status_code == 200
    assert completed.json()["completed"] is True
    
    response = client.patch(f"/tasks/{task_id}", json={"completed": False})
    
    assert response.status_code == 200
    assert response.json() == created.json()

    get_response = client.get(f"/tasks/{task_id}")
    assert get_response.status_code == 200
    assert get_response.json() == created.json()

def test_patch_non_existent_task_returns_404():
    response = client.patch("/tasks/999", json={"completed": True})
    
    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}

def test_patch_invalid_type_returns_422_and_leaves_task_unchanged():
    created = client.post("/tasks", json={"title": "Test Task"})
    assert created.status_code == 201
    task_id = created.json()["id"]

    response = client.patch(f"/tasks/{task_id}", json={"completed": "true"})
    
    assert response.status_code == 422
    
    get_response = client.get(f"/tasks/{task_id}")
    assert get_response.status_code == 200
    assert get_response.json() == created.json()

def test_change_title_only():
    created = client.post("/tasks", json={"title": "Test Task"})
    assert created.status_code == 201
    task_id = created.json()["id"]

    completed = client.patch(f"/tasks/{task_id}", json={"completed": True})

    assert completed.status_code == 200
    assert completed.json()["completed"] is True
    response = client.patch(f"/tasks/{task_id}", json={"title": "Updated title"})
    
    expected = {
        "id": task_id,
        "title": "Updated title",
        "completed": True,
    }
    assert response.status_code == 200
    assert response.json() == expected

    stored = client.get(f"/tasks/{task_id}")
    assert stored.status_code == 200
    assert stored.json() == expected

def test_change_both():
    created = client.post("/tasks", json={"title": "Test Task"})
    assert created.status_code == 201
    task_id = created.json()["id"]

    completed = client.patch(f"/tasks/{task_id}", json={"completed": True})
    assert completed.status_code == 200
    assert completed.json()["completed"] is True

    response = client.patch(f"/tasks/{task_id}", json={"title": "Updated title" , "completed": False})
    
    expected = {
        "id": task_id,
        "title": "Updated title",
        "completed": False  
    }
    assert response.status_code == 200
    assert response.json() == expected

    stored = client.get(f"/tasks/{task_id}")
    assert stored.status_code == 200
    assert stored.json() == expected

def test_reject_empty_title():
    created = client.post("/tasks", json={"title": "Test Task"})
    assert created.status_code == 201
    task_id = created.json()["id"]

    completed = client.patch(f"/tasks/{task_id}", json={"completed": True})
    assert completed.status_code == 200
    assert completed.json()["completed"] is True

    response = client.patch(f"/tasks/{task_id}", json={"title": "", "completed": False})
    
    assert response.status_code == 422

    stored = client.get(f"/tasks/{task_id}")
    assert stored.status_code == 200
    assert stored.json() == completed.json()

def test_reject_space():
    created = client.post("/tasks", json={"title": "Test Task"})
    assert created.status_code == 201
    task_id = created.json()["id"]

    completed = client.patch(f"/tasks/{task_id}", json={"completed": True})
    assert completed.status_code == 200
    assert completed.json()["completed"] is True

    response = client.patch(f"/tasks/{task_id}", json={"title": " ", "completed": False})
    
    assert response.status_code == 422

    stored = client.get(f"/tasks/{task_id}")
    assert stored.status_code == 200
    assert stored.json() == completed.json()

@pytest.mark.parametrize(
    "limit,offset,expected_indices",
    [
        (2, 0, [0, 1]),
        (1, 1, [1]),
        (2, 2, [2]),
        (2, 3, []),
        (2, 10, []),
        (100, 0, [0, 1, 2]),
        (1, 2**63 - 1, []),
    ],
)
def test_get_tasks_respects_limit_and_offset(
    limit, offset, expected_indices
):
    created_tasks = []

    for title in ["Zulu task", "Alpha task", "Middle task"]:
        response = client.post("/tasks", json={"title": title})
        assert response.status_code == 201
        created_tasks.append(response.json())

    response = client.get(
        "/tasks",
        params={"limit": limit, "offset": offset},
    )

    assert response.status_code == 200
    assert response.json() == [
        created_tasks[index] for index in expected_indices
    ]

def test_get_tasks_default_page_size():
    created_tasks = []

    for number in range(21):
        response = client.post(
            "/tasks",
            json={"title": f"Task {number}"},
        )
        assert response.status_code == 201
        created_tasks.append(response.json())

    response = client.get("/tasks")

    assert response.status_code == 200
    assert response.json() == created_tasks[:20]
