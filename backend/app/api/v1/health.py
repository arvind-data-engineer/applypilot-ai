"""Health and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from app.api.deps import get_settings_dependency
from app.core.config import Settings
from app.schemas.health import HealthResponse, ReadinessResponse
from app.services.health import build_health_response, build_readiness_response

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
def get_health(
    settings: Settings = Depends(get_settings_dependency),
) -> HealthResponse:
    """Return application status. This endpoint does not require PostgreSQL or Redis."""
    return build_health_response(settings)


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse, "description": "A dependency is unavailable"}},
    summary="Readiness check",
)
def get_readiness(
    response: Response,
    settings: Settings = Depends(get_settings_dependency),
) -> ReadinessResponse:
    """Check PostgreSQL and Redis connectivity. Return 503 when either is unavailable."""
    result = build_readiness_response(settings)
    if result.status != "ready":
        response.status_code = 503
    return result
