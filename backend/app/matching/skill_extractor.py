"""Controlled, testable skill normalization, alias and related-skill matching.

The alias and related maps are explicit data. AI-generated aliases are never
accepted without validation against this controlled mapping.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.matching.preprocessing import UserSkillRef

# Canonical skill -> recognized aliases. All entries are normalized on load.
SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "python": ("python", "python3", "python 3"),
    "javascript": ("javascript", "js", "ecmascript"),
    "typescript": ("typescript", "ts"),
    "postgresql": (
        "postgresql",
        "postgresql database",
        "postgres",
        "postgres db",
        "psql",
    ),
    "mysql": ("mysql", "my sql"),
    "sql": ("sql", "structured query language"),
    "sql server": ("sql server", "mssql", "microsoft sql server"),
    "aws": ("aws", "amazon web services"),
    "azure": ("azure", "microsoft azure"),
    "gcp": ("gcp", "google cloud platform", "google cloud"),
    "docker": ("docker",),
    "kubernetes": ("kubernetes", "k8s"),
    "react": ("react", "react.js", "reactjs"),
    "angular": ("angular", "angular.js", "angularjs"),
    "java": ("java",),
    "c#": ("c#", "csharp", "c sharp"),
    "mongodb": ("mongodb", "mongo"),
    "spark": ("spark", "apache spark"),
    "airflow": ("airflow", "apache airflow"),
    "git": ("git",),
    "github": ("github",),
    "rest api": ("rest api", "restful api", "restful services", "rest"),
    "machine learning": ("machine learning", "ml"),
    "pandas": ("pandas",),
    "tableau": ("tableau",),
    "power bi": ("power bi", "powerbi"),
    "linux": ("linux",),
    "dbt": ("dbt",),
    "snowflake": ("snowflake",),
    "databricks": ("databricks",),
    "ci/cd": ("ci/cd", "cicd", "ci cd"),
    "terraform": ("terraform",),
    "excel": ("excel", "microsoft excel"),
    "nlp": ("nlp", "natural language processing"),
    "go": ("go", "golang"),
    "rust": ("rust",),
}

# Related technologies receive partial credit only. They are never exact matches.
# Python/Java, React/Angular and AWS/Azure are intentionally not exact equivalents.
RELATED_SKILLS: dict[str, dict[str, float]] = {
    "postgresql": {"mysql": 0.5},
    "mysql": {"postgresql": 0.5, "sql server": 0.4},
    "sql server": {"mysql": 0.4},
    "aws": {"azure": 0.4, "gcp": 0.4},
    "azure": {"aws": 0.4, "gcp": 0.4},
    "gcp": {"aws": 0.4, "azure": 0.4},
    "docker": {"kubernetes": 0.4},
    "kubernetes": {"docker": 0.4},
    "git": {"github": 0.5},
    "github": {"git": 0.5},
    "spark": {"databricks": 0.4},
    "databricks": {"spark": 0.4},
    "machine learning": {"nlp": 0.4},
    "nlp": {"machine learning": 0.4},
}

MATCH_TYPE_MULTIPLIERS: dict[str, float] = {
    "EXACT": 1.0,
    "ALIAS": 1.0,
    "RELATED": 0.5,
    "MISSING": 0.0,
    "UNKNOWN": 0.0,
}


def normalize_skill_text(value: str | None) -> str:
    if not value:
        return ""
    text = value.strip().lower().replace("’", "'")
    text = re.sub(r"[^\w\s+#/.-]", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .-")
    return text


def _build_alias_index() -> dict[str, str]:
    index: dict[str, str] = {}
    for canonical, aliases in SKILL_ALIASES.items():
        canonical_norm = normalize_skill_text(canonical)
        index[canonical_norm] = canonical_norm
        for alias in aliases:
            index[normalize_skill_text(alias)] = canonical_norm
    return index


_ALIAS_INDEX = _build_alias_index()


def canonicalize_skill(value: str | None) -> str | None:
    """Return the canonical skill key, or the normalized text when unmapped."""
    normalized = normalize_skill_text(value)
    if not normalized:
        return None
    return _ALIAS_INDEX.get(normalized, normalized)


def source_label(source: str) -> str:
    if source == "confirmed_resume":
        return "confirmed resume items"
    return "profile skills"


@dataclass(frozen=True)
class SkillComparison:
    """Result of comparing one job skill requirement with verified user skills."""

    job_skill: str
    user_skill: str | None
    match_type: str
    evidence_source: str | None
    confidence: float
    explanation: str


def compare_skill(job_skill: str, user_skills: list[UserSkillRef]) -> SkillComparison:
    """Compare one job skill requirement against verified user skills."""
    job_norm = normalize_skill_text(job_skill)
    job_canonical = canonicalize_skill(job_skill)
    if not job_norm or job_canonical is None:
        return SkillComparison(
            job_skill=job_skill,
            user_skill=None,
            match_type="UNKNOWN",
            evidence_source=None,
            confidence=0.0,
            explanation="The requirement text is empty or cannot be normalized.",
        )

    # 1. Exact normalized match.
    for user in user_skills:
        if normalize_skill_text(user.name) == job_norm:
            return SkillComparison(
                job_skill=job_skill,
                user_skill=user.name,
                match_type="EXACT",
                evidence_source=f"{source_label(user.source)}: {user.name}",
                confidence=1.0,
                explanation=f"Verified skill '{user.name}' exactly matches '{job_skill}'.",
            )

    # 2. Recognized alias / canonical match.
    for user in user_skills:
        if canonicalize_skill(user.name) == job_canonical:
            return SkillComparison(
                job_skill=job_skill,
                user_skill=user.name,
                match_type="ALIAS",
                evidence_source=f"{source_label(user.source)}: {user.name}",
                confidence=0.95,
                explanation=(
                    f"Verified skill '{user.name}' is a recognized alias of '{job_skill}'."
                ),
            )

    # 3. Related technology with lower confidence and partial credit only.
    related_map = RELATED_SKILLS.get(job_canonical, {})
    best: tuple[float, UserSkillRef] | None = None
    for user in user_skills:
        user_canonical = canonicalize_skill(user.name)
        if user_canonical and user_canonical in related_map:
            weight = related_map[user_canonical]
            if best is None or weight > best[0]:
                best = (weight, user)
    if best is not None:
        weight, user = best
        return SkillComparison(
            job_skill=job_skill,
            user_skill=user.name,
            match_type="RELATED",
            evidence_source=f"{source_label(user.source)}: {user.name}",
            confidence=weight,
            explanation=(
                f"Verified skill '{user.name}' is related to '{job_skill}', "
                "but it is not an exact match."
            ),
        )

    return SkillComparison(
        job_skill=job_skill,
        user_skill=None,
        match_type="MISSING",
        evidence_source=None,
        confidence=0.85,
        explanation=(
            f"No verified profile skill or confirmed resume skill matches '{job_skill}'."
        ),
    )


__all__ = [
    "MATCH_TYPE_MULTIPLIERS",
    "RELATED_SKILLS",
    "SKILL_ALIASES",
    "SkillComparison",
    "canonicalize_skill",
    "compare_skill",
    "normalize_skill_text",
    "source_label",
]
