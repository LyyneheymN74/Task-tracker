from fastapi.testclient import TestClient
from main import app  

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