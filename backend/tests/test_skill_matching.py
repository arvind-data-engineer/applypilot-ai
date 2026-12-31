from __future__ import annotations

from app.matching.preprocessing import UserSkillRef
from app.matching.skill_extractor import (
    canonicalize_skill,
    compare_skill,
    normalize_skill_text,
)


def test_exact_match() -> None:
    result = compare_skill("Python", [UserSkillRef(name="Python", source="profile")])
    assert result.match_type == "EXACT"
    assert result.user_skill == "Python"
    assert result.confidence == 1.0


def test_alias_match() -> None:
    result = compare_skill("PostgreSQL", [UserSkillRef(name="Postgres", source="profile")])
    assert result.match_type == "ALIAS"
    assert result.confidence == 0.95


def test_related_match() -> None:
    result = compare_skill("PostgreSQL", [UserSkillRef(name="MySQL", source="profile")])
    assert result.match_type == "RELATED"
    assert result.confidence == 0.5


def test_missing_match() -> None:
    result = compare_skill("Kubernetes", [UserSkillRef(name="Python", source="profile")])
    assert result.match_type == "MISSING"
    assert result.user_skill is None
    assert result.confidence == 0.85


def test_unknown_empty() -> None:
    result = compare_skill("", [UserSkillRef(name="Python", source="profile")])
    assert result.match_type == "UNKNOWN"


def test_canonicalize() -> None:
    assert canonicalize_skill("k8s") == "kubernetes"
    assert normalize_skill_text("  Python 3! ") == "python 3"


def test_confirmed_resume_source_label() -> None:
    result = compare_skill("Python", [UserSkillRef(name="Python", source="confirmed_resume")])
    assert result.evidence_source == "confirmed resume items: Python"
