"""Input preparation, sanitization, fingerprinting and prompt-injection checks."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.job import Job
from app.models.profile import (
    LOCAL_OWNER_KEY,
    ProfileEducation,
    ProfileExperience,
    ProfileSkill,
    UserProfile,
)
from app.models.resume import Resume, ResumeExtraction, ResumeExtractionItem

MAX_JOB_DESCRIPTION_CHARS = 8000
MAX_JOB_SECTION_CHARS = 3000
MAX_PROFILE_FIELD_CHARS = 1500
MAX_EXPERIENCE_TEXT_CHARS = 400

INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ignore_instructions", re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I)),
    ("disregard_rules", re.compile(r"disregard\s+(all\s+)?(previous|prior|above|system)\s+(rules|instructions|prompts)", re.I)),
    ("system_prompt", re.compile(r"system\s+prompt", re.I)),
    ("override_rules", re.compile(r"override\s+(your|the)\s+(rules|instructions|system)", re.I)),
    ("you_are_now", re.compile(r"\byou\s+are\s+now\b", re.I)),
    ("new_instructions", re.compile(r"new\s+instructions\s*:", re.I)),
    ("score_manipulation", re.compile(r"(give|assign|return|set)\s+(a\s+)?(score|rating)\s+of\s+(100|ten)", re.I)),
    ("reveal_secrets", re.compile(r"(reveal|print|show)\s+(your\s+)?(api\s+key|secret|prompt|instructions)", re.I)),
)

CONTACT_FIELDS = {"full_name", "email", "phone", "linkedin_url", "github_url", "portfolio_url"}


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


def canonical_hash(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def sanitize_untrusted_text(value: str | None, max_chars: int) -> str | None:
    """Remove control characters, normalize whitespace and limit size."""
    if not value:
        return None
    cleaned = "".join(ch for ch in value if ch in "\n\t" or ord(ch) >= 32)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if not cleaned:
        return None
    return cleaned[:max_chars]


def detect_prompt_injection(text: str | None) -> list[str]:
    """Return names of suspicious prompt-injection patterns found in text."""
    if not text:
        return []
    found: list[str] = []
    for name, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            found.append(name)
    return found


# --- Job fingerprint and payload ---


def job_fingerprint(job: Job) -> str:
    """Fingerprint of job fields that influence requirement extraction and matching."""
    payload = {
        "title": job.title,
        "company_name": job.company_name,
        "description": job.description,
        "requirements": job.requirements,
        "responsibilities": job.responsibilities,
        "qualifications": job.qualifications,
        "employment_type": job.employment_type,
        "workplace_type": job.workplace_type,
        "experience_level": job.experience_level,
        "minimum_experience_years": job.minimum_experience_years,
        "maximum_experience_years": job.maximum_experience_years,
        "job_location": job.job_location,
        "country": job.country,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "salary_period": job.salary_period,
    }
    return canonical_hash(payload)


def build_job_payload(job: Job) -> dict[str, Any]:
    """Sanitized job data for prompting. Missing values stay null."""
    combined_text = "\n".join(
        part
        for part in (
            job.title,
            job.description,
            job.requirements,
            job.responsibilities,
            job.qualifications,
        )
        if part
    )
    flags = detect_prompt_injection(combined_text)
    return {
        "title": sanitize_untrusted_text(job.title, 250),
        "company_name": sanitize_untrusted_text(job.company_name, 250),
        "description": sanitize_untrusted_text(job.description, MAX_JOB_DESCRIPTION_CHARS),
        "requirements": sanitize_untrusted_text(job.requirements, MAX_JOB_SECTION_CHARS),
        "responsibilities": sanitize_untrusted_text(
            job.responsibilities, MAX_JOB_SECTION_CHARS
        ),
        "qualifications": sanitize_untrusted_text(job.qualifications, MAX_JOB_SECTION_CHARS),
        "benefits": sanitize_untrusted_text(job.benefits, 1500),
        "employment_type": job.employment_type,
        "workplace_type": job.workplace_type,
        "experience_level": job.experience_level,
        "minimum_experience_years": job.minimum_experience_years,
        "maximum_experience_years": job.maximum_experience_years,
        "job_location": job.job_location,
        "country": job.country,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "salary_period": job.salary_period,
        "prompt_injection_flags": flags,
    }


def job_has_descriptive_text(job: Job) -> bool:
    return any(
        value and value.strip()
        for value in (job.description, job.requirements, job.responsibilities, job.qualifications)
    )


# --- Profile context ---


@dataclass(frozen=True)
class UserSkillRef:
    name: str
    source: str
    category: str | None = None


@dataclass
class ProfileContext:
    has_profile: bool = False
    summary: str | None = None
    current_job_title: str | None = None
    current_company: str | None = None
    primary_industry: str | None = None
    declared_years_experience: float | None = None
    computed_years_experience: float | None = None
    skills: list[UserSkillRef] = field(default_factory=list)
    experiences: list[dict[str, Any]] = field(default_factory=list)
    education: list[dict[str, Any]] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)
    preferred_job_titles: list[str] = field(default_factory=list)
    preferred_work_locations: list[str] = field(default_factory=list)
    preferred_employment_types: list[str] = field(default_factory=list)
    work_arrangement: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    resume_id: int | None = None
    resume_version: int | None = None
    resume_sha256: str | None = None
    confirmed_resume_items: list[dict[str, Any]] = field(default_factory=list)
    missing_sources: list[str] = field(default_factory=list)
    profile_fingerprint: str = ""
    resume_fingerprint: str | None = None

    @property
    def effective_years_experience(self) -> float | None:
        if self.declared_years_experience is not None:
            return self.declared_years_experience
        return self.computed_years_experience

    def prompt_payload(self) -> dict[str, Any]:
        """Professional evidence only. Contact details are never included."""
        return {
            "summary": sanitize_untrusted_text(self.summary, MAX_PROFILE_FIELD_CHARS),
            "current_job_title": self.current_job_title,
            "current_company": self.current_company,
            "primary_industry": self.primary_industry,
            "years_experience": self.effective_years_experience,
            "skills": [
                {"name": skill.name, "source": skill.source, "category": skill.category}
                for skill in self.skills[:80]
            ],
            "experiences": [
                {
                    "job_title": item.get("job_title"),
                    "company_name": item.get("company_name"),
                    "start_date": item.get("start_date"),
                    "end_date": item.get("end_date"),
                    "is_current": item.get("is_current"),
                    "technologies": item.get("technologies", []),
                    "responsibilities": sanitize_untrusted_text(
                        item.get("responsibilities"), MAX_EXPERIENCE_TEXT_CHARS
                    ),
                    "achievements": sanitize_untrusted_text(
                        item.get("achievements"), MAX_EXPERIENCE_TEXT_CHARS
                    ),
                    "source": item.get("source", "profile"),
                }
                for item in self.experiences[:20]
            ],
            "education": [
                {
                    "institution_name": item.get("institution_name"),
                    "degree": item.get("degree"),
                    "field_of_study": item.get("field_of_study"),
                    "source": item.get("source", "profile"),
                }
                for item in self.education[:10]
            ],
            "certifications": self.certifications[:30],
            "preferred_job_titles": self.preferred_job_titles[:20],
            "preferred_work_locations": self.preferred_work_locations[:20],
            "preferred_employment_types": self.preferred_employment_types[:20],
            "work_arrangement": self.work_arrangement,
            "profile_has_resume_evidence": bool(self.confirmed_resume_items),
            "missing_sources": list(self.missing_sources),
        }


def _months_between(start: date | None, end: date | None, is_current: bool) -> int:
    if start is None:
        return 0
    finish = end if end is not None else (date.today() if is_current else None)
    if finish is None or finish < start:
        return 0
    months = (finish.year - start.year) * 12 + (finish.month - start.month)
    return max(0, months)


def _computed_years(experiences: list[dict[str, Any]]) -> float | None:
    total_months = 0
    seen = False
    for item in experiences:
        start = _parse_date(item.get("start_date"))
        end = _parse_date(item.get("end_date"))
        if start is None:
            continue
        seen = True
        total_months += _months_between(start, end, bool(item.get("is_current")))
    if not seen:
        return None
    return round(total_months / 12.0, 1)


def _parse_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def _clean_str_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        if isinstance(item, str) and item.strip():
            result.append(item.strip())
    return result


def build_profile_context(
    session: Session, owner_key: str = LOCAL_OWNER_KEY
) -> ProfileContext:
    """Load verified profile data and confirmed resume information.

    Unconfirmed resume suggestions are never included. Contact fields are not
    included in the AI payload or fingerprints.
    """
    context = ProfileContext()
    profile = session.scalar(select(UserProfile).where(UserProfile.owner_key == owner_key))
    if profile is not None:
        context.has_profile = True
        context.summary = profile.summary
        context.current_job_title = profile.current_job_title
        context.current_company = profile.current_company
        context.primary_industry = profile.primary_industry
        context.declared_years_experience = profile.total_years_experience
        context.preferred_job_titles = _clean_str_list(profile.preferred_job_titles)
        context.preferred_work_locations = _clean_str_list(profile.preferred_work_locations)
        context.preferred_employment_types = _clean_str_list(
            profile.preferred_employment_types
        )
        context.work_arrangement = profile.work_arrangement
        context.city = profile.city
        context.state = profile.state
        context.country = profile.country
        context.certifications = _clean_str_list(profile.certifications)

        experiences = session.scalars(
            select(ProfileExperience)
            .where(ProfileExperience.profile_id == profile.id)
            .order_by(ProfileExperience.start_date.desc(), ProfileExperience.id.desc())
        ).all()
        for item in experiences:
            context.experiences.append(
                {
                    "job_title": item.job_title,
                    "company_name": item.company_name,
                    "start_date": item.start_date.isoformat() if item.start_date else None,
                    "end_date": item.end_date.isoformat() if item.end_date else None,
                    "is_current": item.is_current,
                    "technologies": list(item.technologies or []),
                    "responsibilities": item.responsibilities,
                    "achievements": item.achievements,
                    "source": "profile",
                }
            )

        education = session.scalars(
            select(ProfileEducation)
            .where(ProfileEducation.profile_id == profile.id)
            .order_by(ProfileEducation.id.asc())
        ).all()
        for item in education:
            context.education.append(
                {
                    "institution_name": item.institution_name,
                    "degree": item.degree,
                    "field_of_study": item.field_of_study,
                    "is_current": item.is_current,
                    "source": "profile",
                }
            )

        skills = session.scalars(
            select(ProfileSkill)
            .where(ProfileSkill.profile_id == profile.id)
            .order_by(ProfileSkill.name_normalized.asc())
        ).all()
        for skill in skills:
            context.skills.append(
                UserSkillRef(
                    name=skill.name,
                    source="profile",
                    category=skill.category,
                )
            )
        context.computed_years_experience = _computed_years(context.experiences)

    # Active resume and its user-confirmed extraction items only.
    resume = session.scalar(
        select(Resume)
        .where(Resume.owner_key == owner_key, Resume.is_active.is_(True))
        .order_by(Resume.uploaded_at.desc(), Resume.id.desc())
    )
    if resume is not None:
        context.resume_id = resume.id
        context.resume_version = resume.version_number
        context.resume_sha256 = resume.sha256
        extraction = session.scalar(
            select(ResumeExtraction).where(ResumeExtraction.resume_id == resume.id)
        )
        if extraction is not None:
            items = session.scalars(
                select(ResumeExtractionItem)
                .where(
                    ResumeExtractionItem.extraction_id == extraction.id,
                    ResumeExtractionItem.status == "confirmed",
                )
                .order_by(ResumeExtractionItem.id.asc())
            ).all()
            existing_skill_keys = {skill.name.strip().casefold() for skill in context.skills}
            existing_exp_keys = {
                (
                    (item.get("company_name") or "").strip().casefold(),
                    (item.get("job_title") or "").strip().casefold(),
                )
                for item in context.experiences
            }
            existing_edu_keys = {
                (
                    (item.get("institution_name") or "").strip().casefold(),
                    (item.get("degree") or "").strip().casefold(),
                )
                for item in context.education
            }
            for item in items:
                value = item.reviewed_value or item.suggested_value
                if not isinstance(value, dict):
                    continue
                if item.item_type == "skill":
                    name = value.get("name")
                    if isinstance(name, str) and name.strip():
                        key = name.strip().casefold()
                        if key not in existing_skill_keys:
                            existing_skill_keys.add(key)
                            context.skills.append(
                                UserSkillRef(
                                    name=name.strip(),
                                    source="confirmed_resume",
                                    category=value.get("category"),
                                )
                            )
                        context.confirmed_resume_items.append(
                            {"item_type": "skill", "value": {"name": name.strip()}}
                        )
                elif item.item_type == "experience":
                    company = str(value.get("company_name") or "").strip()
                    title = str(value.get("job_title") or "").strip()
                    if company and title:
                        exp_key = (company.casefold(), title.casefold())
                        entry = {
                            "job_title": title,
                            "company_name": company,
                            "start_date": str(value.get("start_date") or "") or None,
                            "end_date": str(value.get("end_date") or "") or None,
                            "is_current": bool(value.get("is_current")),
                            "technologies": _clean_str_list(value.get("technologies")),
                            "responsibilities": value.get("responsibilities"),
                            "achievements": value.get("achievements"),
                            "source": "confirmed_resume",
                        }
                        context.confirmed_resume_items.append(
                            {"item_type": "experience", "value": {"company_name": company, "job_title": title}}
                        )
                        if exp_key not in existing_exp_keys:
                            existing_exp_keys.add(exp_key)
                            context.experiences.append(entry)
                elif item.item_type == "education":
                    institution = str(value.get("institution_name") or "").strip()
                    degree = str(value.get("degree") or "").strip()
                    if institution:
                        edu_key = (institution.casefold(), degree.casefold())
                        entry = {
                            "institution_name": institution,
                            "degree": degree or None,
                            "field_of_study": value.get("field_of_study"),
                            "is_current": bool(value.get("is_current")),
                            "source": "confirmed_resume",
                        }
                        context.confirmed_resume_items.append(
                            {
                                "item_type": "education",
                                "value": {"institution_name": institution, "degree": degree or None},
                            }
                        )
                        if edu_key not in existing_edu_keys:
                            existing_edu_keys.add(edu_key)
                            context.education.append(entry)
                elif item.item_type == "profile_field":
                    # Never collect or forward contact details from resume items.
                    if item.field_name in CONTACT_FIELDS:
                        continue

    if profile is None:
        context.missing_sources.append("profile")
    else:
        if not context.summary and not context.experiences:
            context.missing_sources.append("profile_summary_and_experience")
        if not context.skills:
            context.missing_sources.append("skills")
        if not context.education and not context.certifications:
            context.missing_sources.append("education_and_certifications")
    if resume is None:
        context.missing_sources.append("resume")

    context.profile_fingerprint = _profile_fingerprint(context)
    context.resume_fingerprint = _resume_fingerprint(context)
    return context


def _profile_fingerprint(context: ProfileContext) -> str:
    payload = {
        "has_profile": context.has_profile,
        "summary": context.summary,
        "current_job_title": context.current_job_title,
        "current_company": context.current_company,
        "primary_industry": context.primary_industry,
        "declared_years_experience": context.declared_years_experience,
        "computed_years_experience": context.computed_years_experience,
        "skills": sorted(
            [[skill.name.strip().casefold(), skill.source, skill.category or ""]
             for skill in context.skills],
        ),
        "experiences": sorted(
            [
                item
                for item in context.experiences
                if item.get("source") == "profile"
            ],
            key=lambda item: (item.get("company_name") or "", item.get("job_title") or ""),
        ),
        "education": sorted(
            [item for item in context.education if item.get("source") == "profile"],
            key=lambda item: (
                item.get("institution_name") or "",
                item.get("degree") or "",
            ),
        ),
        "certifications": sorted(cert.strip().casefold() for cert in context.certifications),
        "preferences": {
            "preferred_job_titles": [item.casefold() for item in context.preferred_job_titles],
            "preferred_work_locations": [
                item.casefold() for item in context.preferred_work_locations
            ],
            "preferred_employment_types": [
                item.casefold() for item in context.preferred_employment_types
            ],
            "work_arrangement": context.work_arrangement,
            "city": context.city,
            "state": context.state,
            "country": context.country,
        },
    }
    return canonical_hash(payload)


def _resume_fingerprint(context: ProfileContext) -> str | None:
    if context.resume_id is None:
        return None
    payload = {
        "resume_id": context.resume_id,
        "resume_version": context.resume_version,
        "resume_sha256": context.resume_sha256,
        "confirmed_items": sorted(
            context.confirmed_resume_items,
            key=lambda item: canonical_json(item),
        ),
    }
    return canonical_hash(payload)


__all__ = [
    "CONTACT_FIELDS",
    "MAX_PROFILE_FIELD_CHARS",
    "ProfileContext",
    "UserSkillRef",
    "build_job_payload",
    "build_profile_context",
    "build_requirement_extraction_user_content",
    "canonical_hash",
    "canonical_json",
    "detect_prompt_injection",
    "job_fingerprint",
    "job_has_descriptive_text",
    "sanitize_untrusted_text",
]
