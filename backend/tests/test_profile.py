"""Profile endpoint and configuration tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import PROJECT_ROOT, Settings


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "database_url": "postgresql+psycopg://u:p@127.0.0.1:5432/db",
        "redis_url": "redis://127.0.0.1:6379/0",
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_missing_profile_returns_404(db_client: TestClient) -> None:
    response = db_client.get("/api/v1/profile")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "profile_not_found"


def test_create_and_retrieve_profile(db_client: TestClient) -> None:
    payload = {
        "full_name": "Jane Candidate",
        "email": "jane@example.com",
        "phone": "+1 555 0100",
        "city": "Austin",
        "state": "TX",
        "country": "USA",
        "linkedin_url": "https://www.linkedin.com/in/janecandidate",
        "portfolio_url": "https://janecandidate.example.com",
        "github_url": "https://github.com/janecandidate",
        "headline": "Senior Data Engineer",
        "summary": "Builds reliable data pipelines.",
        "current_job_title": "Data Engineer",
        "current_company": "Acme Corp",
        "total_years_experience": 6.5,
        "primary_industry": "Technology",
        "preferred_job_titles": ["Data Engineer", "Analytics Engineer"],
        "preferred_employment_types": ["Full-time", "Contract"],
        "preferred_work_locations": ["Austin", "Remote"],
        "work_arrangement": "hybrid",
        "expected_salary": 150000,
        "current_salary": 130000,
        "salary_currency": "usd",
        "notice_period_days": 30,
        "certifications": ["AWS Data Engineer"],
        "languages": ["English", "Spanish"],
        "work_authorization": "Authorized to work in the US",
    }
    created = db_client.put("/api/v1/profile", json=payload)
    assert created.status_code == 200
    body = created.json()
    assert body["id"] > 0
    assert body["full_name"] == "Jane Candidate"
    assert body["email"] == "jane@example.com"
    assert body["work_arrangement"] == "hybrid"
    assert body["salary_currency"] == "USD"
    assert body["expected_salary"] == 150000
    assert body["preferred_job_titles"] == ["Data Engineer", "Analytics Engineer"]
    assert body["created_at"] and body["updated_at"]

    fetched = db_client.get("/api/v1/profile")
    assert fetched.status_code == 200
    assert fetched.json() == body


def test_profile_keeps_unknown_values_null_and_omits_invented_data(
    db_client: TestClient,
) -> None:
    created = db_client.put("/api/v1/profile", json={"full_name": "Only Name"})
    assert created.status_code == 200
    body = created.json()
    assert body["full_name"] == "Only Name"
    for field in (
        "email",
        "phone",
        "city",
        "headline",
        "current_company",
        "total_years_experience",
        "expected_salary",
        "certifications",
    ):
        assert body[field] is None


def test_update_profile_partially_and_clear_fields(db_client: TestClient) -> None:
    db_client.put(
        "/api/v1/profile",
        json={"full_name": "Jane", "phone": "555-0100", "city": "Austin"},
    )
    updated = db_client.put("/api/v1/profile", json={"city": "Dallas", "phone": None})
    assert updated.status_code == 200
    body = updated.json()
    assert body["full_name"] == "Jane"
    assert body["city"] == "Dallas"
    assert body["phone"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email"},
        {"linkedin_url": "not a url"},
        {"github_url": "ftp://github.com/someone"},
        {"total_years_experience": -1},
        {"total_years_experience": 81},
        {"expected_salary": -100},
        {"notice_period_days": 400},
        {"work_arrangement": "on-mars"},
        {"salary_currency": "US"},
        {"unknown_field": "value"},
    ],
)
def test_profile_rejects_invalid_input(db_client: TestClient, payload: dict[str, object]) -> None:
    response = db_client.put("/api/v1/profile", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_resume_storage_dir_must_be_outside_frontend() -> None:
    with pytest.raises(ValidationError):
        _settings(resume_storage_dir=PROJECT_ROOT / "frontend" / "public" / "resumes")
    with pytest.raises(ValidationError):
        _settings(resume_storage_dir=PROJECT_ROOT / "frontend" / "resumes")
    settings = _settings(resume_storage_dir=Path(PROJECT_ROOT / "storage" / "resumes"))
    assert settings.resume_max_upload_bytes == 10 * 1024 * 1024
    assert settings.resume_storage_dir == (PROJECT_ROOT / "storage" / "resumes").resolve()
