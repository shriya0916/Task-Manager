import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
os.environ["CREATE_APP"] = "0"
import pytest
from app import create_app


@pytest.fixture
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    return app.test_client()


def login(c):
    c.post("/register", data={"username": "a", "password": "b"})
    c.post("/login", data={"username": "a", "password": "b"})


def test_health(client):
    assert client.get("/health").get_json()["status"] == "ok"


def test_api_requires_login(client):
    assert client.get("/api/tasks").status_code == 401


def test_task_crud(client):
    login(client)
    r = client.post("/api/tasks", json={"title": "t1"})
    assert r.status_code == 201
    tid = r.get_json()["id"]
    assert client.put(f"/api/tasks/{tid}", json={"done": True}).get_json()["done"] is True
    assert len(client.get("/api/tasks").get_json()) == 1
    assert client.delete(f"/api/tasks/{tid}").status_code == 204
    assert client.get(f"/api/tasks/{tid}").status_code == 404


def test_validation(client):
    login(client)
    assert client.post("/api/tasks", json={}).status_code == 400


def test_pages_render(client):
    assert client.get("/login").status_code == 200
    login(client)
    client.post("/api/tasks", json={"title": "x"})
    assert b"x" in client.get("/tasks?f=open").data
