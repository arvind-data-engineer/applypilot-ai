"""Pydantic schemas for resume upload, extraction and review endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ResumeResponse(BaseModel):
    """Public resume metadata. Never includes internal storage paths."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    original_filename: str
    file_type: str
    mime_type: str
    file_size_bytes: int
    sha256: str
    version_number: int
    is_active: bool
    extraction_status: str
    extraction_error: str | None
    extracted_at: datetime | None
    uploaded_at: datetime
    updated_at: datetime


class ExtractionItemResponse(BaseModel):
    """One extracted suggestion with conflict information against the profile."""

    id: int
    item_type: str
    field_name: str | None
    label: str
    suggested_value: dict[str, Any]
    reviewed_value: dict[str, Any] | None
    evidence: str | None
    status: str
    existing_value: str | None = None
    has_conflict: bool = False


class ExtractionResponse(BaseModel):
    """Current extraction result for a resume. Items are unverified suggestions."""

    resume_id: int
    status: str
    extractor: str
    extracted_text: str | None
    error_message: str | None
    extracted_at: datetime | None
    items: list[ExtractionItemResponse]


class ConfirmItemRequest(BaseModel):
    """Confirm or reject one extracted suggestion.

    ``value`` optionally overrides the suggested value (user edits).
    ``overwrite_existing`` is required to replace a non-empty, different
    profile field.
    """

    model_config = ConfigDict(extra="forbid")

    item_id: int
    action: Literal["confirm", "reject"]
    value: dict[str, Any] | None = None
    overwrite_existing: bool = False


class ConfirmExtractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ConfirmItemRequest] = Field(min_length=1, max_length=200)


class ConfirmExtractionResponse(BaseModel):
    processed: int
    applied: int
    skipped: list[str]
    items: list[ExtractionItemResponse]


__all__ = [
    "ConfirmExtractionRequest",
    "ConfirmExtractionResponse",
    "ConfirmItemRequest",
    "ExtractionItemResponse",
    "ExtractionResponse",
    "ResumeResponse",
]
