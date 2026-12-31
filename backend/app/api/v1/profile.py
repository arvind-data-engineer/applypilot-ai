"""Profile, employment, education and skill endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.profile import (
    EducationCreate,
    EducationResponse,
    EducationUpdate,
    ExperienceCreate,
    ExperienceResponse,
    ExperienceUpdate,
    ProfileResponse,
    ProfileUpdate,
    SkillCreate,
    SkillResponse,
    SkillUpdate,
)
from app.services import profile_service

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=ProfileResponse, summary="Get the local professional profile")
def get_profile(session: Session = Depends(get_db)) -> ProfileResponse:
    return ProfileResponse.model_validate(profile_service.get_profile_or_404(session))


@router.put("", response_model=ProfileResponse, summary="Create or update the local profile")
def update_profile(
    payload: ProfileUpdate, session: Session = Depends(get_db)
) -> ProfileResponse:
    profile = profile_service.upsert_profile(session, payload)
    return ProfileResponse.model_validate(profile)


# --- Employment history ---


@router.get("/experiences", response_model=list[ExperienceResponse], summary="List employment records")
def list_experiences(session: Session = Depends(get_db)) -> list[ExperienceResponse]:
    return [
        ExperienceResponse.model_validate(item)
        for item in profile_service.list_experiences(session)
    ]


@router.post(
    "/experiences",
    response_model=ExperienceResponse,
    status_code=201,
    summary="Create an employment record",
)
def create_experience(
    payload: ExperienceCreate, session: Session = Depends(get_db)
) -> ExperienceResponse:
    return ExperienceResponse.model_validate(profile_service.create_experience(session, payload))


@router.patch(
    "/experiences/{experience_id}",
    response_model=ExperienceResponse,
    summary="Update an employment record",
)
def update_experience(
    experience_id: int,
    payload: ExperienceUpdate,
    session: Session = Depends(get_db),
) -> ExperienceResponse:
    item = profile_service.update_experience(session, experience_id, payload)
    return ExperienceResponse.model_validate(item)


@router.delete(
    "/experiences/{experience_id}",
    status_code=204,
    summary="Delete an employment record",
)
def delete_experience(experience_id: int, session: Session = Depends(get_db)) -> Response:
    profile_service.delete_experience(session, experience_id)
    return Response(status_code=204)


# --- Education history ---


@router.get("/education", response_model=list[EducationResponse], summary="List education records")
def list_education(session: Session = Depends(get_db)) -> list[EducationResponse]:
    return [
        EducationResponse.model_validate(item)
        for item in profile_service.list_education(session)
    ]


@router.post(
    "/education",
    response_model=EducationResponse,
    status_code=201,
    summary="Create an education record",
)
def create_education(
    payload: EducationCreate, session: Session = Depends(get_db)
) -> EducationResponse:
    return EducationResponse.model_validate(profile_service.create_education(session, payload))


@router.patch(
    "/education/{education_id}",
    response_model=EducationResponse,
    summary="Update an education record",
)
def update_education(
    education_id: int,
    payload: EducationUpdate,
    session: Session = Depends(get_db),
) -> EducationResponse:
    item = profile_service.update_education(session, education_id, payload)
    return EducationResponse.model_validate(item)


@router.delete(
    "/education/{education_id}",
    status_code=204,
    summary="Delete an education record",
)
def delete_education(education_id: int, session: Session = Depends(get_db)) -> Response:
    profile_service.delete_education(session, education_id)
    return Response(status_code=204)


# --- Skills ---


@router.get("/skills", response_model=list[SkillResponse], summary="List skills")
def list_skills(session: Session = Depends(get_db)) -> list[SkillResponse]:
    return [SkillResponse.model_validate(item) for item in profile_service.list_skills(session)]


@router.post(
    "/skills",
    response_model=SkillResponse,
    status_code=201,
    summary="Create a skill",
)
def create_skill(payload: SkillCreate, session: Session = Depends(get_db)) -> SkillResponse:
    return SkillResponse.model_validate(profile_service.create_skill(session, payload))


@router.patch(
    "/skills/{skill_id}",
    response_model=SkillResponse,
    summary="Update a skill",
)
def update_skill(
    skill_id: int,
    payload: SkillUpdate,
    session: Session = Depends(get_db),
) -> SkillResponse:
    return SkillResponse.model_validate(profile_service.update_skill(session, skill_id, payload))


@router.delete(
    "/skills/{skill_id}",
    status_code=204,
    summary="Delete a skill",
)
def delete_skill(skill_id: int, session: Session = Depends(get_db)) -> Response:
    profile_service.delete_skill(session, skill_id)
    return Response(status_code=204)
