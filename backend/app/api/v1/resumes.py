"""Resume upload, extraction and review endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_settings_dependency
from app.core.config import Settings
from app.schemas.resume import (
    ConfirmExtractionRequest,
    ConfirmExtractionResponse,
    ExtractionResponse,
    ResumeResponse,
)
from app.services import resume_service

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post(
    "",
    response_model=ResumeResponse,
    status_code=201,
    summary="Upload a PDF or DOCX resume and extract suggestions",
)
def upload_resume_endpoint(
    file: UploadFile = File(...),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dependency),
) -> ResumeResponse:
    resume = resume_service.upload_resume(
        session,
        settings,
        filename=file.filename,
        content_type=file.content_type,
        file_obj=file.file,
    )
    return ResumeResponse.model_validate(resume)


@router.get("", response_model=list[ResumeResponse], summary="List uploaded resumes")
def list_resumes(
    session: Session = Depends(get_db),
) -> list[ResumeResponse]:
    return [ResumeResponse.model_validate(item) for item in resume_service.list_resumes(session)]


@router.get("/{resume_id}", response_model=ResumeResponse, summary="Get resume details")
def get_resume(resume_id: int, session: Session = Depends(get_db)) -> ResumeResponse:
    return ResumeResponse.model_validate(resume_service.get_resume_or_404(session, resume_id))


@router.delete("/{resume_id}", status_code=204, summary="Delete a resume")
def delete_resume(
    resume_id: int,
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dependency),
) -> None:
    resume_service.delete_resume(session, settings, resume_id)


@router.post(
    "/{resume_id}/activate",
    response_model=ResumeResponse,
    summary="Set a resume as the active resume",
)
def activate_resume(resume_id: int, session: Session = Depends(get_db)) -> ResumeResponse:
    return ResumeResponse.model_validate(resume_service.activate_resume(session, resume_id))


@router.post(
    "/{resume_id}/extract",
    response_model=ExtractionResponse,
    summary="Run deterministic text extraction and suggestion parsing",
)
def extract_resume(
    resume_id: int,
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dependency),
) -> ExtractionResponse:
    return resume_service.extract_resume(session, settings, resume_id)


@router.get(
    "/{resume_id}/extraction",
    response_model=ExtractionResponse,
    summary="Get extraction results and suggestions",
)
def get_extraction(
    resume_id: int, session: Session = Depends(get_db)
) -> ExtractionResponse:
    resume = resume_service.get_resume_or_404(session, resume_id)
    return resume_service.build_extraction_response(session, resume.id)


@router.post(
    "/{resume_id}/extraction/confirm",
    response_model=ConfirmExtractionResponse,
    summary="Confirm or reject selected extracted suggestions",
)
def confirm_extraction(
    resume_id: int,
    payload: ConfirmExtractionRequest,
    session: Session = Depends(get_db),
) -> ConfirmExtractionResponse:
    return resume_service.confirm_extraction(session, resume_id, payload)


__all__ = ["router"]
