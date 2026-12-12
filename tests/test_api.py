"""API tests using FastAPI's TestClient: calls the app in-process, no server or port needed.

Requires fastapi and httpx (see requirements-dev.txt).
"""

from fastapi.testclient import TestClient

from app.main import MAX_TEXT_LENGTH, app
from app.operations import OPERATIONS

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_operations() -> None:
    response = client.get("/operations")
    assert response.status_code == 200
    names = [op["name"] for op in response.json()]
    assert names == sorted(OPERATIONS)
    assert all(op["description"] for op in response.json())


def test_transform_success() -> None:
    response = client.post("/transform", json={"operation": "reverse", "text": "hello"})
    assert response.status_code == 200
    assert response.json() == {"operation": "reverse", "input": "hello", "result": "olleh"}


def test_unknown_operation_returns_400_with_available_list() -> None:
    response = client.post("/transform", json={"operation": "nope", "text": "hello"})
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "nope" in detail["error"]
    assert detail["available"] == sorted(OPERATIONS)


def test_missing_field_returns_422() -> None:
    response = client.post("/transform", json={"operation": "reverse"})
    assert response.status_code == 422


def test_text_too_long_returns_422() -> None:
    response = client.post(
        "/transform", json={"operation": "reverse", "text": "a" * (MAX_TEXT_LENGTH + 1)}
    )
    assert response.status_code == 422
