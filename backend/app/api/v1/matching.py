"""Phase 4 AI matching endpoints: requirements, matches, ranking and settings."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_settings_dependency
from app.core.config import Settings
from app.matching.provider_service import AIProviderClient
from app.schemas.matching import (
    JobRequirementsResponse,
    MatchHistoryResponse,
    MatchListResponse,
    MatchRequest,
    MatchResponse,
    MatchingDashboardResponse,
    MatchingSettingsResponse,
    MatchingSettingsUpdate,
    RankedJobListResponse,
    RankedSort,
)
from app.services import matching_service

router = APIRouter(tags=["matching"])

MatchCategoryQuery = Literal["high", "medium", "low"]


def get_ai_provider() -> AIProviderClient | None:
    """Test hook. Production builds the client from settings only when needed."""
    return None


SessionDep = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings_dependency)]
ProviderDep = Annotated[AIProviderClient | None, Depends(get_ai_provider)]


# --- Ranked and match listing routes (declared before /jobs/{job_id} routes) ---


@router.get(
    "/jobs/ranked",
    response_model=RankedJobListResponse,
    summary="List jobs ranked by current match score",
)
def list_ranked_jobs(
    session: SessionDep,
    match_category: MatchCategoryQuery | None = Query(default=None),
    min_score: float | None = Query(default=None, ge=0, le=100),
    include_stale: bool = Query(default=False),
    sort: RankedSort = Query(default="score_desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> RankedJobListResponse:
    return matching_service.ranked_jobs(
        session,
        match_category=match_category,
        min_score=min_score,
        include_stale=include_stale,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/jobs/matches",
    response_model=MatchListResponse,
    summary="List stored match results",
)
def list_matches(
    session: SessionDep,
    job_id: int | None = Query(default=None, ge=1),
    match_category: MatchCategoryQuery | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> MatchListResponse:
    return matching_service.list_job_matches(
        session,
        job_id=job_id,
        match_category=match_category,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/jobs/matches/{match_id}",
    response_model=MatchResponse,
    summary="Get one match result with evidence",
)
def get_match(match_id: int, session: SessionDep) -> MatchResponse:
    return matching_service.get_match_by_id(session, match_id)


# --- Requirement analysis routes ---


@router.post(
    "/jobs/{job_id}/analyze-requirements",
    response_model=JobRequirementsResponse,
    summary="Extract job requirements with the configured AI provider",
)
def analyze_requirements(
    job_id: int,
    session: SessionDep,
    settings: SettingsDep,
    provider: ProviderDep,
    force: bool = Query(default=False),
) -> JobRequirementsResponse:
    return matching_service.analyze_job_requirements(
        session, job_id, settings, force=force, provider=provider
    )


@router.get(
    "/jobs/{job_id}/requirements",
    response_model=JobRequirementsResponse,
    summary="Get the latest extracted job requirements",
)
def get_requirements(job_id: int, session: SessionDep) -> JobRequirementsResponse:
    return matching_service.get_job_requirements(session, job_id)


# --- Matching routes ---


@router.post(
    "/jobs/{job_id}/match",
    response_model=MatchResponse,
    summary="Run or reuse a job match for the verified profile",
)
def run_match(
    job_id: int,
    session: SessionDep,
    settings: SettingsDep,
    provider: ProviderDep,
    payload: MatchRequest | None = None,
) -> MatchResponse:
    request = payload or MatchRequest()
    return matching_service.run_job_match(
        session,
        job_id,
        settings,
        force=request.force,
        force_requirements=request.force_requirements,
        provider=provider,
    )


@router.get(
    "/jobs/{job_id}/match",
    response_model=MatchResponse,
    summary="Get the latest match for a job",
)
def get_job_match(
    job_id: int,
    session: SessionDep,
    settings: SettingsDep,
) -> MatchResponse:
    return matching_service.get_job_match(session, job_id, settings)


@router.post(
    "/jobs/{job_id}/match/refresh",
    response_model=MatchResponse,
    summary="Force a new requirement analysis and match",
)
def refresh_match(
    job_id: int,
    session: SessionDep,
    settings: SettingsDep,
    provider: ProviderDep,
) -> MatchResponse:
    return matching_service.run_job_match(
        session,
        job_id,
        settings,
        force=True,
        force_requirements=True,
        provider=provider,
    )


@router.get(
    "/jobs/{job_id}/match-history",
    response_model=MatchHistoryResponse,
    summary="Get previous match results for a job",
)
def get_match_history(
    job_id: int, session: SessionDep
) -> MatchHistoryResponse:
    return matching_service.get_match_history(session, job_id)


# --- Settings and dashboard routes ---


@router.get(
    "/matching/settings",
    response_model=MatchingSettingsResponse,
    summary="Get configurable matching scoring weights",
)
def get_matching_settings(session: SessionDep) -> MatchingSettingsResponse:
    return matching_service.get_settings_response(session)


@router.put(
    "/matching/settings",
    response_model=MatchingSettingsResponse,
    summary="Update matching scoring weights",
)
def update_matching_settings(
    payload: MatchingSettingsUpdate, session: SessionDep
) -> MatchingSettingsResponse:
    return matching_service.update_settings(
        session, payload.weights.model_dump()
    )


@router.get(
    "/matching/dashboard",
    response_model=MatchingDashboardResponse,
    summary="Get basic matching dashboard metrics",
)
def get_matching_dashboard(session: SessionDep) -> MatchingDashboardResponse:
    return matching_service.get_dashboard(session)


__all__ = ["get_ai_provider", "router"]
