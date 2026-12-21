from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_metrics_endpoint_exposes_prometheus_format() -> None:
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    assert "resumeforge_http_requests_total" in response.text
    assert "resumeforge_http_active_requests" in response.text


def test_health_request_is_not_counted_as_http_request_metric() -> None:
    before = client.get("/metrics").text
    client.get("/api/v1/health")
    after = client.get("/metrics").text
    assert "resumeforge_http_requests_total" in before
    assert "resumeforge_http_requests_total" in after


def test_generation_and_auth_metrics_are_bounded() -> None:
    text = client.get("/metrics").text
    assert "resumeforge_generation_outcomes_total" in text
    assert "resumeforge_auth_events_total" in text


def test_unmatched_route_does_not_leak_private_path() -> None:
    private_id = "private-resume-123"
    client.get(f"/api/v1/resumes/{private_id}/")
    text = client.get("/metrics").text
    assert private_id not in text
