from __future__ import annotations

from app.api.health import get_database_ok
from app.main import app
from fastapi.testclient import TestClient


def test_health_ok_reports_sandbox_without_claiming_execution(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "vyaparvoice-api"
    assert body["database"] == "ok"
    assert body["sandbox"] is True
    assert body["voice_primary"] is True
    assert body["execution"] == "confirmation_required"
    assert body["integrations"]["gemini"] == {"configured": False, "mode": "sandbox"}
    assert body["integrations"]["sarvam"] == {"configured": False, "mode": "sandbox"}
    assert body["integrations"]["langfuse"] == {"configured": False, "mode": "sandbox"}


def test_health_degrades_when_database_is_unavailable() -> None:
    app.dependency_overrides[get_database_ok] = lambda: False
    try:
        with TestClient(app) as client:
            response = client.get("/api/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"] == "unavailable"
    assert body["execution"] == "confirmation_required"


def test_openapi_lists_health() -> None:
    with TestClient(app) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    assert "/api/health" in response.json()["paths"]
