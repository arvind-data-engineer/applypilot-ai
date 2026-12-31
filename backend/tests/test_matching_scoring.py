from __future__ import annotations

import math

from app.matching.preprocessing import ProfileContext
from app.matching.scoring import (
    DEFAULT_WEIGHTS,
    CategoryResult,
    clamp_score,
    combine_overall,
    compute_confidence,
    score_experience,
    score_skills,
    validate_weights,
)
from app.matching.skill_extractor import SkillComparison


def test_validate_weights_totals() -> None:
    weights = dict(DEFAULT_WEIGHTS)
    assert validate_weights(weights) == {k: float(v) for k, v in DEFAULT_WEIGHTS.items()}

    bad = dict(DEFAULT_WEIGHTS)
    bad["skills"] = 40.0
    with __import__("pytest").raises(ValueError):
        validate_weights(bad)


def test_combine_overall_renormalizes() -> None:
    scores = {"skills": 100.0, "experience": None, "responsibilities": None, "education": None, "preferences": None}
    overall, completeness = combine_overall(scores, DEFAULT_WEIGHTS)
    assert overall == 100.0
    assert completeness == 35.0


def test_combine_overall_bounds() -> None:
    scores = {k: 150.0 for k in DEFAULT_WEIGHTS}
    overall, completeness = combine_overall(scores, DEFAULT_WEIGHTS)
    assert overall == 100.0
    assert completeness == 100.0


def test_clamp_score() -> None:
    assert clamp_score(None) == 0.0  # type: ignore[arg-type]
    assert clamp_score(float("nan")) == 0.0
    assert clamp_score(150.0) == 100.0
    assert clamp_score(-5.0) == 0.0


def test_compute_confidence() -> None:
    value = compute_confidence(100.0, 1.0, 1.0)
    assert value == 100.0


def test_score_skills_missing() -> None:
    result = score_skills([], [])
    assert result.available is False
    assert result.score is None


def test_score_skills_exact() -> None:
    comp = SkillComparison(
        job_skill="Python", user_skill="Python", match_type="EXACT",
        evidence_source="x", confidence=1.0, explanation="e",
    )
    result = score_skills([comp], [])
    assert result.score == 100.0
    assert result.available is True


def test_score_experience_missing_years_no_data() -> None:
    result = score_experience(
        profile_years=None,
        required_years=5.0,
        semantic_score=None,
        profile_has_experience_data=False,
    )
    assert result.score == 0.0
    assert result.available is True


def test_score_experience_semantic_only_with_profile() -> None:
    result = score_experience(
        profile_years=None,
        required_years=None,
        semantic_score=80.0,
        profile_has_experience_data=True,
    )
    assert result.score == 80.0


def test_score_experience_semantic_only_no_profile() -> None:
    result = score_experience(
        profile_years=None,
        required_years=None,
        semantic_score=80.0,
        profile_has_experience_data=False,
    )
    assert result.score == 48.0


def test_score_experience_years_and_semantic() -> None:
    result = score_experience(
        profile_years=6.0,
        required_years=5.0,
        semantic_score=80.0,
        profile_has_experience_data=True,
    )
    assert result.score == 92.0


def test_score_experience_unavailable() -> None:
    result = score_experience(
        profile_years=None,
        required_years=None,
        semantic_score=None,
        profile_has_experience_data=False,
    )
    assert result.available is False
    assert result.score is None
