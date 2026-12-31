"""Schemas for user-managed application answer memory."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AnswerMemoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=2, max_length=2000)
    answer: str = Field(min_length=1, max_length=10000)
    category: str | None = Field(default=None, max_length=80)

    @field_validator("question", "answer", mode="before")
    @classmethod
    def normalize_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value


class AnswerMemoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question: str
    answer: str
    category: str | None
    use_count: int
    last_used_at: datetime | None
    created_at: datetime
    updated_at: datetime
