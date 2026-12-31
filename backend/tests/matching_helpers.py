"""Shared helpers for Phase 4 matching tests."""

from __future__ import annotations

from typing import Any, Callable

from app.matching.provider_service import ProviderError
from app.matching.schemas import (
    ExtractedRequirementsAI,
    SemanticAssessmentAI,
)


def requirement_payload(
    *,
    requirements: list[dict[str, Any]] | None = None,
    job_attributes: dict[str, Any] | None = None,
    missing_information: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "requirements": requirements
        if requirements is not None
        else [
            {
                "text": "Python",
                "category": "skill",
                "requirement_type": "required",
                "source_quote": "Python required",
                "confidence": 0.9,
            },
            {
                "text": "PostgreSQL",
                "category": "skill",
                "requirement_type": "required",
                "source_quote": "PostgreSQL required",
                "confidence": 0.9,
            },
            {
                "text": "Kubernetes",
                "category": "skill",
                "requirement_type": "required",
                "source_quote": "Kubernetes required",
                "confidence": 0.9,
            },
            {
                "text": "AWS",
                "category": "skill",
                "requirement_type": "preferred",
                "source_quote": "AWS preferred",
                "confidence": 0.8,
            },
            {
                "text": "Docker",
                "category": "skill",
                "requirement_type": "preferred",
                "source_quote": "Docker preferred",
                "confidence": 0.8,
            },
            {
                "text": "Terraform",
                "category": "skill",
                "requirement_type": "preferred",
                "source_quote": "Terraform preferred",
                "confidence": 0.8,
            },
            {
                "text": "Bachelor's degree in Computer Science",
                "category": "education",
                "requirement_type": "required",
                "source_quote": "Bachelor's degree required",
                "confidence": 0.9,
            },
            {
                "text": "AWS Data Engineer certification",
                "category": "certification",
                "requirement_type": "preferred",
                "source_quote": "AWS cert preferred",
                "confidence": 0.7,
            },
        ],
        "job_attributes": job_attributes
        if job_attributes is not None
        else {
            "seniority": "senior",
            "employment_type": "Full-time",
            "workplace_type": "hybrid",
            "location": "Austin, TX",
            "salary_range": "$120k-$160k",
        },
        "missing_information": missing_information if missing_information is not None else [],
    }


def semantic_payload(
    *,
    responsibilities_score: float = 85.0,
    experience_score: float = 80.0,
) -> dict[str, Any]:
    return {
        "responsibilities": {
            "score": responsibilities_score,
            "strengths": ["Strong pipeline experience."],
            "gaps": ["Limited ML platform work."],
            "explanation": "Profile experience aligns with the role.",
        },
        "experience": {
            "score": experience_score,
            "strengths": ["Relevant data engineering background."],
            "gaps": [],
            "explanation": "Experience matches the domain.",
        },
        "concerns": ["Some infrastructure gaps."],
    }


class FakeProvider:
    """Minimal provider double implementing generate_json."""

    def __init__(
        self,
        *,
        responses: dict[str, Any] | None = None,
        errors: dict[str, Exception] | None = None,
        provider_name: str = "groq",
        model: str = "llama-3.3-70b-versatile",
    ) -> None:
        self.responses = responses or {}
        self.errors = errors or {}
        self.provider_name = provider_name
        self.model = model
        self.calls: list[dict[str, Any]] = []

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_content: str,
        schema: type[Any],
        purpose: str = "matching",
    ) -> Any:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_content": user_content,
                "schema": schema,
                "purpose": purpose,
            }
        )
        if purpose in self.errors:
            raise self.errors[purpose]
        if purpose in self.responses:
            return schema.model_validate(self.responses[purpose])
        # Default canned responses by purpose.
        if purpose == "requirement_extraction":
            return schema.model_validate(requirement_payload())
        if purpose == "semantic_assessment":
            return schema.model_validate(semantic_payload())
        raise RuntimeError(f"No canned response for purpose {purpose!r}")


def make_fake_provider(
    *,
    req: dict[str, Any] | None = None,
    sem: dict[str, Any] | None = None,
    errors: dict[str, Exception] | None = None,
    **kwargs: Any,
) -> FakeProvider:
    responses: dict[str, Any] = {}
    if req is not None:
        responses["requirement_extraction"] = req
    else:
        responses["requirement_extraction"] = requirement_payload()
    if sem is not None:
        responses["semantic_assessment"] = sem
    else:
        responses["semantic_assessment"] = semantic_payload()
    return FakeProvider(responses=responses, errors=errors or {}, **kwargs)


def provider_error(code: str) -> ProviderError:
    return ProviderError(code)


__all__ = [
    "FakeProvider",
    "make_fake_provider",
    "provider_error",
    "requirement_payload",
    "semantic_payload",
]
