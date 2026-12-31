"""Pydantic API schemas for Phase 4 matching endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.job import JobResponse

MatchCategory = Literal["high", "medium", "low"]
RankedSort = Literal["score_desc", "score_asc"]


class MatchingWeightsSchema(BaseModel):
    """Configurable category weights. The total must be 100."""

    model_config = ConfigDict(extra="forbid")

    skills: float = Field(ge=0, le=100)
    experience: float = Field(ge=0, le=100)
    responsibilities: float = Field(ge=0, le=100)
    education: float = Field(ge=0, le=100)
    preferences: float = Field(ge=0, le=100)


class MatchingSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weights: MatchingWeightsSchema


class MatchingSettingsResponse(BaseModel):
    weights: MatchingWeightsSchema
    defaults: MatchingWeightsSchema
    updated_at: datetime | None


class RequirementItemResponse(BaseModel):
    text: str
    category: str
    requirement_type: str
    source_quote: str | None
    confidence: float


class JobAttributesResponse(BaseModel):
    seniority: str | None
    employment_type: str | None
    workplace_type: str
    location: str | None
    salary_range: str | None


class JobRequirementsResponse(BaseModel):
    job_id: int
    analysis_id: int
    status: str
    stale: bool
    stale_reasons: list[str]
    job_fingerprint: str
    provider: str | None
    model: str | None
    prompt_version: str
    extracted_at: datetime | None
    error_code: str | None
    error_message: str | None
    required_skills: list[str]
    preferred_skills: list[str]
    required_items: list[RequirementItemResponse]
    preferred_items: list[RequirementItemResponse]
    inferred_items: list[RequirementItemResponse]
    unknown_items: list[RequirementItemResponse]
    job_attributes: JobAttributesResponse
    missing_information: list[str]
    prompt_injection_flags: list[str]
    reused: bool = False


class MatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    force: bool = False
    force_requirements: bool = False


class MatchEvidenceResponse(BaseModel):
    id: int
    category: str
    requirement: str
    user_evidence: str | None
    job_evidence: str | None
    match_type: str
    confidence: float
    explanation: str
    source_reference: str | None


class MatchSummaryResponse(BaseModel):
    id: int
    job_id: int
    job_title: str
    company_name: str
    user_key: str
    requirement_analysis_id: int | None
    match_score: float
    match_confidence: float
    data_completeness: float
    match_category: str
    category_scores: dict[str, float | None]
    category_explanations: dict[str, str]
    matching_strengths: list[str]
    missing_skills: list[str]
    potential_concerns: list[str]
    explanation: dict[str, Any]
    provider: str
    model: str
    algorithm_version: str
    prompt_version: str
    scoring_weights: dict[str, float]
    resume_id: int | None
    resume_version: int | None
    input_fingerprint: str
    stale: bool
    stale_reasons: list[str]
    reused: bool = False
    created_at: datetime


class MatchResponse(MatchSummaryResponse):
    evidence: list[MatchEvidenceResponse] = Field(default_factory=list)


class MatchListResponse(BaseModel):
    items: list[MatchSummaryResponse]
    total: int
    page: int
    page_size: int
    pages: int


class MatchHistoryResponse(BaseModel):
    job_id: int
    items: list[MatchSummaryResponse]
    total: int


class RankedJobItem(BaseModel):
    job: JobResponse
    match: MatchSummaryResponse


class RankedJobListResponse(BaseModel):
    items: list[RankedJobItem]
    total: int
    page: int
    page_size: int
    pages: int
    sort: str


class MatchingDashboardResponse(BaseModel):
    total_jobs: int
    analyzed_jobs: int
    high_match_jobs: int
    medium_match_jobs: int
    low_match_jobs: int
    stale_matches: int
    requirement_analyses: int
    recent_matches: list[MatchSummaryResponse]


__all__ = [
    "JobAttributesResponse",
    "JobRequirementsResponse",
    "MatchCategory",
    "MatchEvidenceResponse",
    "MatchHistoryResponse",
    "MatchListResponse",
    "MatchRequest",
    "MatchResponse",
    "MatchSummaryResponse",
    "MatchingDashboardResponse",
    "MatchingSettingsResponse",
    "MatchingSettingsUpdate",
    "MatchingWeightsSchema",
    "RankedJobItem",
    "RankedJobListResponse",
    "RankedSort",
    "RequirementItemResponse",
]
