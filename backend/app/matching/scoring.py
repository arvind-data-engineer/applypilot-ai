"""Deterministic scoring helpers for the matching engine.

The final score is always calculated here from validated category scores and
configured weights. AI semantic output only feeds two category inputs and is
clamped and combined by this module.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from app.matching.preprocessing import ProfileContext, canonical_hash
from app.matching.schemas import ExtractedRequirementsAI
from app.matching.skill_extractor import MATCH_TYPE_MULTIPLIERS, SkillComparison
from app.services.job_normalization import normalize_employment_type

CATEGORY_KEYS: tuple[str, ...] = (
    "skills",
    "experience",
    "responsibilities",
    "education",
    "preferences",
)

DEFAULT_WEIGHTS: dict[str, float] = {
    "skills": 35.0,
    "experience": 25.0,
    "responsibilities": 20.0,
    "education": 10.0,
    "preferences": 10.0,
}

MATCHING_ALGORITHM_VERSION = "1.0.0"
HIGH_MATCH_THRESHOLD = 75.0
MEDIUM_MATCH_THRESHOLD = 50.0
YEAR_REGEX = re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b", re.IGNORECASE)

_EDUCATION_STOPWORDS = {
    "degree",
    "field",
    "related",
    "equivalent",
    "preferred",
    "required",
    "minimum",
    "years",
    "experience",
    "with",
    "from",
    "have",
    "must",
    "nice",
    "plus",
    "your",
    "work",
}


@dataclass(frozen=True)
class CategoryResult:
    score: float | None
    explanation: str
    available: bool
    provider: str = "deterministic"


@dataclass(frozen=True)
class EducationItemResult:
    text: str
    category: str
    is_required: bool
    matched_value: float
    match_type: str
    user_evidence: str | None
    explanation: str


@dataclass(frozen=True)
class PreferenceComponentResult:
    name: str
    available: bool
    matched: bool | None
    job_evidence: str | None
    user_evidence: str | None
    explanation: str


def clamp_score(value: float) -> float:
    if value is None or math.isnan(value) or math.isinf(value):
        return 0.0
    return round(max(0.0, min(100.0, float(value))), 2)


def validate_weights(weights: dict[str, Any]) -> dict[str, float]:
    """Validate weights and require the total to be 100."""
    if not isinstance(weights, dict):
        raise ValueError("Weights must be an object.")
    result: dict[str, float] = {}
    for key in CATEGORY_KEYS:
        if key not in weights:
            raise ValueError(f"Missing weight for '{key}'.")
        raw = weights[key]
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError(f"Weight for '{key}' must be a number.")
        value = float(raw)
        if math.isnan(value) or math.isinf(value) or value < 0 or value > 100:
            raise ValueError(f"Weight for '{key}' must be between 0 and 100.")
        result[key] = round(value, 4)
    extra = set(weights.keys()) - set(CATEGORY_KEYS)
    if extra:
        raise ValueError("Unknown weight categories are not allowed.")
    total = sum(result.values())
    if abs(total - 100.0) > 0.01:
        raise ValueError("Scoring weights must total 100.")
    return result


def weights_fingerprint(weights: dict[str, float]) -> str:
    return canonical_hash({key: round(float(weights[key]), 4) for key in CATEGORY_KEYS})


def parse_required_experience_years(
    job: Any, requirements: ExtractedRequirementsAI
) -> tuple[float | None, str | None, str | None]:
    """Return (years, source quote, source reference) for required experience."""
    if job.minimum_experience_years is not None:
        return (
            float(job.minimum_experience_years),
            f"Job posting lists a minimum of {job.minimum_experience_years} years of experience.",
            "job.minimum_experience_years",
        )
    candidates: list[tuple[str, str | None, str]] = []
    for item in requirements.requirements:
        if item.category == "experience" and item.requirement_type in {"required", "preferred"}:
            candidates.append((item.text, item.source_quote or item.text, "extracted_requirements"))
        elif item.category == "experience" and item.requirement_type == "inferred":
            candidates.append((item.text, item.source_quote or item.text, "extracted_requirements"))
    for text, quote, reference in candidates:
        match = YEAR_REGEX.search(text)
        if match:
            return float(match.group(1)), quote, reference
    if job.requirements:
        match = YEAR_REGEX.search(job.requirements)
        if match:
            return float(match.group(1)), match.group(0), "job.requirements"
    return None, None, None


def score_skills(
    required: list[SkillComparison], preferred: list[SkillComparison]
) -> CategoryResult:
    groups: list[tuple[list[SkillComparison], float]] = []
    if required and preferred:
        groups = [(required, 0.7), (preferred, 0.3)]
    elif required:
        groups = [(required, 1.0)]
    elif preferred:
        groups = [(preferred, 1.0)]
    if not groups:
        return CategoryResult(
            score=None,
            explanation="No required or preferred skills were extracted from the job posting.",
            available=False,
        )
    weighted_sum = 0.0
    total_weight = 0.0
    matched_count = 0
    total_count = 0
    for comparisons, group_weight in groups:
        for comparison in comparisons:
            multiplier = MATCH_TYPE_MULTIPLIERS.get(comparison.match_type, 0.0)
            weighted_sum += group_weight * multiplier
            total_weight += group_weight
            total_count += 1
            if multiplier > 0:
                matched_count += 1
    score = clamp_score((weighted_sum / total_weight) * 100.0) if total_weight else None
    explanation = (
        f"{matched_count} of {total_count} required/preferred skills have a verified "
        "match or partial related match."
    )
    return CategoryResult(score=score, explanation=explanation, available=True, provider="deterministic")


def score_experience(
    *,
    profile_years: float | None,
    required_years: float | None,
    semantic_score: float | None,
    profile_has_experience_data: bool,
) -> CategoryResult:
    if (
        profile_years is None
        and not profile_has_experience_data
        and required_years is None
        and semantic_score is None
    ):
        return CategoryResult(
            score=None,
            explanation="No experience requirement and no verified experience data are available.",
            available=False,
        )

    years_fit: float | None = None
    years_note = ""
    if required_years is not None and required_years > 0:
        if profile_years is None:
            years_fit = 0.0
            years_note = (
                f"Verified experience is unknown; {required_years:g} years are required."
            )
        elif profile_years >= required_years:
            years_fit = 100.0
            years_note = (
                f"Verified experience ({profile_years:g} years) meets the required "
                f"{required_years:g} years."
            )
        else:
            years_fit = clamp_score((profile_years / required_years) * 100.0)
            years_note = (
                f"Verified experience ({profile_years:g} years) is below the required "
                f"{required_years:g} years."
            )

    semantic = clamp_score(semantic_score) if semantic_score is not None else None
    if years_fit is not None and semantic is not None:
        score = clamp_score(0.6 * years_fit + 0.4 * semantic)
        explanation = f"{years_note} Semantic relevance score: {semantic:.2f}%."
    elif years_fit is not None:
        score = clamp_score(years_fit)
        explanation = years_note
    elif semantic is not None:
        if profile_years is None and not profile_has_experience_data:
            score = clamp_score(semantic * 0.6)
            explanation = (
                "No verified experience is stored, so semantic relevance receives "
                "reduced credit."
            )
        else:
            score = clamp_score(semantic)
            explanation = "No explicit years requirement; score uses semantic relevance."
    else:
        return CategoryResult(
            score=None,
            explanation="Experience could not be evaluated with the available data.",
            available=False,
        )
    return CategoryResult(score=score, explanation=explanation, available=True, provider="mixed")


def score_responsibilities(
    semantic_score: float | None, job_has_text: bool
) -> CategoryResult:
    if not job_has_text or semantic_score is None:
        return CategoryResult(
            score=None,
            explanation="The job posting has no descriptive text for role alignment.",
            available=False,
        )
    score = clamp_score(semantic_score)
    return CategoryResult(
        score=score,
        explanation=f"AI semantic role alignment score, validated and clamped: {score:.2f}%.",
        available=True,
        provider="ai",
    )


def _education_level(text: str | None) -> int | None:
    if not text:
        return None
    normalized = text.lower().replace("’", "'")
    if re.search(r"\b(phd|ph\.d|doctorate|doctoral)\b", normalized):
        return 5
    if re.search(r"\b(master|masters|master's|msc|m\.sc|mba|m\.ba|ms|m\.s)\b", normalized):
        return 4
    if re.search(r"\b(bachelor|bachelors|bachelor's|bsc|b\.sc|ba|b\.a|bs|b\.s|undergraduate)\b", normalized):
        return 3
    if re.search(r"\b(associate|associates|associate's|diploma)\b", normalized):
        return 2
    if re.search(r"\b(high school|highschool|ged)\b", normalized):
        return 1
    return None


def _tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    words = re.findall(r"[a-z0-9+#]{3,}", text.lower())
    return {word for word in words if word not in _EDUCATION_STOPWORDS}


def _profile_education_level(context: ProfileContext) -> int | None:
    levels = [
        _education_level(str(item.get("degree") or ""))
        for item in context.education
        if item.get("degree")
    ]
    present = [level for level in levels if level is not None]
    return max(present) if present else None


def _profile_education_text(context: ProfileContext) -> str:
    parts: list[str] = []
    for item in context.education:
        for key in ("degree", "field_of_study", "institution_name"):
            value = item.get(key)
            if value:
                parts.append(str(value))
    return " ".join(parts)


def evaluate_education_item(
    text: str, category: str, is_required: bool, context: ProfileContext
) -> EducationItemResult:
    if category == "certification":
        required_tokens = _tokens(text)
        required_norm = " ".join(text.lower().split())
        for cert in context.certifications:
            cert_norm = " ".join(cert.lower().split())
            if not cert_norm:
                continue
            cert_tokens = _tokens(cert)
            if (
                cert_norm in required_norm
                or required_norm in cert_norm
                or len(cert_tokens & required_tokens) >= 2
            ):
                return EducationItemResult(
                    text=text,
                    category=category,
                    is_required=is_required,
                    matched_value=1.0,
                    match_type="EXACT",
                    user_evidence=f"profile certifications: {cert}",
                    explanation=f"Verified certification '{cert}' matches the requirement.",
                )
        return EducationItemResult(
            text=text,
            category=category,
            is_required=is_required,
            matched_value=0.0,
            match_type="MISSING",
            user_evidence=(
                "profile certifications: " + ", ".join(context.certifications)
                if context.certifications
                else None
            ),
            explanation=(
                f"Required certification '{text}' could not be verified in the profile."
                if context.certifications
                else "No verified certifications are stored in the profile."
            ),
        )

    # Education requirement
    required_level = _education_level(text)
    profile_level = _profile_education_level(context)
    if required_level is not None:
        if profile_level is None:
            return EducationItemResult(
                text=text,
                category=category,
                is_required=is_required,
                matched_value=0.0,
                match_type="MISSING",
                user_evidence=None,
                explanation="No verified education records are stored in the profile.",
            )
        if profile_level >= required_level:
            return EducationItemResult(
                text=text,
                category=category,
                is_required=is_required,
                matched_value=1.0,
                match_type="EXACT",
                user_evidence=_profile_education_text(context)[:300] or None,
                explanation="A verified education record meets the required degree level.",
            )
        return EducationItemResult(
            text=text,
            category=category,
            is_required=is_required,
            matched_value=0.0,
            match_type="MISSING",
            user_evidence=_profile_education_text(context)[:300] or None,
            explanation="Verified education does not reach the required degree level.",
        )

    required_tokens = _tokens(text)
    if not context.education:
        return EducationItemResult(
            text=text,
            category=category,
            is_required=is_required,
            matched_value=0.0,
            match_type="MISSING",
            user_evidence=None,
            explanation="No verified education records are stored in the profile.",
        )
    profile_tokens = _tokens(_profile_education_text(context))
    if required_tokens and required_tokens & profile_tokens:
        return EducationItemResult(
            text=text,
            category=category,
            is_required=is_required,
            matched_value=1.0,
            match_type="EXACT",
            user_evidence=_profile_education_text(context)[:300] or None,
            explanation="Verified education records match the required field of study.",
        )
    return EducationItemResult(
        text=text,
        category=category,
        is_required=is_required,
        matched_value=0.0,
        match_type="MISSING",
        user_evidence=_profile_education_text(context)[:300] or None,
        explanation="Verified education records do not confirm this requirement.",
    )


def score_education(
    results: list[EducationItemResult],
) -> CategoryResult:
    if not results:
        return CategoryResult(
            score=None,
            explanation="No education or certification requirements were extracted.",
            available=False,
        )
    required = [item for item in results if item.is_required]
    preferred = [item for item in results if not item.is_required]
    groups: list[tuple[list[EducationItemResult], float]] = []
    if required and preferred:
        groups = [(required, 0.7), (preferred, 0.3)]
    elif required:
        groups = [(required, 1.0)]
    else:
        groups = [(preferred, 1.0)]
    weighted = 0.0
    total = 0.0
    matched = 0
    for items, group_weight in groups:
        for item in items:
            weighted += group_weight * item.matched_value
            total += group_weight
            if item.matched_value > 0:
                matched += 1
    score = clamp_score((weighted / total) * 100.0) if total else None
    return CategoryResult(
        score=score,
        explanation=f"{matched} of {len(results)} education/certification requirements are verified.",
        available=True,
        provider="deterministic",
    )


def evaluate_preferences(job: Any, context: ProfileContext) -> list[PreferenceComponentResult]:
    components: list[PreferenceComponentResult] = []

    # Workplace type vs preferred work arrangement.
    job_workplace = job.workplace_type if job.workplace_type in {"remote", "hybrid", "onsite"} else None
    user_arrangement = context.work_arrangement
    if job_workplace is not None and user_arrangement is not None:
        matched = user_arrangement == "flexible" or job_workplace == user_arrangement
        components.append(
            PreferenceComponentResult(
                name="Workplace type",
                available=True,
                matched=matched,
                job_evidence=f"workplace_type: {job_workplace}",
                user_evidence=f"profile work_arrangement: {user_arrangement}",
                explanation=(
                    f"Job workplace type '{job_workplace}' matches the preferred "
                    f"work arrangement '{user_arrangement}'."
                    if matched
                    else f"Job workplace type '{job_workplace}' differs from the preferred "
                    f"work arrangement '{user_arrangement}'."
                ),
            )
        )

    # Location preference.
    job_location_text = " ".join(
        part for part in (job.job_location, job.country) if part and part.strip()
    )
    preferred_locations = list(context.preferred_work_locations)
    fallback_location = " ".join(
        part for part in (context.city, context.state, context.country) if part
    )
    if job_location_text and (preferred_locations or fallback_location):
        job_tokens = _tokens(job_location_text)
        location_is_remote = job_workplace == "remote" or "remote" in job_location_text.lower()
        if location_is_remote:
            pref_text = " ".join(preferred_locations + [fallback_location]).lower()
            matched = "remote" in pref_text
        else:
            preferred_text = " ".join(preferred_locations + [fallback_location])
            preferred_tokens = _tokens(preferred_text)
            matched = bool(job_tokens & preferred_tokens)
        user_evidence = (
            "profile preferred_work_locations: " + ", ".join(preferred_locations)
            if preferred_locations
            else f"profile location: {fallback_location}"
        )
        components.append(
            PreferenceComponentResult(
                name="Location",
                available=True,
                matched=matched,
                job_evidence=f"job_location: {job_location_text}",
                user_evidence=user_evidence,
                explanation=(
                    f"Job location '{job_location_text}' matches the stored location preference."
                    if matched
                    else f"Job location '{job_location_text}' differs from the stored location preference."
                ),
            )
        )

    # Employment type preference.
    if job.employment_type and context.preferred_employment_types:
        preferred_types = {
            normalize_employment_type(item) for item in context.preferred_employment_types
        }
        matched = job.employment_type in preferred_types
        components.append(
            PreferenceComponentResult(
                name="Employment type",
                available=True,
                matched=matched,
                job_evidence=f"employment_type: {job.employment_type}",
                user_evidence="profile preferred_employment_types: "
                + ", ".join(context.preferred_employment_types),
                explanation=(
                    f"Employment type '{job.employment_type}' is in the preferred employment types."
                    if matched
                    else f"Employment type '{job.employment_type}' is not in the preferred employment types."
                ),
            )
        )

    return components


def score_preferences(components: list[PreferenceComponentResult]) -> CategoryResult:
    available = [item for item in components if item.available and item.matched is not None]
    if not available:
        return CategoryResult(
            score=None,
            explanation="Job preferences could not be compared because job or profile preference data is missing.",
            available=False,
        )
    matched = sum(1 for item in available if item.matched)
    score = clamp_score((matched / len(available)) * 100.0)
    return CategoryResult(
        score=score,
        explanation=f"{matched} of {len(available)} preference checks match.",
        available=True,
        provider="deterministic",
    )


def combine_overall(
    category_scores: dict[str, float | None], weights: dict[str, float]
) -> tuple[float, float]:
    """Return (overall score, data completeness) for available categories."""
    available_weight = 0.0
    weighted_sum = 0.0
    total_weight = sum(float(weights[key]) for key in CATEGORY_KEYS)
    if total_weight <= 0:
        return 0.0, 0.0
    for key in CATEGORY_KEYS:
        score = category_scores.get(key)
        if score is None:
            continue
        weight = float(weights[key])
        available_weight += weight
        weighted_sum += clamp_score(score) * weight
    if available_weight <= 0:
        return 0.0, 0.0
    overall = clamp_score(weighted_sum / available_weight)
    completeness = clamp_score((available_weight / total_weight) * 100.0)
    return overall, completeness


def compute_confidence(
    completeness: float, extraction_confidence: float, evidence_coverage: float
) -> float:
    """Combine completeness, extraction confidence and evidence coverage (0-100)."""
    value = (
        0.5 * clamp_score(completeness)
        + 0.3 * clamp_score(extraction_confidence * 100.0)
        + 0.2 * clamp_score(evidence_coverage * 100.0)
    )
    return round(clamp_score(value), 1)


def categorize_match(score: float) -> str:
    if score >= HIGH_MATCH_THRESHOLD:
        return "high"
    if score >= MEDIUM_MATCH_THRESHOLD:
        return "medium"
    return "low"


__all__ = [
    "CATEGORY_KEYS",
    "DEFAULT_WEIGHTS",
    "HIGH_MATCH_THRESHOLD",
    "MATCHING_ALGORITHM_VERSION",
    "MEDIUM_MATCH_THRESHOLD",
    "CategoryResult",
    "EducationItemResult",
    "PreferenceComponentResult",
    "categorize_match",
    "clamp_score",
    "combine_overall",
    "compute_confidence",
    "evaluate_education_item",
    "evaluate_preferences",
    "parse_required_experience_years",
    "score_education",
    "score_experience",
    "score_preferences",
    "score_responsibilities",
    "score_skills",
    "validate_weights",
    "weights_fingerprint",
]
