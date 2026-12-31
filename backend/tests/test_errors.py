"""Error handling and CORS tests."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.errors import AppError


class EchoPayload(BaseModel):
    count: int


def test_app_error_returns_consistent_error_body(app: FastAPI) -> None:
    @app.get("/api/v1/_test/app-error")
    def raise_app_error() -> None:
        raise AppError("Resource conflict.", code="conflict", status_code=409)

    with TestClient(app) as client:
        response = client.get("/api/v1/_test/app-error")

    assert response.status_code == 409
    assert response.json() == {
        "error": {"code": "conflict", "message": "Resource conflict."}
    }


def test_validation_error_returns_safe_details(app: FastAPI) -> None:
    @app.post("/api/v1/_test/validate")
    def validate_payload(payload: EchoPayload) -> dict[str, int]:
        return {"count": payload.count}

    with TestClient(app) as client:
        response = client.post("/api/v1/_test/validate", json={"count": "not-a-number"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["message"] == "Request validation failed."
    assert isinstance(body["error"]["details"], list)
    assert body["error"]["details"][0]["location"] == ["body", "count"]


def test_unknown_route_returns_consistent_not_found_body(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "not_found", "message": "Not Found"}
    }


def test_unexpected_error_returns_500_without_internal_details(app: FastAPI) -> None:
    @app.get("/api/v1/_test/crash")
    def crash() -> None:
        raise RuntimeError("database password is super-secret")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/v1/_test/crash")

    assert response.status_code == 500
    body = response.json()
    assert body == {
        "error": {
            "code": "internal_server_error",
            "message": "An unexpected error occurred.",
        }
    }
    assert "super-secret" not in response.text


def test_cors_allows_configured_origin(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_cors_blocks_unconfigured_origin(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://evil.example.com"})
    assert "access-control-allow-origin" not in response.headers


def test_application_startup_exposes_openapi(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/health" in paths
    assert "/api/v1/health/ready" in paths
