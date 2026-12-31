"""Service layer for resume upload, storage, extraction and confirmation."""

from __future__ import annotations

import hashlib
import io
import logging
import os
import re
import uuid
import zipfile
from pathlib import Path
from typing import Any, BinaryIO

from docx import Document
from pydantic import EmailStr, HttpUrl, TypeAdapter, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

import pymupdf
from app.core.config import Settings
from app.core.errors import AppError
from app.models.profile import (
    LOCAL_OWNER_KEY,
    ProfileEducation,
    ProfileExperience,
    ProfileSkill,
    UserProfile,
    utcnow,
)
from app.models.resume import Resume, ResumeExtraction, ResumeExtractionItem
from app.schemas.profile import (
    EducationCreate,
    ExperienceCreate,
    SkillCreate,
    normalize_skill_name,
)
from app.schemas.resume import (
    ConfirmExtractionRequest,
    ConfirmExtractionResponse,
    ExtractionItemResponse,
    ExtractionResponse,
    ResumeResponse,
)
from app.services.extraction import (
    ExtractionError,
    ParsedSuggestion,
    extract_text,
    parse_resume_text,
)
from app.services.profile_service import ensure_profile, get_profile

logger = logging.getLogger(__name__)

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ALLOWED_EXTENSIONS: dict[str, tuple[str, str]] = {
    ".pdf": ("pdf", "application/pdf"),
    ".docx": ("docx", DOCX_MIME),
}
CHUNK_SIZE = 1024 * 1024
MAX_TEXT_STORED = 500_000

_email_adapter = TypeAdapter(EmailStr)
_url_adapter = TypeAdapter(HttpUrl)


# --- Storage helpers ---


def ensure_storage_dir(settings: Settings) -> Path:
    root = settings.resume_storage_dir
    root.mkdir(parents=True, exist_ok=True)
    return root


def resolve_stored_path(settings: Settings, stored_filename: str) -> Path:
    """Resolve an internal filename strictly inside the storage directory."""
    if (
        not stored_filename
        or Path(stored_filename).name != stored_filename
        or ".." in stored_filename
        or "/" in stored_filename
        or "\\" in stored_filename
    ):
        raise ExtractionError("The stored resume file reference is invalid.")
    root = ensure_storage_dir(settings).resolve()
    candidate = (root / stored_filename).resolve()
    if candidate.parent != root:
        raise ExtractionError("The stored resume file reference is invalid.")
    return candidate


def _sanitize_original_filename(filename: str | None) -> str:
    name = (filename or "").replace("\\", "/")
    name = name.split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    name = name.strip(". ")
    if not name:
        return "resume"
    return name[:255]


def _validate_resume_content(extension: str, data: bytes) -> None:
    if not data:
        raise AppError("The file is empty.", code="invalid_file_content", status_code=400)
    if extension == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise AppError(
                "The file content is not a valid PDF document.",
                code="invalid_file_content",
                status_code=400,
            )
        document = None
        try:
            document = pymupdf.open(stream=data, filetype="pdf")
            if document.page_count < 0:
                raise ValueError("invalid page count")
        except Exception as exc:  # noqa: BLE001
            raise AppError(
                "The file content is not a valid PDF document.",
                code="invalid_file_content",
                status_code=400,
            ) from exc
        finally:
            if document is not None:
                try:
                    document.close()
                except Exception:  # noqa: BLE001
                    pass
        return

    if extension == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("missing document part")
            Document(io.BytesIO(data))
        except Exception as exc:  # noqa: BLE001
            raise AppError(
                "The file content is not a valid DOCX document.",
                code="invalid_file_content",
                status_code=400,
            ) from exc
        return

    raise AppError(
        "Only PDF and DOCX files are supported.",
        code="invalid_file_type",
        status_code=400,
    )


def _read_upload_limited(file_obj: BinaryIO, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = file_obj.read(CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise AppError(
                "The resume exceeds the maximum allowed file size.",
                code="file_too_large",
                status_code=413,
            )
        chunks.append(chunk)
    return b"".join(chunks)


# --- Queries ---


def _resume_query(owner_key: str):
    return select(Resume).where(Resume.owner_key == owner_key)


def list_resumes(session: Session, owner_key: str = LOCAL_OWNER_KEY) -> list[Resume]:
    statement = _resume_query(owner_key).order_by(Resume.uploaded_at.desc(), Resume.id.desc())
    return list(session.scalars(statement).all())


def get_resume_or_404(session: Session, resume_id: int, owner_key: str = LOCAL_OWNER_KEY) -> Resume:
    statement = _resume_query(owner_key).where(Resume.id == resume_id)
    resume = session.scalar(statement)
    if resume is None:
        raise AppError("Resume not found.", code="resume_not_found", status_code=404)
    return resume


def _get_extraction(session: Session, resume_id: int) -> ResumeExtraction | None:
    statement = select(ResumeExtraction).where(ResumeExtraction.resume_id == resume_id)
    return session.scalar(statement)


# --- Upload / delete / activate ---


def upload_resume(
    session: Session,
    settings: Settings,
    *,
    filename: str | None,
    content_type: str | None,
    file_obj: BinaryIO,
    owner_key: str = LOCAL_OWNER_KEY,
) -> Resume:
    original_filename = _sanitize_original_filename(filename)
    extension = Path(original_filename).suffix.casefold()
    if extension not in ALLOWED_EXTENSIONS:
        raise AppError(
            "Only PDF and DOCX files are supported.",
            code="invalid_file_type",
            status_code=400,
        )
    file_type, expected_mime = ALLOWED_EXTENSIONS[extension]
    media_type = (content_type or "").split(";", 1)[0].strip().lower()
    if media_type != expected_mime:
        raise AppError(
            "The file MIME type does not match the file extension.",
            code="invalid_file_type",
            status_code=400,
        )

    data = _read_upload_limited(file_obj, settings.resume_max_upload_bytes)
    _validate_resume_content(extension, data)

    sha256 = hashlib.sha256(data).hexdigest()
    duplicate = session.scalar(
        _resume_query(owner_key).where(Resume.sha256 == sha256)
    )
    if duplicate is not None:
        raise AppError(
            "This resume file has already been uploaded.",
            code="duplicate_resume",
            status_code=409,
        )

    max_version = session.scalar(
        select(func.max(Resume.version_number)).where(Resume.owner_key == owner_key)
    )
    version_number = int(max_version or 0) + 1
    active_count = session.scalar(
        select(func.count(Resume.id)).where(
            Resume.owner_key == owner_key, Resume.is_active.is_(True)
        )
    )
    is_active = not active_count

    root = ensure_storage_dir(settings)
    stored_filename = f"{uuid.uuid4().hex}{extension}"
    final_path = resolve_stored_path(settings, stored_filename)
    temp_path = root / f".{stored_filename}.tmp"
    try:
        temp_path.write_bytes(data)
        os.replace(temp_path, final_path)
    except OSError as exc:
        temp_path.unlink(missing_ok=True)
        final_path.unlink(missing_ok=True)
        raise AppError(
            "The resume could not be stored.",
            code="storage_error",
            status_code=500,
        ) from exc

    resume = Resume(
        owner_key=owner_key,
        original_filename=original_filename,
        stored_filename=stored_filename,
        file_type=file_type,
        mime_type=expected_mime,
        file_size_bytes=len(data),
        sha256=sha256,
        version_number=version_number,
        is_active=is_active,
        extraction_status="PENDING",
    )
    session.add(resume)
    try:
        session.commit()
    except Exception:
        session.rollback()
        final_path.unlink(missing_ok=True)
        raise
    session.refresh(resume)

    run_extraction(session, settings, resume, owner_key=owner_key)
    session.refresh(resume)
    return resume


def delete_resume(
    session: Session, settings: Settings, resume_id: int, owner_key: str = LOCAL_OWNER_KEY
) -> None:
    resume = get_resume_or_404(session, resume_id, owner_key)
    stored_filename = resume.stored_filename
    was_active = resume.is_active
    session.delete(resume)
    session.flush()
    if was_active:
        replacement = session.scalar(
            _resume_query(owner_key)
            .where(Resume.is_active.is_(False))
            .order_by(Resume.uploaded_at.desc(), Resume.id.desc())
        )
        if replacement is not None:
            replacement.is_active = True
            replacement.updated_at = utcnow()
    session.commit()

    try:
        path = resolve_stored_path(settings, stored_filename)
        path.unlink(missing_ok=True)
    except (OSError, ExtractionError):
        logger.warning("Stored resume file cleanup failed for resume_id=%s", resume_id)


def activate_resume(
    session: Session, resume_id: int, owner_key: str = LOCAL_OWNER_KEY
) -> Resume:
    resume = get_resume_or_404(session, resume_id, owner_key)
    others = session.scalars(_resume_query(owner_key)).all()
    for item in others:
        if item.id == resume.id:
            item.is_active = True
        elif item.is_active:
            item.is_active = False
        item.updated_at = utcnow()
    session.commit()
    session.refresh(resume)
    return resume


# --- Extraction ---


def run_extraction(
    session: Session,
    settings: Settings,
    resume: Resume,
    owner_key: str = LOCAL_OWNER_KEY,
) -> Resume:
    """Run deterministic extraction and store unverified suggestions."""
    extraction = _get_extraction(session, resume.id)
    if extraction is None:
        extraction = ResumeExtraction(resume_id=resume.id, status="PROCESSING", extractor="deterministic")
        session.add(extraction)
    else:
        extraction.status = "PROCESSING"
        extraction.extractor = "deterministic"
        extraction.error_message = None
    resume.extraction_status = "PROCESSING"
    resume.extraction_error = None
    session.commit()
    session.refresh(extraction)

    status = "FAILED"
    extracted_text: str | None = None
    error_message: str | None = None
    suggestions: list[ParsedSuggestion] = []
    try:
        path = resolve_stored_path(settings, resume.stored_filename)
        if not path.is_file():
            raise ExtractionError("The stored resume file could not be found.")
        content = path.read_bytes()
        extracted_text = extract_text(resume.file_type, content) or ""
        suggestions = parse_resume_text(extracted_text)
        status = "COMPLETED" if suggestions else "NEEDS_REVIEW"
        extracted_text = extracted_text[:MAX_TEXT_STORED]
    except ExtractionError as exc:
        status = "FAILED"
        error_message = str(exc)
        extracted_text = None
        suggestions = []
    except Exception as exc:  # noqa: BLE001 - keep the resume record intact
        logger.error("Resume extraction failed for resume_id=%s: %s", resume.id, type(exc).__name__)
        status = "FAILED"
        error_message = "Resume text extraction failed."
        extracted_text = None
        suggestions = []

    now = utcnow()
    extraction.status = status
    extraction.extracted_text = extracted_text
    extraction.error_message = error_message
    extraction.extracted_at = now if status in {"COMPLETED", "NEEDS_REVIEW"} else None
    extraction.updated_at = now

    session.execute(
        delete(ResumeExtractionItem).where(ResumeExtractionItem.extraction_id == extraction.id)
    )
    for suggestion in suggestions:
        session.add(
            ResumeExtractionItem(
                extraction_id=extraction.id,
                item_type=suggestion.item_type,
                field_name=suggestion.field_name,
                label=suggestion.label,
                suggested_value=suggestion.suggested_value,
                evidence=suggestion.evidence,
                status="suggested",
            )
        )

    resume.extraction_status = status
    resume.extraction_error = error_message
    resume.extracted_at = extraction.extracted_at
    resume.updated_at = now
    session.commit()
    session.expire_all()
    session.refresh(resume)
    return resume


def extract_resume(
    session: Session, settings: Settings, resume_id: int, owner_key: str = LOCAL_OWNER_KEY
) -> ExtractionResponse:
    resume = get_resume_or_404(session, resume_id, owner_key)
    run_extraction(session, settings, resume, owner_key=owner_key)
    return build_extraction_response(session, resume_id)


def _values_equal(field_name: str, first: str, second: str) -> bool:
    if field_name == "email":
        return first.strip().casefold() == second.strip().casefold()
    if field_name in {"linkedin_url", "github_url"}:
        return first.strip().rstrip("/").casefold() == second.strip().rstrip("/").casefold()
    return first.strip() == second.strip()


def build_extraction_response(session: Session, resume_id: int) -> ExtractionResponse:
    extraction = _get_extraction(session, resume_id)
    if extraction is None:
        raise AppError(
            "No extraction result exists for this resume.",
            code="extraction_not_found",
            status_code=404,
        )
    profile = get_profile(session)
    items: list[ExtractionItemResponse] = []
    for item in extraction.items:
        existing_value: str | None = None
        has_conflict = False
        if item.item_type == "profile_field" and item.field_name and profile is not None:
            raw_existing = getattr(profile, item.field_name, None)
            if raw_existing is not None:
                existing_value = str(raw_existing)
                suggested = item.suggested_value.get("value") if isinstance(item.suggested_value, dict) else None
                if suggested is not None:
                    has_conflict = not _values_equal(item.field_name, existing_value, str(suggested))
        items.append(
            ExtractionItemResponse(
                id=item.id,
                item_type=item.item_type,
                field_name=item.field_name,
                label=item.label,
                suggested_value=item.suggested_value,
                reviewed_value=item.reviewed_value,
                evidence=item.evidence,
                status=item.status,
                existing_value=existing_value,
                has_conflict=has_conflict,
            )
        )
    return ExtractionResponse(
        resume_id=extraction.resume_id,
        status=extraction.status,
        extractor=extraction.extractor,
        extracted_text=extraction.extracted_text,
        error_message=extraction.error_message,
        extracted_at=extraction.extracted_at,
        items=items,
    )


# --- Confirmation workflow ---


def _invalid_value(label: str) -> AppError:
    return AppError(
        f"The suggested value for {label} is not valid.",
        code="invalid_suggestion_value",
        status_code=400,
    )


def _validate_profile_field_value(field_name: str, raw_value: Any, label: str) -> dict[str, str]:
    if not isinstance(raw_value, dict) or "value" not in raw_value:
        raise _invalid_value(label)
    value = raw_value["value"]
    try:
        if field_name == "email":
            if not isinstance(value, str):
                raise ValueError("email must be text")
            return {"value": str(_email_adapter.validate_python(value.strip()))}
        if field_name in {"linkedin_url", "github_url"}:
            if not isinstance(value, str):
                raise ValueError("url must be text")
            return {"value": str(_url_adapter.validate_python(value.strip()))}
        if field_name in {"full_name", "phone"}:
            if not isinstance(value, str) or not value.strip():
                raise ValueError("value must be text")
            cleaned = value.strip()
            max_len = 200 if field_name == "full_name" else 50
            if len(cleaned) > max_len:
                raise ValueError("value is too long")
            return {"value": cleaned}
    except (ValidationError, ValueError) as exc:
        raise _invalid_value(label) from exc
    raise _invalid_value(label)


def _validate_confirm_value(item: ResumeExtractionItem, raw_value: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (database values, JSON-safe reviewed values)."""
    if item.item_type == "profile_field":
        if not item.field_name:
            raise _invalid_value(item.label)
        cleaned = _validate_profile_field_value(item.field_name, raw_value, item.label)
        return cleaned, cleaned

    try:
        if item.item_type == "skill":
            payload = SkillCreate.model_validate(raw_value)
            return payload.model_dump(), payload.model_dump(mode="json")
        if item.item_type == "experience":
            experience_payload = ExperienceCreate.model_validate(raw_value)
            return experience_payload.model_dump(), experience_payload.model_dump(mode="json")
        if item.item_type == "education":
            education_payload = EducationCreate.model_validate(raw_value)
            return education_payload.model_dump(), education_payload.model_dump(mode="json")
    except ValidationError as exc:
        raise _invalid_value(item.label) from exc
    raise _invalid_value(item.label)


def confirm_extraction(
    session: Session,
    resume_id: int,
    payload: ConfirmExtractionRequest,
    owner_key: str = LOCAL_OWNER_KEY,
) -> ConfirmExtractionResponse:
    resume = get_resume_or_404(session, resume_id, owner_key)
    extraction = _get_extraction(session, resume.id)
    if extraction is None:
        raise AppError(
            "No extraction result exists for this resume.",
            code="extraction_not_found",
            status_code=404,
        )
    item_map = {item.id: item for item in extraction.items}
    profile = get_profile(session, owner_key)

    validated: list[tuple[Any, ResumeExtractionItem, dict[str, Any], dict[str, Any]]] = []
    conflicts: list[dict[str, Any]] = []
    for request_item in payload.items:
        item = item_map.get(request_item.item_id)
        if item is None:
            raise AppError("Extraction item not found.", code="item_not_found", status_code=404)
        if item.status != "suggested":
            raise AppError(
                "This suggestion has already been reviewed.",
                code="item_already_reviewed",
                status_code=409,
            )
        if request_item.action == "reject":
            validated.append((request_item, item, {}, {}))
            continue
        raw_value = request_item.value if request_item.value is not None else item.suggested_value
        db_values, json_values = _validate_confirm_value(item, raw_value)
        if item.item_type == "profile_field" and item.field_name:
            existing = getattr(profile, item.field_name, None) if profile is not None else None
            if existing is not None:
                new_value = db_values.get("value")
                if (
                    new_value is not None
                    and not _values_equal(item.field_name, str(existing), str(new_value))
                    and not request_item.overwrite_existing
                ):
                    conflicts.append(
                        {
                            "item_id": item.id,
                            "field_name": item.field_name,
                            "existing_value": str(existing),
                            "suggested_value": str(new_value),
                        }
                    )
        validated.append((request_item, item, db_values, json_values))

    if conflicts:
        raise AppError(
            "Extracted values conflict with your saved profile. Confirm overwrite explicitly.",
            code="profile_conflict",
            status_code=409,
            details=conflicts,
        )

    applied = 0
    skipped: list[str] = []
    profile_obj = profile
    now = utcnow()
    for request_item, item, db_values, json_values in validated:
        if request_item.action == "reject":
            item.status = "rejected"
            item.reviewed_value = request_item.value
            item.updated_at = now
            continue

        if item.item_type == "profile_field" and item.field_name:
            profile_obj = ensure_profile(session, owner_key)
            setattr(profile_obj, item.field_name, db_values["value"])
            applied += 1
        elif item.item_type == "skill":
            profile_obj = ensure_profile(session, owner_key)
            normalized = normalize_skill_name(db_values["name"])
            existing_skill = session.scalar(
                select(ProfileSkill.id)
                .join(UserProfile)
                .where(
                    UserProfile.owner_key == owner_key,
                    ProfileSkill.name_normalized == normalized,
                )
            )
            if existing_skill is not None:
                skipped.append(f"Skill '{db_values['name']}' already exists.")
            elif profile_obj is not None:
                skill = ProfileSkill(
                    profile_id=profile_obj.id,
                    name_normalized=normalized,
                    **db_values,
                )
                session.add(skill)
                session.flush()
                item.target_id = skill.id
                applied += 1
        elif item.item_type == "experience":
            profile_obj = ensure_profile(session, owner_key)
            experience = ProfileExperience(profile_id=profile_obj.id, **db_values)
            session.add(experience)
            session.flush()
            item.target_id = experience.id
            applied += 1
        elif item.item_type == "education":
            profile_obj = ensure_profile(session, owner_key)
            education = ProfileEducation(profile_id=profile_obj.id, **db_values)
            session.add(education)
            session.flush()
            item.target_id = education.id
            applied += 1

        item.status = "confirmed"
        item.reviewed_value = json_values
        item.updated_at = now

    if profile_obj is not None:
        profile_obj.updated_at = now
    session.commit()
    session.expire_all()
    extraction_response = build_extraction_response(session, resume_id)
    return ConfirmExtractionResponse(
        processed=len(validated),
        applied=applied,
        skipped=skipped,
        items=extraction_response.items,
    )


__all__ = [
    "ResumeResponse",
    "activate_resume",
    "build_extraction_response",
    "confirm_extraction",
    "delete_resume",
    "ensure_storage_dir",
    "extract_resume",
    "get_resume_or_404",
    "list_resumes",
    "resolve_stored_path",
    "run_extraction",
    "upload_resume",
]
