from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_root_returns_application_details() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "name": "ResumeForge AI",
        "version": "0.1.0",
        "status": "running",
    }


def test_health_returns_healthy_status() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "ResumeForge AI",
    }
