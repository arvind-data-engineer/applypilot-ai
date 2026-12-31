"""Health and readiness endpoint tests."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def test_health_endpoint_returns_expected_response(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "status": "ok",
        "service": "ApplyPilot AI",
        "version": "0.1.0",
        "environment": "test",
        "api_version": "v1",
    }


def test_health_endpoint_does_not_require_database_or_redis(
    app: FastAPI,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail() -> bool:
        raise AssertionError("Health check must not call external dependencies.")

    monkeypatch.setattr("app.services.health.check_database_health", fail)
    monkeypatch.setattr("app.services.health.check_redis_health", fail)

    with TestClient(app) as test_client:
        response = test_client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_is_ready_when_both_dependencies_are_available(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.health.check_database_health", lambda: True)
    monkeypatch.setattr("app.services.health.check_redis_health", lambda: True)

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {
            "postgres": {"status": "ok"},
            "redis": {"status": "ok"},
        },
    }


def test_readiness_returns_503_when_postgres_is_unavailable(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.health.check_database_health", lambda: False)
    monkeypatch.setattr("app.services.health.check_redis_health", lambda: True)

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["postgres"]["status"] == "unavailable"
    assert body["checks"]["redis"]["status"] == "ok"


def test_readiness_returns_503_when_redis_is_unavailable(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.health.check_database_health", lambda: True)
    monkeypatch.setattr("app.services.health.check_redis_health", lambda: False)

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["postgres"]["status"] == "ok"
    assert body["checks"]["redis"]["status"] == "unavailable"


def test_readiness_returns_503_when_both_are_unavailable(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.health.check_database_health", lambda: False)
    monkeypatch.setattr("app.services.health.check_redis_health", lambda: False)

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_health_response_never_contains_secrets(
    app: FastAPI,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.config import Settings

    settings = Settings(
        _env_file=None,
        environment="test",
        database_url="postgresql+psycopg://user:db-secret@127.0.0.1:5432/db",
        redis_url="redis://:redis-secret@127.0.0.1:6379/0",
        groq_api_key="groq-secret",
        openai_api_key="openai-secret",
    )
    settings_app = create_test_app(settings)
    monkeypatch.setattr("app.services.health.check_database_health", lambda: True)
    monkeypatch.setattr("app.services.health.check_redis_health", lambda: True)

    with TestClient(settings_app) as test_client:
        for path in ("/api/v1/health", "/api/v1/health/ready"):
            text = test_client.get(path).text
            for secret in ("db-secret", "redis-secret", "groq-secret", "openai-secret"):
                assert secret not in text


def create_test_app(settings: object) -> FastAPI:
    from app.main import create_app

    return create_app(settings)  # type: ignore[arg-type]
