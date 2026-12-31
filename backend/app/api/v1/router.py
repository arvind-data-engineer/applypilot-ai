"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1.answers import router as answers_router
from app.api.v1.health import router as health_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.matching import router as matching_router
from app.api.v1.profile import router as profile_router
from app.api.v1.resumes import router as resumes_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(answers_router)
api_router.include_router(profile_router)
api_router.include_router(resumes_router)
# Matching routes include /jobs/matches and /jobs/ranked, which must match
# before /jobs/{job_id} in the jobs router.
api_router.include_router(matching_router)
api_router.include_router(jobs_router)
