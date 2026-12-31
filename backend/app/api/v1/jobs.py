"""Job discovery endpoints: jobs, imports, saved jobs and status controls."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.job import (
    ImportConfirmRequest,
    ImportConfirmResponse,
    ImportPreviewRequest,
    ImportPreviewResponse,
    JobCreate,
    JobImportListResponse,
    JobImportResponse,
    JobListResponse,
    JobNotesUpdate,
    JobResponse,
    JobStatusUpdate,
    JobUpdate,
    SavedJobListResponse,
    SavedJobResponse,
)
from app.services import job_service

router = APIRouter(tags=["jobs"])

JobSort = Literal["newest", "oldest", "company", "title"]
JobStatusFilter = Literal["NEW", "SAVED", "DISMISSED", "ARCHIVED", "REVIEW_LATER"]
ImportStatusFilter = Literal["EXTRACTED", "IMPORTED", "FAILED"]


# --- URL import routes (declared before /jobs/{job_id}) ---


@router.post(
    "/jobs/import/preview",
    response_model=ImportPreviewResponse,
    summary="Fetch a job URL and return normalized preview data for review",
)
def preview_job_import(
    payload: ImportPreviewRequest, session: Session = Depends(get_db)
) -> ImportPreviewResponse:
    return job_service.preview_url_import(session, payload)


@router.post(
    "/jobs/import/confirm",
    response_model=ImportConfirmResponse,
    status_code=201,
    summary="Confirm an import preview and save the job",
)
def confirm_job_import(
    payload: ImportConfirmRequest, session: Session = Depends(get_db)
) -> ImportConfirmResponse:
    return job_service.confirm_import(session, payload)


@router.get(
    "/jobs/imports",
    response_model=JobImportListResponse,
    summary="List URL import attempts",
)
def list_job_imports(
    status: ImportStatusFilter | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_db),
) -> JobImportListResponse:
    return job_service.list_imports(
        session, status=status, page=page, page_size=page_size
    )


@router.get(
    "/jobs/imports/{import_id}",
    response_model=JobImportResponse,
    summary="Get one import record and its preview data",
)
def get_job_import(import_id: int, session: Session = Depends(get_db)) -> JobImportResponse:
    record = job_service.get_import_or_404(session, import_id)
    return job_service._import_response(record)


# --- Saved jobs route ---


@router.get(
    "/saved-jobs",
    response_model=SavedJobListResponse,
    summary="List saved jobs with status and notes",
)
def list_saved_jobs(
    status: JobStatusFilter | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_db),
) -> SavedJobListResponse:
    return job_service.list_saved_jobs(
        session, status=status, q=q, page=page, page_size=page_size
    )


# --- Job management routes ---


@router.post(
    "/jobs",
    response_model=JobResponse,
    status_code=201,
    summary="Create a job manually",
)
def create_job(
    payload: JobCreate,
    allow_duplicate: bool = Query(default=False),
    session: Session = Depends(get_db),
) -> JobResponse:
    return job_service.create_job(
        session, payload, allow_duplicate=allow_duplicate
    )


@router.get("/jobs", response_model=JobListResponse, summary="Search, filter and list jobs")
def list_jobs(
    q: str | None = Query(default=None, max_length=200),
    title: str | None = Query(default=None, max_length=250),
    company: str | None = Query(default=None, max_length=250),
    location: str | None = Query(default=None, max_length=250),
    country: str | None = Query(default=None, max_length=120),
    workplace_type: Literal["remote", "hybrid", "onsite", "unknown"] | None = Query(default=None),
    employment_type: Literal[
        "full_time", "part_time", "contract", "internship", "temporary", "freelance", "other"
    ]
    | None = Query(default=None),
    experience_level: str | None = Query(default=None, max_length=100),
    min_salary: float | None = Query(default=None, ge=0),
    max_salary: float | None = Query(default=None, ge=0),
    salary_currency: str | None = Query(default=None, min_length=3, max_length=3),
    posted_after: datetime | None = Query(default=None),
    posted_before: datetime | None = Query(default=None),
    source_id: int | None = Query(default=None, ge=1),
    source_type: Literal["manual", "url_import", "api", "feed"] | None = Query(default=None),
    saved: bool | None = Query(default=None),
    status: JobStatusFilter | None = Query(default=None),
    sort: JobSort = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_db),
) -> JobListResponse:
    return job_service.list_jobs(
        session,
        q=q,
        title=title,
        company=company,
        location=location,
        country=country,
        workplace_type=workplace_type,
        employment_type=employment_type,
        experience_level=experience_level,
        min_salary=min_salary,
        max_salary=max_salary,
        salary_currency=salary_currency,
        posted_after=job_service_normalize_datetime(posted_after),
        posted_before=job_service_normalize_datetime(posted_before),
        source_id=source_id,
        source_type=source_type,
        saved=saved,
        status=status,
        sort=sort,
        page=page,
        page_size=page_size,
    )


def job_service_normalize_datetime(value: datetime | None) -> datetime | None:
    from app.services.job_normalization import normalize_datetime

    return normalize_datetime(value)


@router.get("/jobs/{job_id}", response_model=JobResponse, summary="Get job details")
def get_job(job_id: int, session: Session = Depends(get_db)) -> JobResponse:
    return job_service.get_job_response(session, job_id)


@router.patch("/jobs/{job_id}", response_model=JobResponse, summary="Update a job")
def update_job(
    job_id: int, payload: JobUpdate, session: Session = Depends(get_db)
) -> JobResponse:
    return job_service.update_job(session, job_id, payload)


@router.delete("/jobs/{job_id}", status_code=204, summary="Delete a job")
def delete_job(job_id: int, session: Session = Depends(get_db)) -> Response:
    job_service.delete_job(session, job_id)
    return Response(status_code=204)


# --- Saved job actions ---


@router.post(
    "/jobs/{job_id}/save",
    response_model=SavedJobResponse,
    status_code=201,
    summary="Save a job for the local user",
)
def save_job(job_id: int, session: Session = Depends(get_db)) -> SavedJobResponse:
    return job_service.save_job(session, job_id)


@router.delete(
    "/jobs/{job_id}/save", status_code=204, summary="Remove a job from saved jobs"
)
def remove_saved_job(job_id: int, session: Session = Depends(get_db)) -> Response:
    job_service.remove_saved_job(session, job_id)
    return Response(status_code=204)


@router.patch(
    "/jobs/{job_id}/status",
    response_model=JobResponse,
    summary="Update job workflow status",
)
def update_job_status(
    job_id: int, payload: JobStatusUpdate, session: Session = Depends(get_db)
) -> JobResponse:
    return job_service.update_job_status(session, job_id, payload)


@router.patch(
    "/jobs/{job_id}/notes",
    response_model=JobResponse,
    summary="Update private notes for a saved job",
)
def update_job_notes(
    job_id: int, payload: JobNotesUpdate, session: Session = Depends(get_db)
) -> JobResponse:
    return job_service.update_job_notes(session, job_id, payload)


__all__ = ["router"]
