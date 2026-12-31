"""Service layer for profile, employment, education and skill management."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.profile import (
    LOCAL_OWNER_KEY,
    ProfileEducation,
    ProfileExperience,
    ProfileSkill,
    UserProfile,
    utcnow,
)
from app.schemas.profile import (
    EducationCreate,
    EducationUpdate,
    ExperienceCreate,
    ExperienceUpdate,
    ProfileUpdate,
    SkillCreate,
    SkillUpdate,
    normalize_skill_name,
)

PROFILE_NOT_FOUND_MESSAGE = "No profile exists yet. Create a profile first."


def get_profile(session: Session, owner_key: str = LOCAL_OWNER_KEY) -> UserProfile | None:
    return session.scalar(select(UserProfile).where(UserProfile.owner_key == owner_key))


def get_profile_or_404(session: Session, owner_key: str = LOCAL_OWNER_KEY) -> UserProfile:
    profile = get_profile(session, owner_key)
    if profile is None:
        raise AppError(PROFILE_NOT_FOUND_MESSAGE, code="profile_not_found", status_code=404)
    return profile


def ensure_profile(session: Session, owner_key: str = LOCAL_OWNER_KEY) -> UserProfile:
    """Return the local profile, creating an empty one when it does not exist."""
    profile = get_profile(session, owner_key)
    if profile is None:
        profile = UserProfile(owner_key=owner_key)
        session.add(profile)
        session.flush()
    return profile


def _apply_profile_data(profile: UserProfile, data: dict[str, Any]) -> None:
    for field_name, value in data.items():
        if field_name in ("expected_salary", "current_salary") and value is not None:
            value = Decimal(str(value))
        setattr(profile, field_name, value)


def upsert_profile(
    session: Session, payload: ProfileUpdate, owner_key: str = LOCAL_OWNER_KEY
) -> UserProfile:
    """Create or partially update the local profile."""
    profile = ensure_profile(session, owner_key)
    data = payload.model_dump(mode="json", exclude_unset=True)
    _apply_profile_data(profile, data)
    profile.updated_at = utcnow()
    session.commit()
    session.refresh(profile)
    return profile


# --- Employment history ---


def _experience_query(owner_key: str):
    return select(ProfileExperience).join(UserProfile).where(UserProfile.owner_key == owner_key)


def list_experiences(session: Session, owner_key: str = LOCAL_OWNER_KEY) -> list[ProfileExperience]:
    statement = (
        _experience_query(owner_key)
        .order_by(ProfileExperience.start_date.desc(), ProfileExperience.id.desc())
    )
    return list(session.scalars(statement).all())


def _get_experience_or_404(
    session: Session, experience_id: int, owner_key: str = LOCAL_OWNER_KEY
) -> ProfileExperience:
    statement = _experience_query(owner_key).where(ProfileExperience.id == experience_id)
    experience = session.scalar(statement)
    if experience is None:
        raise AppError("Employment record not found.", code="experience_not_found", status_code=404)
    return experience


def _validate_experience_dates(start_date, end_date, is_current) -> None:
    if is_current and end_date is not None:
        raise AppError(
            "End date must be empty when currently working here.",
            code="invalid_date_range",
            status_code=400,
        )
    if end_date is not None and end_date < start_date:
        raise AppError(
            "End date cannot be earlier than start date.",
            code="invalid_date_range",
            status_code=400,
        )


def create_experience(
    session: Session, payload: ExperienceCreate, owner_key: str = LOCAL_OWNER_KEY
) -> ProfileExperience:
    profile = ensure_profile(session, owner_key)
    experience = ProfileExperience(profile_id=profile.id, **payload.model_dump())
    session.add(experience)
    profile.updated_at = utcnow()
    session.commit()
    session.refresh(experience)
    return experience


def update_experience(
    session: Session, experience_id: int, payload: ExperienceUpdate, owner_key: str = LOCAL_OWNER_KEY
) -> ProfileExperience:
    experience = _get_experience_or_404(session, experience_id, owner_key)
    data = payload.model_dump(exclude_unset=True)

    for required_field, label in (
        ("company_name", "Company name"),
        ("job_title", "Job title"),
        ("start_date", "Start date"),
        ("is_current", "Currently working here"),
    ):
        if required_field in data and data[required_field] is None:
            raise AppError(f"{label} is required.", code="validation_error", status_code=400)

    if data.get("technologies", "unset") is None:
        data["technologies"] = []

    start_date = data.get("start_date", experience.start_date)
    end_date = data.get("end_date", experience.end_date)
    is_current = data.get("is_current", experience.is_current)
    _validate_experience_dates(start_date, end_date, is_current)

    for field_name, value in data.items():
        setattr(experience, field_name, value)
    experience.updated_at = utcnow()
    session.commit()
    session.refresh(experience)
    return experience


def delete_experience(session: Session, experience_id: int, owner_key: str = LOCAL_OWNER_KEY) -> None:
    experience = _get_experience_or_404(session, experience_id, owner_key)
    profile = experience.profile
    session.delete(experience)
    if profile is not None:
        profile.updated_at = utcnow()
    session.commit()


# --- Education history ---


def _education_query(owner_key: str):
    return select(ProfileEducation).join(UserProfile).where(UserProfile.owner_key == owner_key)


def list_education(session: Session, owner_key: str = LOCAL_OWNER_KEY) -> list[ProfileEducation]:
    statement = _education_query(owner_key).order_by(
        ProfileEducation.start_date.desc().nulls_last(), ProfileEducation.id.desc()
    )
    return list(session.scalars(statement).all())


def _get_education_or_404(
    session: Session, education_id: int, owner_key: str = LOCAL_OWNER_KEY
) -> ProfileEducation:
    statement = _education_query(owner_key).where(ProfileEducation.id == education_id)
    education = session.scalar(statement)
    if education is None:
        raise AppError("Education record not found.", code="education_not_found", status_code=404)
    return education


def _validate_education_dates(start_date, end_date, is_current) -> None:
    if is_current and end_date is not None:
        raise AppError(
            "End date must be empty when currently studying.",
            code="invalid_date_range",
            status_code=400,
        )
    if start_date is not None and end_date is not None and end_date < start_date:
        raise AppError(
            "End date cannot be earlier than start date.",
            code="invalid_date_range",
            status_code=400,
        )


def create_education(
    session: Session, payload: EducationCreate, owner_key: str = LOCAL_OWNER_KEY
) -> ProfileEducation:
    profile = ensure_profile(session, owner_key)
    education = ProfileEducation(profile_id=profile.id, **payload.model_dump())
    session.add(education)
    profile.updated_at = utcnow()
    session.commit()
    session.refresh(education)
    return education


def update_education(
    session: Session, education_id: int, payload: EducationUpdate, owner_key: str = LOCAL_OWNER_KEY
) -> ProfileEducation:
    education = _get_education_or_404(session, education_id, owner_key)
    data = payload.model_dump(exclude_unset=True)

    for required_field, label in (
        ("institution_name", "Institution name"),
        ("is_current", "Currently studying"),
    ):
        if required_field in data and data[required_field] is None:
            raise AppError(f"{label} is required.", code="validation_error", status_code=400)

    start_date = data.get("start_date", education.start_date)
    end_date = data.get("end_date", education.end_date)
    is_current = data.get("is_current", education.is_current)
    _validate_education_dates(start_date, end_date, is_current)

    for field_name, value in data.items():
        setattr(education, field_name, value)
    education.updated_at = utcnow()
    session.commit()
    session.refresh(education)
    return education


def delete_education(session: Session, education_id: int, owner_key: str = LOCAL_OWNER_KEY) -> None:
    education = _get_education_or_404(session, education_id, owner_key)
    profile = education.profile
    session.delete(education)
    if profile is not None:
        profile.updated_at = utcnow()
    session.commit()


# --- Skills ---


def _skill_query(owner_key: str):
    return select(ProfileSkill).join(UserProfile).where(UserProfile.owner_key == owner_key)


def list_skills(session: Session, owner_key: str = LOCAL_OWNER_KEY) -> list[ProfileSkill]:
    statement = _skill_query(owner_key).order_by(
        ProfileSkill.category.asc(), func.lower(ProfileSkill.name).asc(), ProfileSkill.id.asc()
    )
    return list(session.scalars(statement).all())


def _get_skill_or_404(
    session: Session, skill_id: int, owner_key: str = LOCAL_OWNER_KEY
) -> ProfileSkill:
    statement = _skill_query(owner_key).where(ProfileSkill.id == skill_id)
    skill = session.scalar(statement)
    if skill is None:
        raise AppError("Skill not found.", code="skill_not_found", status_code=404)
    return skill


def _ensure_unique_skill_name(
    session: Session,
    profile_id: int,
    normalized_name: str,
    exclude_skill_id: int | None = None,
) -> None:
    statement = select(ProfileSkill.id).where(
        ProfileSkill.profile_id == profile_id,
        ProfileSkill.name_normalized == normalized_name,
    )
    if exclude_skill_id is not None:
        statement = statement.where(ProfileSkill.id != exclude_skill_id)
    if session.scalar(statement) is not None:
        raise AppError(
            "A skill with this name already exists.",
            code="skill_exists",
            status_code=409,
        )


def create_skill(
    session: Session, payload: SkillCreate, owner_key: str = LOCAL_OWNER_KEY
) -> ProfileSkill:
    profile = ensure_profile(session, owner_key)
    normalized = normalize_skill_name(payload.name)
    _ensure_unique_skill_name(session, profile.id, normalized)
    skill = ProfileSkill(
        profile_id=profile.id,
        name=payload.name,
        name_normalized=normalized,
        category=payload.category,
        proficiency_level=payload.proficiency_level,
        years_of_experience=payload.years_of_experience,
        description=payload.description,
    )
    session.add(skill)
    profile.updated_at = utcnow()
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(
            "A skill with this name already exists.",
            code="skill_exists",
            status_code=409,
        ) from exc
    session.refresh(skill)
    return skill


def update_skill(
    session: Session, skill_id: int, payload: SkillUpdate, owner_key: str = LOCAL_OWNER_KEY
) -> ProfileSkill:
    skill = _get_skill_or_404(session, skill_id, owner_key)
    data = payload.model_dump(exclude_unset=True)

    for required_field, label in (("name", "Skill name"), ("category", "Category")):
        if required_field in data and data[required_field] is None:
            raise AppError(f"{label} is required.", code="validation_error", status_code=400)

    if "name" in data:
        normalized = normalize_skill_name(data["name"])
        _ensure_unique_skill_name(session, skill.profile_id, normalized, exclude_skill_id=skill.id)
        data["name_normalized"] = normalized

    for field_name, value in data.items():
        setattr(skill, field_name, value)
    skill.updated_at = utcnow()
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(
            "A skill with this name already exists.",
            code="skill_exists",
            status_code=409,
        ) from exc
    session.refresh(skill)
    return skill


def delete_skill(session: Session, skill_id: int, owner_key: str = LOCAL_OWNER_KEY) -> None:
    skill = _get_skill_or_404(session, skill_id, owner_key)
    profile_id = skill.profile_id
    session.delete(skill)
    profile = session.get(UserProfile, profile_id)
    if profile is not None:
        profile.updated_at = utcnow()
    session.commit()
