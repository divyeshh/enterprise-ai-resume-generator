import json

import httpx

from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.user import User, UserRole
from app.observability.dashboard import (
    METRIC_QUERIES,
    SERIES_QUERIES,
    PrometheusMonitor,
)


def _headers(db_session, role: UserRole) -> dict[str, str]:
    session, _ = db_session
    user = User(
        full_name="Synthetic Monitor",
        email_normalized=f"monitor-{role.value}@example.com",
        password_hash=hash_password("SyntheticPass123!"),
        role=role,
        is_active=True,
        is_approved=True,
    )
    session.add(user)
    session.commit()
    return {"Authorization": f"Bearer {create_access_token(user.id, role.value)}"}


def test_monitoring_requires_admin_and_valid_range(client, db_session) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"status": "success", "data": {}})

    app.state.monitoring_service = PrometheusMonitor(httpx.MockTransport(handler))
    assert client.get("/api/v1/admin/monitoring").status_code == 401
    user = _headers(db_session, UserRole.USER)
    assert client.get("/api/v1/admin/monitoring", headers=user).status_code == 403
    admin = _headers(db_session, UserRole.ADMIN)
    assert client.get(
        "/api/v1/admin/monitoring?range=2d", headers=admin,
    ).status_code == 422
    assert calls == []


def test_fixed_queries_cache_and_sanitized_alerts(client, db_session) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.url.host == "127.0.0.1"
        assert request.url.port == 9090
        if request.url.path == "/api/v1/alerts":
            data = {"alerts": [
                {
                    "labels": {
                        "alertname": "ResumeForgeGenerationFailures",
                        "severity": "warning",
                        "private_label": "must-not-appear",
                    },
                    "annotations": {"private": "must-not-appear"},
                    "state": "firing",
                    "activeAt": "2026-01-01T00:00:00Z",
                },
                {
                    "labels": {"alertname": "UnknownPrivateAlert"},
                    "state": "firing",
                },
            ]}
        elif request.url.path == "/api/v1/query_range":
            assert request.url.params["query"] in SERIES_QUERIES.values()
            data = {
                "resultType": "matrix",
                "result": [{"values": [[100, "2"], [101, "NaN"]]}],
            }
        else:
            assert request.url.path == "/api/v1/query"
            assert request.url.params["query"] in METRIC_QUERIES.values()
            data = {"resultType": "vector", "result": [{"value": [100, "3"]}]}
        return httpx.Response(200, json={"status": "success", "data": data})

    app.state.monitoring_service = PrometheusMonitor(httpx.MockTransport(handler))
    headers = _headers(db_session, UserRole.ADMIN)
    response = client.get(
        "/api/v1/admin/monitoring?range=5m&query=private_query", headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["services"]["database_ready"] is True
    snapshot = body["prometheus"]
    assert snapshot["status"] == "available"
    assert snapshot["metrics"]["http_requests"] == 3
    assert snapshot["series"]["http_rate"] == [{"timestamp": 100.0, "value": 2.0}]
    assert snapshot["alerts"][0]["name"] == "ResumeForgeGenerationFailures"
    assert len(snapshot["alerts"]) == 1
    assert "must-not-appear" not in json.dumps(body)
    assert "private_query" not in json.dumps(body)
    assert len(calls) == len(METRIC_QUERIES) + len(SERIES_QUERIES) + 1
    cached = client.get("/api/v1/admin/monitoring?range=5m", headers=headers)
    assert cached.status_code == 200
    assert len(calls) == len(METRIC_QUERIES) + len(SERIES_QUERIES) + 1


def test_prometheus_unavailable_is_explicit_and_does_not_break_health(
    client, db_session,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("synthetic connection failure", request=request)

    app.state.monitoring_service = PrometheusMonitor(httpx.MockTransport(handler))
    response = client.get(
        "/api/v1/admin/monitoring", headers=_headers(db_session, UserRole.ADMIN),
    )
    assert response.status_code == 200
    snapshot = response.json()["prometheus"]
    assert snapshot["status"] == "unavailable"
    assert snapshot["metrics"]["http_requests"] is None
    assert snapshot["alerts_available"] is False
    assert "synthetic connection failure" not in response.text
    assert client.get("/api/v1/health").status_code == 200
