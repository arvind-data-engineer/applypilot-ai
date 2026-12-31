"""Structured Pydantic schemas for validated AI responses."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_text(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = " ".join(
            "".join(ch for ch in value if ch == "\n" or ch == "\t" or ord(ch) >= 32).split()
        )
        return cleaned or None
    return value


RequirementType = Literal["required", "preferred", "inferred", "unknown"]
RequirementCategory = Literal[
    "skill", "experience", "education", "certification", "domain", "responsibility"
]


class RequirementItemAI(BaseModel):
    """One extracted qualification from the job posting."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=300)
    category: RequirementCategory
    requirement_type: RequirementType
    source_quote: str | None = Field(default=None, max_length=1000)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)

    @field_validator("text", "source_quote", mode="before")
    @classmethod
    def normalize_text(cls, value: object) -> object:
        return _clean_text(value)

    @field_validator("text")
    @classmethod
    def text_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Requirement text must not be blank.")
        return cleaned


class JobAttributesAI(BaseModel):
    """Job attributes reported by extraction. Missing values stay null."""

    model_config = ConfigDict(extra="forbid")

    seniority: str | None = Field(default=None, max_length=100)
    employment_type: str | None = Field(default=None, max_length=60)
    workplace_type: Literal["remote", "hybrid", "onsite", "unknown"] = "unknown"
    location: str | None = Field(default=None, max_length=200)
    salary_range: str | None = Field(default=None, max_length=120)

    @field_validator(
        "seniority", "employment_type", "location", "salary_range", mode="before"
    )
    @classmethod
    def normalize_optional(cls, value: object) -> object:
        return _clean_text(value)


class ExtractedRequirementsAI(BaseModel):
    """Validated requirement extraction result."""

    model_config = ConfigDict(extra="forbid")

    requirements: list[RequirementItemAI] = Field(default_factory=list, max_length=80)
    job_attributes: JobAttributesAI = Field(default_factory=JobAttributesAI)
    missing_information: Annotated[list[str], Field(max_length=20)] = Field(
        default_factory=list
    )

    @field_validator("missing_information", mode="before")
    @classmethod
    def normalize_missing(cls, value: object) -> object:
        if value is None:
            return []
        if isinstance(value, list):
            cleaned: list[str] = []
            for item in value:
                text = _clean_text(item)
                if isinstance(text, str) and text:
                    cleaned.append(text[:300])
            return cleaned[:20]
        return value


class SemanticCategoryAI(BaseModel):
    """AI semantic evaluation for one soft category."""

    model_config = ConfigDict(extra="forbid")

    score: float = Field(ge=0.0, le=100.0)
    strengths: Annotated[list[str], Field(max_length=10)] = Field(default_factory=list)
    gaps: Annotated[list[str], Field(max_length=10)] = Field(default_factory=list)
    explanation: str = Field(default="", max_length=1000)

    @field_validator("strengths", "gaps", mode="before")
    @classmethod
    def normalize_lists(cls, value: object) -> object:
        if value is None:
            return []
        if isinstance(value, list):
            result: list[str] = []
            for item in value:
                text = _clean_text(item)
                if isinstance(text, str) and text:
                    result.append(text[:300])
            return result[:10]
        return value

    @field_validator("explanation", mode="before")
    @classmethod
    def normalize_explanation(cls, value: object) -> object:
        text = _clean_text(value)
        return text or ""


class SemanticAssessmentAI(BaseModel):
    """Validated AI semantic evaluation. Used only for two soft categories."""

    model_config = ConfigDict(extra="forbid")

    responsibilities: SemanticCategoryAI
    experience: SemanticCategoryAI
    concerns: Annotated[list[str], Field(max_length=10)] = Field(default_factory=list)

    @field_validator("concerns", mode="before")
    @classmethod
    def normalize_concerns(cls, value: object) -> object:
        if value is None:
            return []
        if isinstance(value, list):
            result: list[str] = []
            for item in value:
                text = _clean_text(item)
                if isinstance(text, str) and text:
                    result.append(text[:300])
            return result[:10]
        return value


__all__ = [
    "ExtractedRequirementsAI",
    "JobAttributesAI",
    "RequirementCategory",
    "RequirementItemAI",
    "RequirementType",
    "SemanticAssessmentAI",
    "SemanticCategoryAI",
]
