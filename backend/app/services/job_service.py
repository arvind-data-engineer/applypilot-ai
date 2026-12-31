"""Service layer for job discovery: CRUD, duplicate detection, search, imports and saved jobs."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.integrations.job_sources.base import NormalizedJob, SourceAdapterError
from app.integrations.job_sources.manual import ManualSourceAdapter
from app.integrations.job_sources.registry import get_adapter
from app.models.job import (
    IMPORT_STATUSES,
    JOB_STATUSES,
    WORKPLACE_TYPES,
    Job,
    JobImport,
    JobSource,
    SavedJob,
)
from app.models.profile import LOCAL_OWNER_KEY, utcnow
from app.schemas.job import (
    DuplicateCandidate,
    ImportConfirmRequest,
    ImportConfirmResponse,
    ImportPreviewRequest,
    ImportPreviewResponse,
    JobCreate,
    JobImportListResponse,
    JobImportResponse,
    JobListResponse,
    JobNotesUpdate,
    JobPreview,
    JobResponse,
    JobStatusUpdate,
    JobUpdate,
    SavedJobListResponse,
    SavedJobResponse,
    _escape_like,
)
from app.services.job_normalization import (
    application_url_key,
    compute_content_hash,
    normalize_datetime,
    normalize_key,
    normalize_location,
    normalize_multiline,
    normalize_url,
    normalize_whitespace,
)

HARD_DUPLICATE_REASONS = {"same_application_url", "same_source_job_id"}
JOB_SORTS = {"newest", "oldest", "company", "title"}
MAX_PAGE_SIZE = 100
URL_IMPORT_SOURCE_NAME = "URL Import"
MANUAL_SOURCE_NAME = "Manual Entry"


# --- Source helpers ---


def ensure_source(
    session: Session,
    source_type: str,
    source_name: str,
    *,
    base_url: str | None = None,
    description: str | None = None,
) -> JobSource:
    statement = select(JobSource).where(
        JobSource.source_type == source_type, JobSource.source_name == source_name
    )
    source = session.scalar(statement)
    if source is None:
        source = JobSource(
            source_type=source_type,
            source_name=source_name,
            base_url=base_url,
            description=description,
            enabled=True,
        )
        session.add(source)
        session.flush()
    return source


# --- Normalization to database rows ---


def _required_text(value: str | None, label: str) -> str:
    if not value:
        raise AppError(f"{label} is required.", code="validation_error", status_code=400)
    return value


def _columns_from_normalized(job: NormalizedJob) -> dict[str, Any]:
    title = _required_text(normalize_whitespace(job.title), "Job title")
    company_name = _required_text(normalize_whitespace(job.company_name), "Company name")
    title_normalized = normalize_key(title)
    company_normalized = normalize_key(company_name)
    application_url = normalize_url(job.application_url)
    content_hash = compute_content_hash(
        title=title,
        company_name=company_name,
        job_location=job.job_location,
        description=job.description,
        requirements=job.requirements,
    )
    return {
        "title": title,
        "title_normalized": title_normalized,
        "company_name": company_name,
        "company_name_normalized": company_normalized,
        "company_website": normalize_url(job.company_website),
        "company_location": normalize_location(job.company_location),
        "job_location": normalize_location(job.job_location),
        "country": normalize_whitespace(job.country),
        "employment_type": job.employment_type,
        "workplace_type": job.workplace_type if job.workplace_type in WORKPLACE_TYPES else "unknown",
        "experience_level": normalize_whitespace(job.experience_level),
        "minimum_experience_years": job.minimum_experience_years,
        "maximum_experience_years": job.maximum_experience_years,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "salary_period": job.salary_period,
        "description": normalize_multiline(job.description),
        "requirements": normalize_multiline(job.requirements),
        "responsibilities": normalize_multiline(job.responsibilities),
        "qualifications": normalize_multiline(job.qualifications),
        "benefits": normalize_multiline(job.benefits),
        "application_url": application_url,
        "application_url_normalized": application_url_key(application_url),
        "external_job_id": normalize_whitespace(job.external_job_id),
        "posted_at": job.posted_at,
        "expires_at": job.expires_at,
        "content_hash": content_hash,
    }


def _validate_merged_ranges(values: dict[str, Any]) -> None:
    salary_min = values.get("salary_min")
    salary_max = values.get("salary_max")
    if salary_min is not None and salary_max is not None and salary_max < salary_min:
        raise AppError(
            "Maximum salary cannot be less than minimum salary.",
            code="invalid_salary_range",
            status_code=400,
        )
    exp_min = values.get("minimum_experience_years")
    exp_max = values.get("maximum_experience_years")
    if exp_min is not None and exp_max is not None and exp_max < exp_min:
        raise AppError(
            "Maximum experience cannot be less than minimum experience.",
            code="invalid_experience_range",
            status_code=400,
        )
    posted_at = normalize_datetime(values.get("posted_at"))
    expires_at = normalize_datetime(values.get("expires_at"))
    if posted_at is not None and expires_at is not None and expires_at < posted_at:
        raise AppError(
            "Expiry date cannot be earlier than posting date.",
            code="invalid_date_range",
            status_code=400,
        )


def _recompute_derived(job: Job) -> None:
    job.title_normalized = normalize_key(job.title)
    job.company_name_normalized = normalize_key(job.company_name)
    job.application_url_normalized = application_url_key(job.application_url)
    job.content_hash = compute_content_hash(
        title=job.title,
        company_name=job.company_name,
        job_location=job.job_location,
        description=job.description,
        requirements=job.requirements,
    )


# --- Response builders ---


def _job_response(job: Job, saved: SavedJob | None) -> JobResponse:
    source = job.source
    return JobResponse(
        id=job.id,
        title=job.title,
        company_name=job.company_name,
        company_website=job.company_website,
        company_location=job.company_location,
        job_location=job.job_location,
        country=job.country,
        employment_type=job.employment_type,
        workplace_type=job.workplace_type,
        experience_level=job.experience_level,
        minimum_experience_years=job.minimum_experience_years,
        maximum_experience_years=job.maximum_experience_years,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        salary_period=job.salary_period,
        description=job.description,
        requirements=job.requirements,
        responsibilities=job.responsibilities,
        qualifications=job.qualifications,
        benefits=job.benefits,
        application_url=job.application_url,
        source_id=job.source_id,
        source_name=source.source_name if source is not None else None,
        source_type=source.source_type if source is not None else None,
        source_job_id=job.source_job_id,
        external_job_id=job.external_job_id,
        posted_at=job.posted_at,
        expires_at=job.expires_at,
        discovered_at=job.discovered_at,
        last_seen_at=job.last_seen_at,
        status=job.status,
        content_hash=job.content_hash,
        is_saved=saved is not None,
        saved_at=saved.saved_at if saved is not None else None,
        notes=saved.notes if saved is not None else None,
        user_status=saved.user_status if saved is not None else None,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def _saved_entry(session: Session, job_id: int, owner_key: str) -> SavedJob | None:
    return session.scalar(
        select(SavedJob).where(SavedJob.job_id == job_id, SavedJob.user_key == owner_key)
    )


def _saved_response(entry: SavedJob, job: Job) -> SavedJobResponse:
    return SavedJobResponse(
        id=entry.id,
        job_id=entry.job_id,
        user_key=entry.user_key,
        saved_at=entry.saved_at,
        notes=entry.notes,
        user_status=entry.user_status,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
        job=_job_response(job, entry),
    )


# --- Duplicate detection ---


def find_duplicate_candidates(
    session: Session,
    *,
    application_url_key_value: str | None = None,
    source_id: int | None = None,
    external_job_id: str | None = None,
    content_hash: str | None = None,
    company_key: str | None = None,
    title_key: str | None = None,
    location_key: str | None = None,
    exclude_job_id: int | None = None,
) -> list[DuplicateCandidate]:
    """Find duplicate and likely duplicate jobs with explicit match reasons."""
    conditions = []
    if application_url_key_value:
        conditions.append(
            func.lower(Job.application_url_normalized) == application_url_key_value.casefold()
        )
    if source_id is not None and external_job_id:
        conditions.append(
            (Job.source_id == source_id) & (Job.external_job_id == external_job_id)
        )
    if content_hash:
        conditions.append(Job.content_hash == content_hash)
    if company_key and title_key:
        conditions.append(
            (Job.company_name_normalized == company_key)
            & (Job.title_normalized == title_key)
        )
    if not conditions:
        return []

    statement = (
        select(Job)
        .options(selectinload(Job.source))
        .where(or_(*conditions))
        .order_by(Job.id.asc())
        .limit(50)
    )
    if exclude_job_id is not None:
        statement = statement.where(Job.id != exclude_job_id)
    rows = list(session.scalars(statement).all())

    candidates: list[DuplicateCandidate] = []
    for job in rows:
        reasons: list[str] = []
        if (
            application_url_key_value
            and job.application_url_normalized
            and job.application_url_normalized.casefold() == application_url_key_value.casefold()
        ):
            reasons.append("same_application_url")
        if (
            source_id is not None
            and external_job_id
            and job.source_id == source_id
            and job.external_job_id == external_job_id
        ):
            reasons.append("same_source_job_id")
        if content_hash and job.content_hash == content_hash:
            reasons.append("same_content_hash")
        if (
            company_key
            and title_key
            and job.company_name_normalized == company_key
            and job.title_normalized == title_key
            and normalize_key(job.job_location) == (location_key or "")
        ):
            reasons.append("same_company_title_location")
        if not reasons:
            continue
        candidates.append(
            DuplicateCandidate(
                job_id=job.id,
                title=job.title,
                company_name=job.company_name,
                job_location=job.job_location,
                application_url=job.application_url,
                source_id=job.source_id,
                source_name=job.source.source_name if job.source else None,
                source_type=job.source.source_type if job.source else None,
                reasons=reasons,
            )
        )
    candidates.sort(
        key=lambda item: (
            0 if HARD_DUPLICATE_REASONS.intersection(item.reasons) else 1,
            item.job_id,
        )
    )
    return candidates


def _duplicate_error(candidates: list[DuplicateCandidate]) -> AppError:
    return AppError(
        "A duplicate or likely duplicate job already exists.",
        code="duplicate_job",
        status_code=409,
        details={"duplicates": [item.model_dump(mode="json") for item in candidates]},
    )


def _raise_if_duplicate_blocked(
    candidates: list[DuplicateCandidate], allow_duplicate: bool
) -> None:
    if not candidates:
        return
    has_hard = any(HARD_DUPLICATE_REASONS.intersection(item.reasons) for item in candidates)
    if has_hard or not allow_duplicate:
        raise _duplicate_error(candidates)


# --- Job CRUD ---


def get_job_or_404(session: Session, job_id: int) -> Job:
    statement = select(Job).options(selectinload(Job.source)).where(Job.id == job_id)
    job = session.scalar(statement)
    if job is None:
        raise AppError("Job not found.", code="job_not_found", status_code=404)
    return job


def get_job_response(
    session: Session, job_id: int, owner_key: str = LOCAL_OWNER_KEY
) -> JobResponse:
    job = get_job_or_404(session, job_id)
    return _job_response(job, _saved_entry(session, job.id, owner_key))


def create_job(
    session: Session,
    payload: JobCreate,
    *,
    owner_key: str = LOCAL_OWNER_KEY,
    allow_duplicate: bool = False,
) -> JobResponse:
    adapter = ManualSourceAdapter()
    normalized = adapter.extract(payload=payload).job
    columns = _columns_from_normalized(normalized)
    source = ensure_source(
        session,
        "manual",
        MANUAL_SOURCE_NAME,
        description="Jobs entered directly by the user.",
    )
    candidates = find_duplicate_candidates(
        session,
        application_url_key_value=columns["application_url_normalized"],
        source_id=source.id,
        external_job_id=columns["external_job_id"],
        content_hash=columns["content_hash"],
        company_key=columns["company_name_normalized"],
        title_key=columns["title_normalized"],
        location_key=normalize_key(columns["job_location"]),
    )
    _raise_if_duplicate_blocked(candidates, allow_duplicate)

    now = utcnow()
    job = Job(
        **columns,
        source_id=source.id,
        source_job_id=None,
        discovered_at=now,
        last_seen_at=now,
        status="NEW",
    )
    session.add(job)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(
            "A duplicate job already exists for this source.",
            code="duplicate_job",
            status_code=409,
        ) from exc
    session.refresh(job)
    session.refresh(job, attribute_names=["source"])
    return _job_response(job, None)


def update_job(
    session: Session, job_id: int, payload: JobUpdate, owner_key: str = LOCAL_OWNER_KEY
) -> JobResponse:
    job = get_job_or_404(session, job_id)
    data = payload.model_dump(exclude_unset=True)
    for required_field, label in (("title", "Job title"), ("company_name", "Company name")):
        if required_field in data and data[required_field] is None:
            raise AppError(f"{label} is required.", code="validation_error", status_code=400)
    if "workplace_type" in data and data["workplace_type"] is None:
        data["workplace_type"] = "unknown"

    merged = {
        "salary_min": data.get("salary_min", job.salary_min),
        "salary_max": data.get("salary_max", job.salary_max),
        "minimum_experience_years": data.get(
            "minimum_experience_years", job.minimum_experience_years
        ),
        "maximum_experience_years": data.get(
            "maximum_experience_years", job.maximum_experience_years
        ),
        "posted_at": data.get("posted_at", job.posted_at),
        "expires_at": data.get("expires_at", job.expires_at),
    }
    _validate_merged_ranges(merged)

    if "description" in data:
        data["description"] = normalize_multiline(data["description"])
    for field_name, value in data.items():
        setattr(job, field_name, value)
    _recompute_derived(job)
    job.updated_at = utcnow()
    session.commit()
    session.refresh(job)
    session.refresh(job, attribute_names=["source"])
    return _job_response(job, _saved_entry(session, job.id, owner_key))


def delete_job(session: Session, job_id: int) -> None:
    job = get_job_or_404(session, job_id)
    session.delete(job)
    session.commit()


def _validate_pagination(page: int, page_size: int) -> None:
    if page < 1:
        raise AppError("Page must be 1 or greater.", code="invalid_pagination", status_code=400)
    if page_size < 1 or page_size > MAX_PAGE_SIZE:
        raise AppError(
            f"Page size must be between 1 and {MAX_PAGE_SIZE}.",
            code="invalid_pagination",
            status_code=400,
        )


def list_jobs(
    session: Session,
    *,
    q: str | None = None,
    title: str | None = None,
    company: str | None = None,
    location: str | None = None,
    country: str | None = None,
    workplace_type: str | None = None,
    employment_type: str | None = None,
    experience_level: str | None = None,
    min_salary: float | None = None,
    max_salary: float | None = None,
    salary_currency: str | None = None,
    posted_after: datetime | None = None,
    posted_before: datetime | None = None,
    source_id: int | None = None,
    source_type: str | None = None,
    saved: bool | None = None,
    status: str | None = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 20,
    owner_key: str = LOCAL_OWNER_KEY,
) -> JobListResponse:
    _validate_pagination(page, page_size)
    if sort not in JOB_SORTS:
        raise AppError("Unsupported sort option.", code="invalid_sort", status_code=400)
    if workplace_type is not None and workplace_type not in WORKPLACE_TYPES:
        raise AppError("Unsupported workplace type.", code="validation_error", status_code=400)
    if status is not None and status not in JOB_STATUSES:
        raise AppError("Unsupported job status.", code="validation_error", status_code=400)

    conditions = []
    keyword = normalize_whitespace(q)
    if keyword:
        token_conditions = []
        for token in keyword.split(" "):
            key = normalize_key(token)
            if key:
                token_conditions.append(
                    Job.title_normalized.like(f"%{_escape_like(key)}%", escape="\\")
                )
        if token_conditions:
            conditions.extend(token_conditions)
        else:
            conditions.append(Job.id < 0)
    if title and title.strip():
        key = normalize_key(title)
        conditions.append(Job.title_normalized.like(f"%{_escape_like(key)}%", escape="\\"))
    if company and company.strip():
        key = normalize_key(company)
        conditions.append(
            Job.company_name_normalized.like(f"%{_escape_like(key)}%", escape="\\")
        )
    if location and location.strip():
        pattern = f"%{_escape_like(location.strip())}%"
        conditions.append(Job.job_location.ilike(pattern, escape="\\"))
    if country and country.strip():
        pattern = f"%{_escape_like(country.strip())}%"
        conditions.append(Job.country.ilike(pattern, escape="\\"))
    if workplace_type:
        conditions.append(Job.workplace_type == workplace_type)
    if employment_type:
        conditions.append(Job.employment_type == employment_type)
    if experience_level and experience_level.strip():
        conditions.append(
            func.lower(func.coalesce(Job.experience_level, ""))
            == experience_level.strip().casefold()
        )
    if min_salary is not None:
        conditions.append(Job.salary_max.is_not(None) & (Job.salary_max >= min_salary))
    if max_salary is not None:
        conditions.append(Job.salary_min.is_not(None) & (Job.salary_min <= max_salary))
    if salary_currency and salary_currency.strip():
        conditions.append(Job.salary_currency == salary_currency.strip().upper())
    if posted_after is not None:
        conditions.append(Job.posted_at.is_not(None) & (Job.posted_at >= posted_after))
    if posted_before is not None:
        conditions.append(Job.posted_at.is_not(None) & (Job.posted_at <= posted_before))
    if source_id is not None:
        conditions.append(Job.source_id == source_id)
    if source_type:
        conditions.append(
            Job.source_id.in_(
                select(JobSource.id).where(JobSource.source_type == source_type)
            )
        )
    saved_exists = select(SavedJob.id).where(
        SavedJob.job_id == Job.id, SavedJob.user_key == owner_key
    ).exists()
    if saved is True:
        conditions.append(saved_exists)
    elif saved is False:
        conditions.append(~saved_exists)
    if status:
        conditions.append(Job.status == status)

    count_statement = (
        select(func.count(Job.id)).select_from(Job).outerjoin(JobSource, Job.source_id == JobSource.id)
    )
    if conditions:
        count_statement = count_statement.where(*conditions)
    total = int(session.scalar(count_statement) or 0)

    order_by = {
        "newest": (Job.discovered_at.desc(), Job.id.desc()),
        "oldest": (Job.discovered_at.asc(), Job.id.asc()),
        "company": (Job.company_name_normalized.asc(), Job.id.asc()),
        "title": (Job.title_normalized.asc(), Job.id.asc()),
    }[sort]

    statement = (
        select(Job)
        .options(selectinload(Job.source))
        .outerjoin(JobSource, Job.source_id == JobSource.id)
    )
    if conditions:
        statement = statement.where(*conditions)
    statement = statement.order_by(*order_by).offset((page - 1) * page_size).limit(page_size)
    jobs = list(session.scalars(statement).all())

    saved_map: dict[int, SavedJob] = {}
    if jobs:
        entries = session.scalars(
            select(SavedJob).where(
                SavedJob.job_id.in_([job.id for job in jobs]),
                SavedJob.user_key == owner_key,
            )
        )
        saved_map = {entry.job_id: entry for entry in entries}

    pages = math.ceil(total / page_size) if total else 0
    return JobListResponse(
        items=[_job_response(job, saved_map.get(job.id)) for job in jobs],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
        sort=sort,
    )


# --- URL imports ---


def _import_fields(record: JobImport) -> tuple[dict[str, Any], list[str], list[str], str | None]:
    preview = record.preview_data if isinstance(record.preview_data, dict) else {}
    job_data = preview.get("job") if isinstance(preview.get("job"), dict) else {}
    missing = preview.get("missing_fields") if isinstance(preview.get("missing_fields"), list) else []
    notes = preview.get("notes") if isinstance(preview.get("notes"), list) else []
    method = preview.get("extraction_method")
    return job_data, [str(item) for item in missing], [str(item) for item in notes], (
        str(method) if method else None
    )


def _import_response(record: JobImport) -> JobImportResponse:
    job_data, missing, notes, method = _import_fields(record)
    source = record.source
    return JobImportResponse(
        id=record.id,
        source_id=record.source_id,
        source_name=source.source_name if source is not None else None,
        source_type=source.source_type if source is not None else None,
        input_url=record.input_url,
        status=record.status,
        imported_job_id=record.imported_job_id,
        error_code=record.error_code,
        error_message=record.error_message,
        extraction_method=method,
        extracted_job=JobPreview.model_validate(job_data) if job_data else None,
        missing_fields=missing,
        notes=notes,
        started_at=record.started_at,
        completed_at=record.completed_at,
        created_at=record.created_at,
    )


def _preview_response(
    record: JobImport, duplicates: list[DuplicateCandidate], method: str | None
) -> ImportPreviewResponse:
    job_data, missing, notes, stored_method = _import_fields(record)
    source = record.source
    return ImportPreviewResponse(
        import_id=record.id,
        input_url=record.input_url,
        source_id=record.source_id,
        source_name=source.source_name if source is not None else URL_IMPORT_SOURCE_NAME,
        source_type=source.source_type if source is not None else "url_import",
        extraction_method=method or stored_method,
        status=record.status,
        job=JobPreview.model_validate(job_data) if job_data else None,
        missing_fields=missing,
        notes=notes,
        duplicates=duplicates,
        error_code=record.error_code,
        error_message=record.error_message,
        started_at=record.started_at,
        completed_at=record.completed_at,
    )


def preview_url_import(session: Session, payload: ImportPreviewRequest) -> ImportPreviewResponse:
    source = ensure_source(
        session,
        "url_import",
        URL_IMPORT_SOURCE_NAME,
        description="Jobs imported from user-provided public URLs.",
    )
    input_url = payload.url.strip()[:2048]
    record = JobImport(
        source_id=source.id,
        input_url=input_url,
        status="FAILED",
        started_at=utcnow(),
    )
    session.add(record)
    session.flush()

    adapter = get_adapter("url_import")
    try:
        result = adapter.extract(url=input_url)
    except SourceAdapterError as exc:
        record.status = "FAILED"
        record.error_code = exc.code
        record.error_message = exc.message[:500]
        record.completed_at = utcnow()
        session.commit()
        raise AppError(exc.message, code=exc.code, status_code=400) from exc

    job = result.job
    record.preview_data = {
        "job": job.model_dump(mode="json"),
        "missing_fields": result.missing_fields,
        "notes": result.notes,
        "extraction_method": result.extraction_method,
        "metadata": result.original_metadata,
    }
    record.status = "EXTRACTED"
    record.error_code = None
    record.error_message = None
    record.completed_at = utcnow()
    session.commit()
    session.refresh(record)
    session.refresh(record, attribute_names=["source"])

    content_hash = compute_content_hash(
        title=job.title,
        company_name=job.company_name,
        job_location=job.job_location,
        description=job.description,
        requirements=job.requirements,
    )
    duplicates = find_duplicate_candidates(
        session,
        application_url_key_value=application_url_key(job.application_url),
        source_id=source.id,
        external_job_id=normalize_whitespace(job.external_job_id),
        content_hash=content_hash,
        company_key=normalize_key(job.company_name),
        title_key=normalize_key(job.title),
        location_key=normalize_key(job.job_location),
    )
    return _preview_response(record, duplicates, result.extraction_method)


def get_import_or_404(session: Session, import_id: int) -> JobImport:
    statement = (
        select(JobImport)
        .options(selectinload(JobImport.source))
        .where(JobImport.id == import_id)
    )
    record = session.scalar(statement)
    if record is None:
        raise AppError("Import record not found.", code="import_not_found", status_code=404)
    return record


def confirm_import(
    session: Session, payload: ImportConfirmRequest, owner_key: str = LOCAL_OWNER_KEY
) -> ImportConfirmResponse:
    record = get_import_or_404(session, payload.import_id)
    if record.status == "IMPORTED":
        raise AppError(
            "This import has already been confirmed.",
            code="import_already_confirmed",
            status_code=409,
        )
    if record.status != "EXTRACTED":
        raise AppError(
            "This import failed and cannot be confirmed. Enter the job manually instead.",
            code="import_not_confirmable",
            status_code=400,
        )

    normalized = ManualSourceAdapter().extract(payload=payload.job).job
    preview_job_data, _, _, _ = _import_fields(record)
    preview_job = JobPreview.model_validate(preview_job_data) if preview_job_data else None

    if not normalized.application_url:
        preview_url = normalize_url(preview_job.application_url) if preview_job else None
        normalized.application_url = preview_url or normalize_url(record.input_url)
    if not normalized.external_job_id and preview_job is not None:
        normalized.external_job_id = normalize_whitespace(preview_job.external_job_id)
    if not normalized.posted_at and preview_job is not None and preview_job.posted_at is not None:
        normalized.posted_at = preview_job.posted_at

    columns = _columns_from_normalized(normalized)
    source = ensure_source(
        session,
        "url_import",
        URL_IMPORT_SOURCE_NAME,
        description="Jobs imported from user-provided public URLs.",
    )

    if payload.merge_into_job_id is not None:
        job = get_job_or_404(session, payload.merge_into_job_id)
        _merge_missing_fields(job, normalized)
        job.last_seen_at = utcnow()
        job.updated_at = utcnow()
        record.status = "IMPORTED"
        record.imported_job_id = job.id
        record.completed_at = utcnow()
        session.commit()
        session.refresh(job)
        session.refresh(job, attribute_names=["source"])
        session.refresh(record)
        session.refresh(record, attribute_names=["source"])
        return ImportConfirmResponse(
            job=_job_response(job, _saved_entry(session, job.id, owner_key)),
            import_record=_import_response(record),
            merged=True,
        )

    candidates = find_duplicate_candidates(
        session,
        application_url_key_value=columns["application_url_normalized"],
        source_id=source.id,
        external_job_id=columns["external_job_id"],
        content_hash=columns["content_hash"],
        company_key=columns["company_name_normalized"],
        title_key=columns["title_normalized"],
        location_key=normalize_key(columns["job_location"]),
    )
    _raise_if_duplicate_blocked(candidates, payload.allow_duplicate)

    now = utcnow()
    job = Job(
        **columns,
        source_id=source.id,
        source_job_id=None,
        discovered_at=now,
        last_seen_at=now,
        status="NEW",
    )
    session.add(job)
    try:
        session.flush()
        record.status = "IMPORTED"
        record.imported_job_id = job.id
        record.completed_at = now
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(
            "A duplicate job already exists for this source.",
            code="duplicate_job",
            status_code=409,
        ) from exc
    session.refresh(job)
    session.refresh(job, attribute_names=["source"])
    session.refresh(record)
    session.refresh(record, attribute_names=["source"])
    return ImportConfirmResponse(
        job=_job_response(job, None),
        import_record=_import_response(record),
        merged=False,
    )


def _merge_missing_fields(job: Job, incoming: NormalizedJob) -> None:
    """Fill only empty fields so existing verified data is not overwritten."""
    candidates = _columns_from_normalized(incoming)
    for field_name, value in candidates.items():
        if field_name in {
            "title",
            "title_normalized",
            "company_name",
            "company_name_normalized",
            "application_url_normalized",
            "content_hash",
        }:
            continue
        if value is None:
            continue
        current = getattr(job, field_name)
        if field_name == "workplace_type":
            if current in (None, "unknown") and value != "unknown":
                setattr(job, field_name, value)
            continue
        if current is None or current == "":
            setattr(job, field_name, value)
    _recompute_derived(job)


def list_imports(
    session: Session,
    *,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> JobImportListResponse:
    _validate_pagination(page, page_size)
    if status is not None and status not in IMPORT_STATUSES:
        raise AppError("Unsupported import status.", code="validation_error", status_code=400)
    conditions = []
    if status:
        conditions.append(JobImport.status == status)
    count_statement = select(func.count(JobImport.id))
    statement = select(JobImport).options(selectinload(JobImport.source))
    if conditions:
        count_statement = count_statement.where(*conditions)
        statement = statement.where(*conditions)
    total = int(session.scalar(count_statement) or 0)
    statement = (
        statement.order_by(JobImport.created_at.desc(), JobImport.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    records = list(session.scalars(statement).all())
    pages = math.ceil(total / page_size) if total else 0
    return JobImportListResponse(
        items=[_import_response(record) for record in records],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


# --- Saved jobs and status management ---


def save_job(
    session: Session, job_id: int, owner_key: str = LOCAL_OWNER_KEY
) -> SavedJobResponse:
    job = get_job_or_404(session, job_id)
    entry = _saved_entry(session, job.id, owner_key)
    if entry is None:
        entry = SavedJob(job_id=job.id, user_key=owner_key, user_status="SAVED")
        session.add(entry)
    else:
        entry.user_status = "SAVED"
        entry.updated_at = utcnow()
    job.status = "SAVED"
    job.updated_at = utcnow()
    session.commit()
    session.refresh(entry)
    session.refresh(job)
    session.refresh(job, attribute_names=["source"])
    return _saved_response(entry, job)


def remove_saved_job(session: Session, job_id: int, owner_key: str = LOCAL_OWNER_KEY) -> None:
    job = get_job_or_404(session, job_id)
    entry = _saved_entry(session, job.id, owner_key)
    if entry is not None:
        session.delete(entry)
    job.status = "NEW"
    job.updated_at = utcnow()
    session.commit()


def update_job_status(
    session: Session, job_id: int, payload: JobStatusUpdate, owner_key: str = LOCAL_OWNER_KEY
) -> JobResponse:
    job = get_job_or_404(session, job_id)
    entry = _saved_entry(session, job.id, owner_key)
    job.status = payload.status
    if payload.status == "NEW":
        if entry is not None:
            session.delete(entry)
    elif entry is None:
        entry = SavedJob(
            job_id=job.id,
            user_key=owner_key,
            user_status=payload.status,
        )
        session.add(entry)
    else:
        entry.user_status = payload.status
        entry.updated_at = utcnow()
    job.updated_at = utcnow()
    session.commit()
    session.refresh(job)
    session.refresh(job, attribute_names=["source"])
    return _job_response(job, _saved_entry(session, job.id, owner_key))


def update_job_notes(
    session: Session, job_id: int, payload: JobNotesUpdate, owner_key: str = LOCAL_OWNER_KEY
) -> JobResponse:
    job = get_job_or_404(session, job_id)
    entry = _saved_entry(session, job.id, owner_key)
    if entry is None:
        entry = SavedJob(job_id=job.id, user_key=owner_key, user_status="SAVED")
        session.add(entry)
        job.status = "SAVED"
    entry.notes = payload.notes
    entry.updated_at = utcnow()
    job.updated_at = utcnow()
    session.commit()
    session.refresh(job)
    session.refresh(job, attribute_names=["source"])
    return _job_response(job, _saved_entry(session, job.id, owner_key))


def list_saved_jobs(
    session: Session,
    *,
    status: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 20,
    owner_key: str = LOCAL_OWNER_KEY,
) -> SavedJobListResponse:
    _validate_pagination(page, page_size)
    if status is not None and status not in JOB_STATUSES:
        raise AppError("Unsupported job status.", code="validation_error", status_code=400)

    conditions = [SavedJob.user_key == owner_key]
    if status:
        conditions.append(SavedJob.user_status == status)
    keyword = normalize_whitespace(q)
    if keyword:
        pattern = f"%{_escape_like(keyword)}%"
        conditions.append(
            or_(
                Job.title.ilike(pattern, escape="\\"),
                Job.company_name.ilike(pattern, escape="\\"),
                SavedJob.notes.ilike(pattern, escape="\\"),
            )
        )
    count_statement = (
        select(func.count(SavedJob.id))
        .select_from(SavedJob)
        .join(Job, SavedJob.job_id == Job.id)
        .where(*conditions)
    )
    total = int(session.scalar(count_statement) or 0)
    statement = (
        select(SavedJob)
        .join(Job, SavedJob.job_id == Job.id)
        .options(selectinload(SavedJob.job).selectinload(Job.source))
        .where(*conditions)
        .order_by(SavedJob.saved_at.desc(), SavedJob.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    entries = list(session.scalars(statement).all())
    pages = math.ceil(total / page_size) if total else 0
    items = []
    for entry in entries:
        job = entry.job
        items.append(
            SavedJobResponse(
                id=entry.id,
                job_id=entry.job_id,
                user_key=entry.user_key,
                saved_at=entry.saved_at,
                notes=entry.notes,
                user_status=entry.user_status,
                created_at=entry.created_at,
                updated_at=entry.updated_at,
                job=_job_response(job, entry),
            )
        )
    return SavedJobListResponse(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )
