from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app, create_app

client = TestClient(app)


def test_root_returns_application_details() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "name": "ResumeForge AI",
        "version": "1.1.0",
        "status": "running",
    }


def test_health_returns_healthy_status() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "ResumeForge AI",
    }


def test_delete_cors_preflight(monkeypatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    get_settings.cache_clear()
    test_client = TestClient(create_app())
    response = test_client.options(
        "/api/v1/jobs/synthetic",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "DELETE",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert response.status_code == 200
    assert "DELETE" in response.headers["access-control-allow-methods"]
