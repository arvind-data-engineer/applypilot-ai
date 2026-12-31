"""Health and readiness response schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Liveness response. It must not depend on external services."""

    status: Literal["ok"] = "ok"
    service: str
    version: str
    environment: str
    api_version: Literal["v1"] = "v1"


class DependencyStatus(BaseModel):
    status: Literal["ok", "unavailable"]


class ReadinessChecks(BaseModel):
    postgres: DependencyStatus
    redis: DependencyStatus


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: ReadinessChecks
