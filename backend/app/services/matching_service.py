"""Service layer for Phase 4 AI matching: persistence, reuse, stale detection and ranking."""

from __future__ import annotations

import math
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.ai import AIProviderConfig
from app.core.config import Settings
from app.core.errors import AppError
from app.matching.engine import (
    MatchComputation,
    assess_job_semantics,
    compute_match,
    extract_job_requirements,
)
from app.matching.preprocessing import (
    ProfileContext,
    build_job_payload,
    build_profile_context,
    canonical_hash,
    job_fingerprint,
)
from app.matching.prompts import PROMPT_VERSION
from app.matching.provider_service import (
    AIProviderClient,
    ProviderError,
    build_provider_client,
    resolve_model,
)
from app.matching.schemas import ExtractedRequirementsAI
from app.matching.scoring import (
    CATEGORY_KEYS,
    DEFAULT_WEIGHTS,
    MATCHING_ALGORITHM_VERSION,
    validate_weights,
    weights_fingerprint,
)
from app.models.job import Job, SavedJob
from app.models.matching import (
    JobMatch,
    JobMatchEvidence,
    JobRequirementAnalysis,
    MatchingSettings,
)
from app.models.profile import LOCAL_OWNER_KEY, utcnow
from app.schemas.job import JobResponse
from app.schemas.matching import (
    JobAttributesResponse,
    JobRequirementsResponse,
    MatchEvidenceResponse,
    MatchHistoryResponse,
    MatchListResponse,
    MatchResponse,
    MatchSummaryResponse,
    MatchingDashboardResponse,
    MatchingSettingsResponse,
    MatchingWeightsSchema,
    RankedJobItem,
    RankedJobListResponse,
    RequirementItemResponse,
)
from app.services import job_service

MAX_PAGE_SIZE = 100
STALE_REASON_LABELS: dict[str, str] = {
    "job_changed": "The job posting changed since this match was calculated.",
    "profile_changed": "The verified profile changed since this match was calculated.",
    "resume_changed": "The active resume or its confirmed extraction changed.",
    "requirements_changed": "The extracted job requirements changed.",
    "algorithm_changed": "The matching algorithm version changed.",
    "settings_changed": "The scoring weights changed.",
}


# --- Settings ---


def _settings_row(session: Session, owner_key: str) -> MatchingSettings | None:
    return session.scalar(
        select(MatchingSettings).where(MatchingSettings.user_key == owner_key)
    )


def ensure_settings(session: Session, owner_key: str = LOCAL_OWNER_KEY) -> MatchingSettings:
    row = _settings_row(session, owner_key)
    if row is None:
        row = MatchingSettings(
            user_key=owner_key,
            weights={key: float(DEFAULT_WEIGHTS[key]) for key in CATEGORY_KEYS},
        )
        session.add(row)
        session.flush()
    return row


def current_weights(session: Session, owner_key: str = LOCAL_OWNER_KEY) -> dict[str, float]:
    row = _settings_row(session, owner_key)
    if row is None:
        return {key: float(DEFAULT_WEIGHTS[key]) for key in CATEGORY_KEYS}
    try:
        return validate_weights(row.weights)
    except ValueError:
        return {key: float(DEFAULT_WEIGHTS[key]) for key in CATEGORY_KEYS}


def _settings_response(row: MatchingSettings) -> MatchingSettingsResponse:
    weights = current_weights_from_row(row)
    return MatchingSettingsResponse(
        weights=MatchingWeightsSchema(**weights),
        defaults=MatchingWeightsSchema(**DEFAULT_WEIGHTS),
        updated_at=row.updated_at,
    )


def current_weights_from_row(row: MatchingSettings) -> dict[str, float]:
    try:
        return validate_weights(row.weights)
    except ValueError:
        return {key: float(DEFAULT_WEIGHTS[key]) for key in CATEGORY_KEYS}


def get_settings_response(
    session: Session, owner_key: str = LOCAL_OWNER_KEY
) -> MatchingSettingsResponse:
    row = ensure_settings(session, owner_key)
    session.commit()
    session.refresh(row)
    return _settings_response(row)


def update_settings(
    session: Session,
    weights: dict[str, Any],
    owner_key: str = LOCAL_OWNER_KEY,
) -> MatchingSettingsResponse:
    try:
        validated = validate_weights(weights)
    except ValueError as exc:
        raise AppError(str(exc), code="invalid_weights", status_code=400) from exc
    row = ensure_settings(session, owner_key)
    row.weights = validated
    row.updated_at = utcnow()
    session.commit()
    session.refresh(row)
    return _settings_response(row)


# --- Requirement analyses ---


def _latest_analysis(session: Session, job_id: int) -> JobRequirementAnalysis | None:
    return session.scalar(
        select(JobRequirementAnalysis)
        .where(JobRequirementAnalysis.job_id == job_id)
        .order_by(JobRequirementAnalysis.created_at.desc(), JobRequirementAnalysis.id.desc())
        .limit(1)
    )


def _latest_current_analysis(
    session: Session, job: Job
) -> JobRequirementAnalysis | None:
    fp = job_fingerprint(job)
    return session.scalar(
        select(JobRequirementAnalysis)
        .where(
            JobRequirementAnalysis.job_id == job.id,
            JobRequirementAnalysis.status == "COMPLETED",
            JobRequirementAnalysis.job_fingerprint == fp,
            JobRequirementAnalysis.prompt_version == PROMPT_VERSION,
            JobRequirementAnalysis.extracted_requirements.is_not(None),
        )
        .order_by(JobRequirementAnalysis.created_at.desc(), JobRequirementAnalysis.id.desc())
        .limit(1)
    )


def _analysis_stale_reasons(job: Job, analysis: JobRequirementAnalysis) -> list[str]:
    reasons: list[str] = []
    if analysis.job_fingerprint != job_fingerprint(job):
        reasons.append("job_changed")
    if analysis.prompt_version != PROMPT_VERSION:
        reasons.append("prompt_version_changed")
    return reasons


def _stored_requirements(
    analysis: JobRequirementAnalysis,
) -> tuple[ExtractedRequirementsAI | None, list[str]]:
    stored = analysis.extracted_requirements if isinstance(analysis.extracted_requirements, dict) else {}
    data = stored.get("data") if isinstance(stored.get("data"), dict) else None
    flags = stored.get("prompt_injection_flags") if isinstance(stored.get("prompt_injection_flags"), list) else []
    if not data:
        return None, [str(item) for item in flags]
    try:
        return ExtractedRequirementsAI.model_validate(data), [str(item) for item in flags]
    except ValidationError:
        return None, [str(item) for item in flags]


def _requirements_response(
    job: Job, analysis: JobRequirementAnalysis, *, reused: bool = False
) -> JobRequirementsResponse:
    parsed, flags = _stored_requirements(analysis)
    items = parsed.requirements if parsed is not None else []
    attributes = (
        parsed.job_attributes
        if parsed is not None
        else None
    )

    def dump(item: Any) -> RequirementItemResponse:
        return RequirementItemResponse(
            text=item.text,
            category=item.category,
            requirement_type=item.requirement_type,
            source_quote=item.source_quote,
            confidence=item.confidence,
        )

    required_items = [dump(item) for item in items if item.requirement_type == "required"]
    preferred_items = [dump(item) for item in items if item.requirement_type == "preferred"]
    inferred_items = [dump(item) for item in items if item.requirement_type == "inferred"]
    unknown_items = [dump(item) for item in items if item.requirement_type == "unknown"]
    job_attributes = JobAttributesResponse(
        seniority=attributes.seniority if attributes else None,
        employment_type=attributes.employment_type if attributes else None,
        workplace_type=attributes.workplace_type if attributes else "unknown",
        location=attributes.location if attributes else None,
        salary_range=attributes.salary_range if attributes else None,
    )
    reasons = _analysis_stale_reasons(job, analysis)
    return JobRequirementsResponse(
        job_id=job.id,
        analysis_id=analysis.id,
        status=analysis.status,
        stale=bool(reasons),
        stale_reasons=reasons,
        job_fingerprint=analysis.job_fingerprint,
        provider=analysis.provider,
        model=analysis.model,
        prompt_version=analysis.prompt_version,
        extracted_at=analysis.extracted_at,
        error_code=analysis.error_code,
        error_message=analysis.error_message,
        required_skills=[
            item.text
            for item in items
            if item.category == "skill" and item.requirement_type == "required"
        ],
        preferred_skills=[
            item.text
            for item in items
            if item.category == "skill" and item.requirement_type == "preferred"
        ],
        required_items=required_items,
        preferred_items=preferred_items,
        inferred_items=inferred_items,
        unknown_items=unknown_items,
        job_attributes=job_attributes,
        missing_information=list(parsed.missing_information) if parsed is not None else [],
        prompt_injection_flags=flags,
        reused=reused,
    )


def _store_failed_analysis(
    session: Session,
    job: Job,
    job_fp: str,
    error: ProviderError,
    *,
    provider: str | None,
    model: str | None,
    injection_flags: list[str] | None = None,
) -> None:
    analysis = JobRequirementAnalysis(
        job_id=job.id,
        status="FAILED",
        job_fingerprint=job_fp,
        prompt_version=PROMPT_VERSION,
        provider=provider,
        model=model,
        extracted_requirements=None,
        error_code=error.code,
        error_message=error.message[:500],
        extracted_at=None,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(analysis)
    session.commit()


def _configured_provider_meta(settings: Settings) -> tuple[str | None, str | None]:
    try:
        config = AIProviderConfig.from_settings(settings)
        return config.provider.value, resolve_model(config)
    except ValueError:
        return None, None


def analyze_job_requirements(
    session: Session,
    job_id: int,
    settings: Settings,
    *,
    force: bool = False,
    provider: AIProviderClient | None = None,
    owner_key: str = LOCAL_OWNER_KEY,
) -> JobRequirementsResponse:
    job = job_service.get_job_or_404(session, job_id)
    job_fp = job_fingerprint(job)
    latest = _latest_analysis(session, job.id)
    if (
        not force
        and latest is not None
        and latest.status == "COMPLETED"
        and latest.job_fingerprint == job_fp
        and latest.prompt_version == PROMPT_VERSION
    ):
        return _requirements_response(job, latest, reused=True)

    config_provider, config_model = _configured_provider_meta(settings)
    try:
        client = provider or build_provider_client(settings)
    except ProviderError as exc:
        _store_failed_analysis(
            session,
            job,
            job_fp,
            exc,
            provider=config_provider,
            model=config_model,
        )
        raise exc.to_app_error() from exc

    flags = list(build_job_payload(job).get("prompt_injection_flags") or [])
    try:
        result = extract_job_requirements(job, client)
    except ProviderError as exc:
        _store_failed_analysis(
            session,
            job,
            job_fp,
            exc,
            provider=client.provider_name,
            model=client.model,
            injection_flags=flags,
        )
        raise exc.to_app_error() from exc

    now = utcnow()
    analysis = JobRequirementAnalysis(
        job_id=job.id,
        status="COMPLETED",
        job_fingerprint=job_fp,
        prompt_version=result.prompt_version,
        provider=result.provider,
        model=result.model,
        extracted_requirements={
            "data": result.requirements.model_dump(mode="json"),
            "prompt_injection_flags": result.injection_flags,
        },
        error_code=None,
        error_message=None,
        extracted_at=now,
        created_at=now,
        updated_at=now,
    )
    session.add(analysis)
    session.commit()
    session.refresh(analysis)
    return _requirements_response(job, analysis, reused=False)


def get_job_requirements(
    session: Session, job_id: int
) -> JobRequirementsResponse:
    job = job_service.get_job_or_404(session, job_id)
    analysis = _latest_analysis(session, job.id)
    if analysis is None:
        raise AppError(
            "No requirement analysis exists for this job yet.",
            code="requirement_analysis_not_found",
            status_code=404,
        )
    return _requirements_response(job, analysis)


# --- Fingerprints and stale detection ---


def _requirements_component(analysis: JobRequirementAnalysis | None) -> str:
    if analysis is None:
        return "none"
    stored = analysis.extracted_requirements if isinstance(analysis.extracted_requirements, dict) else {}
    if analysis.status != "COMPLETED" or not isinstance(stored.get("data"), dict):
        return "none"
    return canonical_hash(
        {"data": stored.get("data"), "prompt_version": analysis.prompt_version}
    )


def _current_components(
    session: Session,
    job: Job,
    context: ProfileContext,
    weights: dict[str, float],
    *,
    analysis: JobRequirementAnalysis | None = None,
    current_analysis: JobRequirementAnalysis | None = None,
) -> dict[str, str]:
    if current_analysis is None:
        current_analysis = _latest_current_analysis(session, job)
    return {
        "job": job_fingerprint(job),
        "profile": context.profile_fingerprint,
        "resume": context.resume_fingerprint or "none",
        "requirements": _requirements_component(current_analysis)
        if analysis is None
        else _requirements_component(analysis),
        "algorithm": MATCHING_ALGORITHM_VERSION,
        "weights": weights_fingerprint(weights),
    }


def _current_input_state(
    session: Session,
    job: Job,
    context: ProfileContext,
    weights: dict[str, float],
) -> dict[str, str]:
    current_analysis = _latest_current_analysis(session, job)
    return {
        "job": job_fingerprint(job),
        "profile": context.profile_fingerprint,
        "resume": context.resume_fingerprint or "none",
        "requirements": _requirements_component(current_analysis),
        "algorithm": MATCHING_ALGORITHM_VERSION,
        "weights": weights_fingerprint(weights),
    }


def stale_reasons_for_match(
    match: JobMatch,
    current_components: dict[str, str],
) -> list[str]:
    stored = match.input_components if isinstance(match.input_components, dict) else {}
    reasons: list[str] = []
    if stored.get("job") != current_components["job"]:
        reasons.append("job_changed")
    if stored.get("profile") != current_components["profile"]:
        reasons.append("profile_changed")
    if (stored.get("resume") or "none") != current_components["resume"]:
        reasons.append("resume_changed")
    if stored.get("requirements") != current_components["requirements"]:
        if "job_changed" not in reasons:
            reasons.append("requirements_changed")
    if stored.get("algorithm") != current_components["algorithm"]:
        reasons.append("algorithm_changed")
    if stored.get("weights") != current_components["weights"]:
        reasons.append("settings_changed")
    return reasons


# --- Match responses ---


def _summary_response(
    match: JobMatch,
    job: Job,
    reasons: list[str],
    *,
    reused: bool = False,
) -> MatchSummaryResponse:
    explanation = match.matching_explanation if isinstance(match.matching_explanation, dict) else {}
    category_scores = match.category_scores if isinstance(match.category_scores, dict) else {}
    category_explanations = (
        explanation.get("category_explanations")
        if isinstance(explanation.get("category_explanations"), dict)
        else {}
    )
    return MatchSummaryResponse(
        id=match.id,
        job_id=match.job_id,
        job_title=job.title,
        company_name=job.company_name,
        user_key=match.user_key,
        requirement_analysis_id=match.requirement_analysis_id,
        match_score=match.match_score,
        match_confidence=match.match_confidence,
        data_completeness=match.data_completeness,
        match_category=match.match_category,
        category_scores={key: category_scores.get(key) for key in CATEGORY_KEYS},
        category_explanations={
            key: str(category_explanations.get(key, "")) for key in CATEGORY_KEYS
        },
        matching_strengths=list(match.matching_strengths or []),
        missing_skills=list(match.missing_skills or []),
        potential_concerns=list(match.potential_concerns or []),
        explanation=explanation,
        provider=match.provider,
        model=match.model,
        algorithm_version=match.algorithm_version,
        prompt_version=match.prompt_version,
        scoring_weights={
            key: float(match.scoring_weights[key])
            for key in CATEGORY_KEYS
            if isinstance(match.scoring_weights, dict) and key in match.scoring_weights
        },
        resume_id=match.resume_id,
        resume_version=match.resume_version,
        input_fingerprint=match.input_fingerprint,
        stale=bool(reasons),
        stale_reasons=reasons,
        reused=reused,
        created_at=match.created_at,
    )


def _evidence_responses(match: JobMatch) -> list[MatchEvidenceResponse]:
    return [
        MatchEvidenceResponse(
            id=row.id,
            category=row.category,
            requirement=row.requirement,
            user_evidence=row.user_evidence,
            job_evidence=row.job_evidence,
            match_type=row.match_type,
            confidence=row.confidence,
            explanation=row.explanation,
            source_reference=row.source_reference,
        )
        for row in match.evidence
    ]


def _match_detail_response(
    match: JobMatch, job: Job, reasons: list[str], *, reused: bool = False
) -> MatchResponse:
    summary = _summary_response(match, job, reasons, reused=reused)
    return MatchResponse(
        **summary.model_dump(),
        evidence=_evidence_responses(match),
    )


# --- Matching ---


def _build_client(
    settings: Settings, provider: AIProviderClient | None
) -> AIProviderClient:
    try:
        return provider or build_provider_client(settings)
    except ProviderError as exc:
        raise exc.to_app_error() from exc


def _latest_match(session: Session, job_id: int, owner_key: str) -> JobMatch | None:
    return session.scalar(
        select(JobMatch)
        .options(selectinload(JobMatch.evidence))
        .where(JobMatch.job_id == job_id, JobMatch.user_key == owner_key)
        .order_by(JobMatch.created_at.desc(), JobMatch.id.desc())
        .limit(1)
    )


def run_job_match(
    session: Session,
    job_id: int,
    settings: Settings,
    *,
    force: bool = False,
    force_requirements: bool = False,
    provider: AIProviderClient | None = None,
    owner_key: str = LOCAL_OWNER_KEY,
) -> MatchResponse:
    job = job_service.get_job_or_404(session, job_id)
    context = build_profile_context(session, owner_key)
    weights = current_weights(session, owner_key)

    current_analysis = _latest_current_analysis(session, job)
    latest_match = _latest_match(session, job.id, owner_key)
    if not force and not force_requirements and latest_match is not None:
        current_components = _current_input_state(session, job, context, weights)
        fingerprint = canonical_hash(current_components)
        if latest_match.input_fingerprint == fingerprint:
            return _match_detail_response(latest_match, job, [], reused=True)

    if force_requirements or current_analysis is None:
        analyze_job_requirements(
            session,
            job.id,
            settings,
            force=force_requirements,
            provider=provider,
        )
        current_analysis = _latest_current_analysis(session, job)
        if current_analysis is None:
            raise AppError(
                "The job requirement analysis is not available.",
                code="requirement_analysis_not_found",
                status_code=500,
            )

        # Reuse an existing match if inputs and the fresh analysis are unchanged.
        if not force and not force_requirements:
            latest_match = _latest_match(session, job.id, owner_key)
            if latest_match is not None:
                current_components = _current_input_state(session, job, context, weights)
                if latest_match.input_fingerprint == canonical_hash(current_components):
                    return _match_detail_response(latest_match, job, [], reused=True)

    parsed, flags = _stored_requirements(current_analysis)
    if parsed is None:
        raise AppError(
            "Stored job requirements are not valid. Re-run requirement extraction.",
            code="requirement_analysis_invalid",
            status_code=500,
        )

    client = _build_client(settings, provider)
    try:
        semantic = assess_job_semantics(job, context, parsed, client)
    except ProviderError as exc:
        raise exc.to_app_error() from exc

    computation: MatchComputation = compute_match(
        job=job,
        context=context,
        requirements=parsed,
        semantic=semantic,
        weights=weights,
        provider=client.provider_name,
        model=client.model,
        injection_flags=flags,
    )

    components = {
        "job": job_fingerprint(job),
        "profile": context.profile_fingerprint,
        "resume": context.resume_fingerprint or "none",
        "requirements": _requirements_component(current_analysis),
        "algorithm": MATCHING_ALGORITHM_VERSION,
        "weights": weights_fingerprint(weights),
    }
    now = utcnow()
    match = JobMatch(
        job_id=job.id,
        user_key=owner_key,
        requirement_analysis_id=current_analysis.id,
        profile_fingerprint=context.profile_fingerprint,
        resume_id=context.resume_id,
        resume_version=context.resume_version,
        resume_fingerprint=context.resume_fingerprint,
        input_fingerprint=canonical_hash(components),
        input_components=components,
        match_score=computation.overall_score,
        match_confidence=computation.confidence,
        data_completeness=computation.data_completeness,
        match_category=computation.match_category,
        category_scores=computation.category_scores,
        matching_explanation=computation.explanation,
        missing_skills=computation.missing_skills,
        matching_strengths=computation.strengths,
        potential_concerns=computation.concerns,
        provider=computation.provider,
        model=computation.model,
        algorithm_version=MATCHING_ALGORITHM_VERSION,
        prompt_version=PROMPT_VERSION,
        scoring_weights=weights,
        created_at=now,
    )
    session.add(match)
    session.flush()
    for row in computation.evidence:
        session.add(
            JobMatchEvidence(
                match_id=match.id,
                category=row.category,
                requirement=row.requirement,
                user_evidence=row.user_evidence,
                job_evidence=row.job_evidence,
                match_type=row.match_type,
                confidence=row.confidence,
                explanation=row.explanation,
                source_reference=row.source_reference,
                created_at=now,
            )
        )
    session.commit()
    session.refresh(match)
    session.refresh(match, attribute_names=["evidence"])
    return _match_detail_response(match, job, [], reused=False)


def get_job_match(
    session: Session,
    job_id: int,
    settings: Settings | None = None,
    *,
    owner_key: str = LOCAL_OWNER_KEY,
) -> MatchResponse:
    job = job_service.get_job_or_404(session, job_id)
    match = _latest_match(session, job.id, owner_key)
    if match is None:
        raise AppError(
            "No match exists for this job yet.", code="match_not_found", status_code=404
        )
    context = build_profile_context(session, owner_key)
    weights = current_weights(session, owner_key)
    components = _current_input_state(session, job, context, weights)
    reasons = stale_reasons_for_match(match, components)
    return _match_detail_response(match, job, reasons)


def get_match_by_id(
    session: Session, match_id: int, settings: Settings | None = None
) -> MatchResponse:
    statement = (
        select(JobMatch)
        .options(selectinload(JobMatch.evidence), selectinload(JobMatch.job))
        .where(JobMatch.id == match_id)
    )
    match = session.scalar(statement)
    if match is None:
        raise AppError("Match not found.", code="match_not_found", status_code=404)
    job = match.job
    context = build_profile_context(session, match.user_key)
    weights = current_weights(session, match.user_key)
    components = _current_input_state(session, job, context, weights)
    reasons = stale_reasons_for_match(match, components)
    return _match_detail_response(match, job, reasons)


def _validate_pagination(page: int, page_size: int) -> None:
    if page < 1:
        raise AppError("Page must be 1 or greater.", code="invalid_pagination", status_code=400)
    if page_size < 1 or page_size > MAX_PAGE_SIZE:
        raise AppError(
            f"Page size must be between 1 and {MAX_PAGE_SIZE}.",
            code="invalid_pagination",
            status_code=400,
        )


def list_job_matches(
    session: Session,
    *,
    job_id: int | None = None,
    match_category: str | None = None,
    page: int = 1,
    page_size: int = 20,
    owner_key: str = LOCAL_OWNER_KEY,
) -> MatchListResponse:
    _validate_pagination(page, page_size)
    if match_category is not None and match_category not in {"high", "medium", "low"}:
        raise AppError("Unsupported match category.", code="validation_error", status_code=400)
    conditions = [JobMatch.user_key == owner_key]
    if job_id is not None:
        conditions.append(JobMatch.job_id == job_id)
    if match_category is not None:
        conditions.append(JobMatch.match_category == match_category)

    total = int(
        session.scalar(select(func.count(JobMatch.id)).where(*conditions)) or 0
    )
    rows = list(
        session.scalars(
            select(JobMatch)
            .options(selectinload(JobMatch.job))
            .where(*conditions)
            .order_by(JobMatch.created_at.desc(), JobMatch.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    context = build_profile_context(session, owner_key)
    weights = current_weights(session, owner_key)
    items: list[MatchSummaryResponse] = []
    for match in rows:
        components = _current_input_state(session, match.job, context, weights)
        reasons = stale_reasons_for_match(match, components)
        items.append(_summary_response(match, match.job, reasons))
    pages = math.ceil(total / page_size) if total else 0
    return MatchListResponse(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


def get_match_history(
    session: Session, job_id: int, owner_key: str = LOCAL_OWNER_KEY
) -> MatchHistoryResponse:
    job = job_service.get_job_or_404(session, job_id)
    conditions = [JobMatch.job_id == job.id, JobMatch.user_key == owner_key]
    total = int(
        session.scalar(select(func.count(JobMatch.id)).where(*conditions)) or 0
    )
    rows = list(
        session.scalars(
            select(JobMatch)
            .where(*conditions)
            .order_by(JobMatch.created_at.desc(), JobMatch.id.desc())
            .limit(100)
        ).all()
    )
    context = build_profile_context(session, owner_key)
    weights = current_weights(session, owner_key)
    components = _current_input_state(session, job, context, weights)
    items = [
        _summary_response(match, job, stale_reasons_for_match(match, components))
        for match in rows
    ]
    return MatchHistoryResponse(job_id=job.id, items=items, total=total)


def ranked_jobs(
    session: Session,
    *,
    match_category: str | None = None,
    min_score: float | None = None,
    include_stale: bool = False,
    sort: str = "score_desc",
    page: int = 1,
    page_size: int = 20,
    owner_key: str = LOCAL_OWNER_KEY,
) -> RankedJobListResponse:
    _validate_pagination(page, page_size)
    if match_category is not None and match_category not in {"high", "medium", "low"}:
        raise AppError("Unsupported match category.", code="validation_error", status_code=400)
    if min_score is not None and (min_score < 0 or min_score > 100):
        raise AppError(
            "Minimum score must be between 0 and 100.",
            code="validation_error",
            status_code=400,
        )
    if sort not in {"score_desc", "score_asc"}:
        raise AppError("Unsupported sort option.", code="invalid_sort", status_code=400)

    latest_ids = (
        select(func.max(JobMatch.id))
        .where(JobMatch.user_key == owner_key)
        .group_by(JobMatch.job_id)
    )
    conditions = [JobMatch.id.in_(latest_ids)]
    if match_category is not None:
        conditions.append(JobMatch.match_category == match_category)
    if min_score is not None:
        conditions.append(JobMatch.match_score >= min_score)
    order = (
        (JobMatch.match_score.desc(), JobMatch.id.desc())
        if sort == "score_desc"
        else (JobMatch.match_score.asc(), JobMatch.id.desc())
    )
    rows = list(
        session.scalars(
            select(JobMatch)
            .options(selectinload(JobMatch.job))
            .where(*conditions)
            .order_by(*order)
        ).all()
    )
    context = build_profile_context(session, owner_key)
    weights = current_weights(session, owner_key)
    filtered: list[tuple[JobMatch, list[str]]] = []
    for match in rows:
        components = _current_input_state(session, match.job, context, weights)
        reasons = stale_reasons_for_match(match, components)
        if reasons and not include_stale:
            continue
        filtered.append((match, reasons))

    total = len(filtered)
    start = (page - 1) * page_size
    page_rows = filtered[start : start + page_size]

    job_ids = [match.job_id for match, _ in page_rows]
    saved_map: dict[int, SavedJob] = {}
    if job_ids:
        entries = session.scalars(
            select(SavedJob).where(
                SavedJob.job_id.in_(job_ids), SavedJob.user_key == owner_key
            )
        )
        saved_map = {entry.job_id: entry for entry in entries}

    items = [
        RankedJobItem(
            job=job_service._job_response(match.job, saved_map.get(match.job_id)),
            match=_summary_response(match, match.job, reasons),
        )
        for match, reasons in page_rows
    ]
    pages = math.ceil(total / page_size) if total else 0
    return RankedJobListResponse(
        items=items, total=total, page=page, page_size=page_size, pages=pages, sort=sort
    )


def get_dashboard(
    session: Session, owner_key: str = LOCAL_OWNER_KEY
) -> MatchingDashboardResponse:
    total_jobs = int(session.scalar(select(func.count(Job.id))) or 0)
    analyses_count = int(
        session.scalar(select(func.count(JobRequirementAnalysis.id))) or 0
    )
    latest_ids = (
        select(func.max(JobMatch.id))
        .where(JobMatch.user_key == owner_key)
        .group_by(JobMatch.job_id)
    )
    rows = list(
        session.scalars(
            select(JobMatch)
            .options(selectinload(JobMatch.job))
            .where(JobMatch.id.in_(latest_ids))
            .order_by(JobMatch.created_at.desc(), JobMatch.id.desc())
        ).all()
    )
    context = build_profile_context(session, owner_key)
    weights = current_weights(session, owner_key)
    high = medium = low = stale_count = 0
    recent: list[MatchSummaryResponse] = []
    for match in rows:
        components = _current_input_state(session, match.job, context, weights)
        reasons = stale_reasons_for_match(match, components)
        if reasons:
            stale_count += 1
        if match.match_category == "high":
            high += 1
        elif match.match_category == "medium":
            medium += 1
        else:
            low += 1
        if len(recent) < 10:
            recent.append(_summary_response(match, match.job, reasons))
    return MatchingDashboardResponse(
        total_jobs=total_jobs,
        analyzed_jobs=len(rows),
        high_match_jobs=high,
        medium_match_jobs=medium,
        low_match_jobs=low,
        stale_matches=stale_count,
        requirement_analyses=analyses_count,
        recent_matches=recent,
    )


__all__ = [
    "STALE_REASON_LABELS",
    "analyze_job_requirements",
    "current_weights",
    "ensure_settings",
    "get_dashboard",
    "get_job_match",
    "get_job_requirements",
    "get_match_by_id",
    "get_match_history",
    "get_settings_response",
    "list_job_matches",
    "ranked_jobs",
    "run_job_match",
    "stale_reasons_for_match",
    "update_settings",
]
