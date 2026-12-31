"""Health and readiness service."""

from __future__ import annotations

from app.core.config import Settings
from app.db.redis import check_redis_health
from app.db.session import check_database_health
from app.schemas.health import (
    DependencyStatus,
    HealthResponse,
    ReadinessChecks,
    ReadinessResponse,
)


def build_health_response(settings: Settings) -> HealthResponse:
    """Build the liveness response without touching external services."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )


def build_readiness_response(settings: Settings) -> ReadinessResponse:
    """Check PostgreSQL and Redis and build the readiness response."""
    postgres_ok = check_database_health()
    redis_ok = check_redis_health()

    checks = ReadinessChecks(
        postgres=DependencyStatus(status="ok" if postgres_ok else "unavailable"),
        redis=DependencyStatus(status="ok" if redis_ok else "unavailable"),
    )
    ready = postgres_ok and redis_ok
    return ReadinessResponse(
        status="ready" if ready else "not_ready",
        checks=checks,
    )
