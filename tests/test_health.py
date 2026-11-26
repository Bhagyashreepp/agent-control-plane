from fastapi.testclient import TestClient

from api.main import app as api_app
from gateway.main import app as gateway_app


def test_api_health() -> None:
    response = TestClient(api_app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "api"}


def test_gateway_health() -> None:
    response = TestClient(gateway_app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "gateway"}
