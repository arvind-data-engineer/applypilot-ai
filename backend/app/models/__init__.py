"""ORM models package.

All models inherit from ``app.db.base.Base``. Importing them here registers
them on ``Base.metadata`` for Alembic autogenerate.
"""

from app.models.answers import AnswerMemory
from app.models.job import Job, JobImport, JobSource, SavedJob
from app.models.matching import (
    JobMatch,
    JobMatchEvidence,
    JobRequirementAnalysis,
    MatchingSettings,
)
from app.models.profile import (
    LOCAL_OWNER_KEY,
    ProfileEducation,
    ProfileExperience,
    ProfileSkill,
    UserProfile,
)
from app.models.resume import (
    Resume,
    ResumeExtraction,
    ResumeExtractionItem,
)

__all__ = [
    "AnswerMemory",
    "Job",
    "JobImport",
    "JobMatch",
    "JobMatchEvidence",
    "JobRequirementAnalysis",
    "JobSource",
    "MatchingSettings",
    "LOCAL_OWNER_KEY",
    "ProfileEducation",
    "ProfileExperience",
    "ProfileSkill",
    "Resume",
    "ResumeExtraction",
    "ResumeExtractionItem",
    "SavedJob",
    "UserProfile",
]
