"""Evidence record construction for explainable matching results."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.matching.preprocessing import ProfileContext
from app.matching.schemas import ExtractedRequirementsAI, SemanticAssessmentAI
from app.matching.scoring import (
    EducationItemResult,
    PreferenceComponentResult,
    clamp_score,
)
from app.matching.skill_extractor import SkillComparison


@dataclass(frozen=True)
class EvidenceDraft:
    category: str
    requirement: str
    user_evidence: str | None
    job_evidence: str | None
    match_type: str
    confidence: float
    explanation: str
    source_reference: str | None = None


def _excerpt(value: str | None, max_chars: int = 300) -> str | None:
    if not value:
        return None
    text = " ".join(value.split())
    if not text:
        return None
    return text[:max_chars]


def _job_excerpt(job: Any) -> str | None:
    for value in (job.requirements, job.qualifications, job.responsibilities, job.description):
        excerpt = _excerpt(value)
        if excerpt:
            return excerpt
    return None


def _semantic_match_type(score: float) -> str:
    if score >= 75:
        return "EXACT"
    if score >= 40:
        return "RELATED"
    if score > 0:
        return "MISSING"
    return "UNKNOWN"


def build_evidence(
    *,
    job: Any,
    context: ProfileContext,
    requirements: ExtractedRequirementsAI,
    required_skill_results: list[SkillComparison],
    preferred_skill_results: list[SkillComparison],
    education_results: list[EducationItemResult],
    preference_components: list[PreferenceComponentResult],
    semantic: SemanticAssessmentAI,
    required_years: float | None,
    required_years_quote: str | None,
    required_years_source: str | None,
    profile_years: float | None,
    job_has_text: bool,
) -> list[EvidenceDraft]:
    evidence: list[EvidenceDraft] = []
    quote_by_text: dict[str, str] = {}
    for item in requirements.requirements:
        if item.source_quote:
            quote_by_text[item.text.strip().casefold()] = item.source_quote

    def _skill_rows(comparisons: list[SkillComparison], required: bool) -> None:
        for comparison in comparisons:
            label = "required" if required else "preferred"
            quote = quote_by_text.get(comparison.job_skill.strip().casefold())
            job_evidence = quote or _job_excerpt(job)
            if comparison.user_skill:
                user_evidence = comparison.evidence_source
            else:
                user_evidence = (
                    "No verified profile skill or confirmed resume skill matches this requirement."
                )
            evidence.append(
                EvidenceDraft(
                    category="skills",
                    requirement=f"{comparison.job_skill} ({label})",
                    user_evidence=user_evidence,
                    job_evidence=job_evidence,
                    match_type=comparison.match_type,
                    confidence=round(clamp_score(comparison.confidence * 100.0), 1),
                    explanation=comparison.explanation,
                    source_reference="job_posting" if job_evidence else None,
                )
            )

    _skill_rows(required_skill_results, True)
    _skill_rows(preferred_skill_results, False)

    if not required_skill_results and not preferred_skill_results:
        evidence.append(
            EvidenceDraft(
                category="skills",
                requirement="Job skill requirements",
                user_evidence=None,
                job_evidence=_job_excerpt(job),
                match_type="UNKNOWN",
                confidence=0.0,
                explanation=(
                    "No required or preferred skills were extracted from the posting, "
                    "so the skills category is not scored."
                ),
                source_reference="job_posting",
            )
        )

    if not context.has_profile:
        evidence.append(
            EvidenceDraft(
                category="skills",
                requirement="Verified professional profile",
                user_evidence=None,
                job_evidence=None,
                match_type="UNKNOWN",
                confidence=0.0,
                explanation=(
                    "No verified professional profile is stored. Missing profile data "
                    "never receives positive credit."
                ),
                source_reference="profile",
            )
        )

    # Experience: years requirement plus AI semantic relevance.
    if required_years is not None or profile_years is not None or job_has_text:
        if required_years is not None:
            requirement_text = f"At least {required_years:g} years of relevant experience"
        else:
            requirement_text = "Relevant work experience"
        if profile_years is None:
            user_evidence = "No verified total years of experience are available."
            match_type = "UNKNOWN" if required_years is not None else "UNKNOWN"
            explanation = (
                f"{required_years:g} years are required, but verified experience is unavailable."
                if required_years is not None
                else "No verified work experience is stored in the profile."
            )
        elif required_years is not None and profile_years >= required_years:
            user_evidence = f"Verified experience: {profile_years:g} years."
            match_type = "EXACT"
            explanation = (
                f"Verified experience meets the {required_years:g}-year requirement."
            )
        elif required_years is not None:
            user_evidence = f"Verified experience: {profile_years:g} years."
            match_type = "MISSING"
            explanation = (
                f"Verified experience is below the {required_years:g}-year requirement."
            )
        else:
            user_evidence = f"Verified experience: {profile_years:g} years."
            match_type = "EXACT"
            explanation = "Verified work experience is available for evaluation."
        evidence.append(
            EvidenceDraft(
                category="experience",
                requirement=requirement_text,
                user_evidence=user_evidence,
                job_evidence=required_years_quote or _job_excerpt(job),
                match_type=match_type,
                confidence=100.0 if profile_years is not None else 0.0,
                explanation=explanation,
                source_reference=required_years_source or ("profile" if profile_years is not None else None),
            )
        )

    if job_has_text:
        experience_user = (
            "; ".join(
                f"{item.get('job_title')} at {item.get('company_name')}"
                for item in context.experiences[:3]
                if item.get("job_title") or item.get("company_name")
            )
            or _excerpt(context.summary)
        )
        exp_score = clamp_score(semantic.experience.score)
        exp_explanation = semantic.experience.explanation or "AI semantic experience assessment."
        if semantic.experience.gaps:
            exp_explanation = (
                f"{exp_explanation} Gaps: " + "; ".join(semantic.experience.gaps[:3])
            )
        evidence.append(
            EvidenceDraft(
                category="experience",
                requirement="Relevant work experience (semantic assessment)",
                user_evidence=experience_user
                or "No verified work experience is stored in the profile.",
                job_evidence=_job_excerpt(job),
                match_type=_semantic_match_type(exp_score),
                confidence=exp_score,
                explanation=f"{exp_explanation} (AI semantic score: {exp_score:.2f}%)",
                source_reference="ai_semantic_assessment",
            )
        )

        resp_score = clamp_score(semantic.responsibilities.score)
        resp_explanation = (
            semantic.responsibilities.explanation or "AI semantic responsibilities assessment."
        )
        if semantic.responsibilities.gaps:
            resp_explanation = (
                f"{resp_explanation} Gaps: " + "; ".join(semantic.responsibilities.gaps[:3])
            )
        profile_role = _excerpt(
            " | ".join(
                part
                for part in (
                    context.current_job_title,
                    context.summary,
                    "; ".join(
                        f"{item.get('job_title')} at {item.get('company_name')}"
                        for item in context.experiences[:3]
                        if item.get("job_title") or item.get("company_name")
                    ),
                )
                if part
            )
        )
        job_resp = _excerpt(job.responsibilities or job.description)
        evidence.append(
            EvidenceDraft(
                category="responsibilities",
                requirement=f"Role responsibilities for {job.title}",
                user_evidence=profile_role,
                job_evidence=job_resp,
                match_type=_semantic_match_type(resp_score),
                confidence=resp_score,
                explanation=f"{resp_explanation} (AI semantic score: {resp_score:.2f}%)",
                source_reference="ai_semantic_assessment",
            )
        )
    else:
        evidence.append(
            EvidenceDraft(
                category="responsibilities",
                requirement=f"Role responsibilities for {job.title}",
                user_evidence=None,
                job_evidence=None,
                match_type="UNKNOWN",
                confidence=0.0,
                explanation=(
                    "The job posting has no descriptive text, so role alignment "
                    "cannot be evaluated."
                ),
                source_reference="job_posting",
            )
        )

    # Education and certifications.
    for item in education_results:
        label = "required" if item.is_required else "preferred"
        kind = "Certification" if item.category == "certification" else "Education"
        evidence.append(
            EvidenceDraft(
                category="education",
                requirement=f"{kind}: {item.text} ({label})",
                user_evidence=item.user_evidence,
                job_evidence=_job_excerpt(job),
                match_type=item.match_type,
                confidence=100.0 if item.matched_value >= 1.0 else (0.0 if item.user_evidence is None else 85.0),
                explanation=item.explanation,
                source_reference="profile",
            )
        )

    # Preferences.
    for component in preference_components:
        if not component.available or component.matched is None:
            continue
        evidence.append(
            EvidenceDraft(
                category="preferences",
                requirement=component.name,
                user_evidence=component.user_evidence,
                job_evidence=component.job_evidence,
                match_type="EXACT" if component.matched else "MISSING",
                confidence=100.0 if component.matched else 90.0,
                explanation=component.explanation,
                source_reference="profile_preferences" if component.matched else "job_posting",
            )
        )

    return evidence[:120]


__all__ = ["EvidenceDraft", "build_evidence"]
