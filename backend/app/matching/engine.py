"""Orchestration for requirement extraction, semantic assessment and scoring."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.matching.evidence import EvidenceDraft, build_evidence
from app.matching.preprocessing import (
    ProfileContext,
    build_job_payload,
    job_has_descriptive_text,
)
from app.matching.prompts import (
    PROMPT_VERSION,
    REQUIREMENT_EXTRACTION_SYSTEM_PROMPT,
    SEMANTIC_ASSESSMENT_SYSTEM_PROMPT,
    build_requirement_extraction_user_content,
    build_semantic_assessment_user_content,
)
from app.matching.provider_service import AIProviderClient
from app.matching.schemas import (
    ExtractedRequirementsAI,
    SemanticAssessmentAI,
)
from app.matching.scoring import (
    CATEGORY_KEYS,
    MATCHING_ALGORITHM_VERSION,
    EducationItemResult,
    PreferenceComponentResult,
    categorize_match,
    clamp_score,
    combine_overall,
    compute_confidence,
    evaluate_education_item,
    evaluate_preferences,
    parse_required_experience_years,
    score_education,
    score_experience,
    score_preferences,
    score_responsibilities,
    score_skills,
)
from app.matching.skill_extractor import SkillComparison, compare_skill


@dataclass
class RequirementExtractionResult:
    requirements: ExtractedRequirementsAI
    provider: str
    model: str
    prompt_version: str
    injection_flags: list[str] = field(default_factory=list)


@dataclass
class MatchComputation:
    required_skills: list[str]
    preferred_skills: list[str]
    category_scores: dict[str, float | None]
    category_explanations: dict[str, str]
    overall_score: float
    confidence: float
    data_completeness: float
    match_category: str
    strengths: list[str]
    missing_skills: list[str]
    concerns: list[str]
    evidence: list[EvidenceDraft]
    explanation: dict[str, Any]
    provider: str
    model: str
    prompt_version: str
    algorithm_version: str = MATCHING_ALGORITHM_VERSION


def extract_job_requirements(
    job: Any, provider: AIProviderClient
) -> RequirementExtractionResult:
    """Run AI requirement extraction for one job posting."""
    job_payload = build_job_payload(job)
    parsed = provider.generate_json(
        system_prompt=REQUIREMENT_EXTRACTION_SYSTEM_PROMPT,
        user_content=build_requirement_extraction_user_content(job_payload),
        schema=ExtractedRequirementsAI,
        purpose="requirement_extraction",
    )
    return RequirementExtractionResult(
        requirements=parsed,
        provider=provider.provider_name,
        model=provider.model,
        prompt_version=PROMPT_VERSION,
        injection_flags=list(job_payload.get("prompt_injection_flags") or []),
    )


def assess_job_semantics(
    job: Any,
    context: ProfileContext,
    requirements: ExtractedRequirementsAI,
    provider: AIProviderClient,
) -> SemanticAssessmentAI:
    """Run AI semantic evaluation for responsibilities and experience relevance."""
    job_payload = build_job_payload(job)
    requirements_payload = requirements.model_dump(mode="json")
    job_payload.pop("prompt_injection_flags", None)
    return provider.generate_json(
        system_prompt=SEMANTIC_ASSESSMENT_SYSTEM_PROMPT,
        user_content=build_semantic_assessment_user_content(
            job_payload=job_payload,
            profile_payload=context.prompt_payload(),
            requirements_payload=requirements_payload,
        ),
        schema=SemanticAssessmentAI,
        purpose="semantic_assessment",
    )


def _dedupe(items: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        text = " ".join(str(item).split())
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(text[:400])
        if len(result) >= limit:
            break
    return result


def _extraction_confidence(requirements: ExtractedRequirementsAI) -> float:
    scored = [
        item.confidence
        for item in requirements.requirements
        if item.requirement_type in {"required", "preferred"}
    ]
    if not scored:
        return 0.0
    return max(0.0, min(1.0, sum(scored) / len(scored)))


def compute_match(
    *,
    job: Any,
    context: ProfileContext,
    requirements: ExtractedRequirementsAI,
    semantic: SemanticAssessmentAI,
    weights: dict[str, float],
    provider: str,
    model: str,
    injection_flags: list[str] | None = None,
) -> MatchComputation:
    """Calculate an explainable, deterministic match from validated inputs."""
    job_has_text = job_has_descriptive_text(job)
    required_skill_items = [
        item
        for item in requirements.requirements
        if item.category == "skill" and item.requirement_type == "required"
    ]
    preferred_skill_items = [
        item
        for item in requirements.requirements
        if item.category == "skill" and item.requirement_type == "preferred"
    ]
    required_skill_results: list[SkillComparison] = [
        compare_skill(item.text, context.skills) for item in required_skill_items
    ]
    preferred_skill_results: list[SkillComparison] = [
        compare_skill(item.text, context.skills) for item in preferred_skill_items
    ]

    skills_result = score_skills(required_skill_results, preferred_skill_results)

    required_years, required_years_quote, required_years_source = (
        parse_required_experience_years(job, requirements)
    )
    profile_years = context.effective_years_experience
    semantic_experience_score = (
        clamp_score(semantic.experience.score) if job_has_text else None
    )
    semantic_responsibilities_score = (
        clamp_score(semantic.responsibilities.score) if job_has_text else None
    )
    experience_result = score_experience(
        profile_years=profile_years,
        required_years=required_years,
        semantic_score=semantic_experience_score,
        profile_has_experience_data=bool(context.experiences),
    )
    responsibilities_result = score_responsibilities(
        semantic_responsibilities_score, job_has_text
    )

    education_results: list[EducationItemResult] = []
    for item in requirements.requirements:
        if item.category not in {"education", "certification"}:
            continue
        if item.requirement_type not in {"required", "preferred"}:
            continue
        education_results.append(
            evaluate_education_item(
                item.text,
                item.category,
                item.requirement_type == "required",
                context,
            )
        )
    education_result = score_education(education_results)

    preference_components: list[PreferenceComponentResult] = evaluate_preferences(
        job, context
    )
    preferences_result = score_preferences(preference_components)

    category_results = {
        "skills": skills_result,
        "experience": experience_result,
        "responsibilities": responsibilities_result,
        "education": education_result,
        "preferences": preferences_result,
    }
    category_scores: dict[str, float | None] = {
        key: category_results[key].score for key in CATEGORY_KEYS
    }
    category_explanations = {
        key: category_results[key].explanation for key in CATEGORY_KEYS
    }

    overall_score, data_completeness = combine_overall(category_scores, weights)

    evidence = build_evidence(
        job=job,
        context=context,
        requirements=requirements,
        required_skill_results=required_skill_results,
        preferred_skill_results=preferred_skill_results,
        education_results=education_results,
        preference_components=preference_components,
        semantic=semantic,
        required_years=required_years,
        required_years_quote=required_years_quote,
        required_years_source=required_years_source,
        profile_years=profile_years,
        job_has_text=job_has_text,
    )

    available_categories = [key for key in CATEGORY_KEYS if category_scores[key] is not None]
    covered_categories = [
        key
        for key in available_categories
        if any(row.category == key for row in evidence)
    ]
    evidence_coverage = (
        len(covered_categories) / len(available_categories)
        if available_categories
        else 0.0
    )
    extraction_confidence = _extraction_confidence(requirements)
    confidence = compute_confidence(
        data_completeness, extraction_confidence, evidence_coverage
    )
    match_category = categorize_match(overall_score)

    strengths: list[str] = []
    for comparison, is_required in [
        *((item, True) for item in required_skill_results),
        *((item, False) for item in preferred_skill_results),
    ]:
        if comparison.match_type in {"EXACT", "ALIAS"}:
            label = "required" if is_required else "preferred"
            strengths.append(
                f"Verified {label} skill match for {comparison.job_skill}: "
                f"{comparison.user_skill} ({comparison.evidence_source})."
            )
    if job_has_text:
        strengths.extend(semantic.responsibilities.strengths[:5])
        strengths.extend(semantic.experience.strengths[:5])
    if (
        required_years is not None
        and profile_years is not None
        and profile_years >= required_years
    ):
        strengths.append(
            f"Verified experience ({profile_years:g} years) meets the required "
            f"{required_years:g} years."
        )
    for item in education_results:
        if item.matched_value >= 1.0:
            strengths.append(f"Verified {item.category} requirement: {item.text}.")
    for component in preference_components:
        if component.available and component.matched:
            strengths.append(f"{component.name} preference matches: {component.explanation}")

    missing_skills: list[str] = []
    for comparison, is_required in [
        *((item, True) for item in required_skill_results),
        *((item, False) for item in preferred_skill_results),
    ]:
        if comparison.match_type == "MISSING":
            label = "required" if is_required else "preferred"
            missing_skills.append(
                f"{comparison.job_skill} ({label}; not found in verified profile "
                "or confirmed resume)."
            )

    concerns: list[str] = []
    if job_has_text:
        concerns.extend(semantic.responsibilities.gaps[:5])
        concerns.extend(semantic.experience.gaps[:5])
        concerns.extend(semantic.concerns[:5])
    for comparison in required_skill_results:
        if comparison.match_type == "RELATED":
            concerns.append(
                f"Required skill {comparison.job_skill} has only a related verified "
                f"skill ({comparison.user_skill}); it is not an exact match."
            )
    for item in education_results:
        if item.is_required and item.matched_value < 1.0:
            concerns.append(f"{item.text}: {item.explanation}")
    for component in preference_components:
        if component.available and component.matched is False:
            concerns.append(component.explanation)
    if job.salary_min is None and job.salary_max is None:
        concerns.append("Salary information is unavailable for this job.")
    if not context.has_profile:
        concerns.append(
            "No verified professional profile is stored; the match uses limited data."
        )
    elif not context.skills:
        concerns.append("No verified skills are stored in the profile.")
    if not job_has_text:
        concerns.append(
            "The job posting has little or no descriptive text; role alignment "
            "cannot be evaluated reliably."
        )
    if context.resume_id is None:
        concerns.append(
            "No active resume is available; matching uses the verified profile only."
        )

    strengths = _dedupe(strengths, 12)
    missing_skills = _dedupe(missing_skills, 30)
    concerns = _dedupe(concerns, 15)

    missing_information: list[str] = list(requirements.missing_information)
    source_labels = {
        "profile": "Verified professional profile",
        "profile_summary_and_experience": "Profile summary and work experience",
        "skills": "Verified skills",
        "education_and_certifications": "Verified education and certifications",
        "resume": "Active resume",
    }
    for source in context.missing_sources:
        missing_information.append(source_labels.get(source, source))
    if job.salary_min is None and job.salary_max is None:
        missing_information.append("Salary range")
    if required_years is None:
        missing_information.append("Required years of experience")
    if job.workplace_type == "unknown":
        missing_information.append("Workplace type")
    if not job.job_location:
        missing_information.append("Job location")
    if job.employment_type is None:
        missing_information.append("Employment type")
    missing_information = _dedupe(missing_information, 30)

    category_summary = "; ".join(
        f"{key}: {category_scores[key]:.2f}%"
        if category_scores[key] is not None
        else f"{key}: not scored (insufficient data)"
        for key in CATEGORY_KEYS
    )
    explanation: dict[str, Any] = {
        "summary": (
            f"Overall match {overall_score:.2f}% with {confidence:.1f}% confidence and "
            f"{data_completeness:.1f}% data completeness. Category scores: {category_summary}."
        ),
        "category_explanations": category_explanations,
        "missing_information": missing_information,
        "prompt_injection_flags": list(injection_flags or []),
        "data_sources": {
            "profile_available": context.has_profile,
            "skills_count": len(context.skills),
            "experiences_count": len(context.experiences),
            "education_count": len(context.education),
            "certifications_count": len(context.certifications),
            "resume_id": context.resume_id,
            "resume_version": context.resume_version,
            "confirmed_resume_item_count": len(context.confirmed_resume_items),
        },
        "weights_used": {key: float(weights[key]) for key in CATEGORY_KEYS},
        "algorithm_version": MATCHING_ALGORITHM_VERSION,
        "prompt_version": PROMPT_VERSION,
        "provider": provider,
        "model": model,
        "confidence_formula": (
            "50% data completeness + 30% extraction confidence + 20% evidence coverage"
        ),
        "methodology": (
            "Category scores combine deterministic comparisons with validated AI "
            "semantic scores for responsibilities and experience relevance. The final "
            "score is a weighted average over categories with enough data to score, "
            "calculated by application logic."
        ),
    }

    return MatchComputation(
        required_skills=[item.text for item in required_skill_items],
        preferred_skills=[item.text for item in preferred_skill_items],
        category_scores=category_scores,
        category_explanations=category_explanations,
        overall_score=overall_score,
        confidence=confidence,
        data_completeness=data_completeness,
        match_category=match_category,
        strengths=strengths,
        missing_skills=missing_skills,
        concerns=concerns,
        evidence=evidence,
        explanation=explanation,
        provider=provider,
        model=model,
        prompt_version=PROMPT_VERSION,
    )


__all__ = [
    "MatchComputation",
    "RequirementExtractionResult",
    "assess_job_semantics",
    "compute_match",
    "extract_job_requirements",
]
