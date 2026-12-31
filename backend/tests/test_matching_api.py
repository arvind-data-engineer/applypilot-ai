from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.factories import DOCX_MIME, make_docx
from tests.matching_helpers import make_fake_provider, provider_error

from app.api.v1.matching import get_ai_provider


def _seed_profile(client: TestClient) -> None:
    client.put(
        "/api/v1/profile",
        json={
            "summary": "Builds reliable data pipelines.",
            "current_job_title": "Data Engineer",
            "current_company": "Acme Corp",
            "total_years_experience": 6.5,
            "preferred_job_titles": ["Data Engineer"],
            "preferred_work_locations": ["Austin", "Remote"],
            "preferred_employment_types": ["Full-time"],
            "work_arrangement": "hybrid",
            "certifications": ["AWS Data Engineer"],
        },
    )
    client.post("/api/v1/profile/skills", json={"name": "Python"})
    client.post("/api/v1/profile/skills", json={"name": "PostgreSQL"})
    client.post("/api/v1/profile/skills", json={"name": "AWS"})
    client.post("/api/v1/profile/skills", json={"name": "Docker"})
    client.post(
        "/api/v1/profile/experiences",
        json={
            "job_title": "Data Engineer",
            "company_name": "Acme Corp",
            "start_date": "2022-01-01",
            "is_current": True,
            "technologies": ["Python", "AWS"],
            "responsibilities": "Build pipelines",
        },
    )
    client.post(
        "/api/v1/profile/education",
        json={
            "institution_name": "State University",
            "degree": "Bachelor of Science",
            "field_of_study": "Computer Science",
        },
    )


def _job_payload() -> dict:
    return {
        "title": "Senior Data Engineer",
        "company_name": "Acme Corp",
        "job_location": "Austin, TX",
        "country": "USA",
        "employment_type": "Full-time",
        "workplace_type": "Hybrid",
        "experience_level": "Senior",
        "minimum_experience_years": 4,
        "description": "Build reliable data pipelines.",
        "requirements": "Python, SQL, 5 years experience",
        "responsibilities": "Design and operate pipelines",
        "qualifications": "Bachelor degree",
        "application_url": "https://jobs.example.com/123",
    }


@pytest.fixture
def fake_provider(db_app):
    provider = make_fake_provider()
    db_app.dependency_overrides[get_ai_provider] = lambda: provider
    yield provider
    db_app.dependency_overrides.pop(get_ai_provider, None)


def test_settings_get_defaults(db_client: TestClient) -> None:
    response = db_client.get("/api/v1/matching/settings")
    assert response.status_code == 200
    body = response.json()
    assert body["weights"]["skills"] == 35
    assert body["defaults"]["skills"] == 35


def test_settings_update_validates_total(db_client: TestClient) -> None:
    bad = {
        "weights": {"skills": 40, "experience": 25, "responsibilities": 20, "education": 10, "preferences": 10}
    }
    response = db_client.put("/api/v1/matching/settings", json=bad)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_weights"

    good = {
        "weights": {"skills": 30, "experience": 25, "responsibilities": 20, "education": 15, "preferences": 10}
    }
    response = db_client.put("/api/v1/matching/settings", json=good)
    assert response.status_code == 200
    assert response.json()["weights"]["skills"] == 30


def test_analyze_requirements_happy_and_reuse(db_client: TestClient, fake_provider) -> None:
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]

    first = db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    assert first.status_code == 200
    body = first.json()
    assert body["status"] == "COMPLETED"
    assert body["reused"] is False
    assert "Python" in body["required_skills"]

    second = db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    assert second.status_code == 200
    assert second.json()["reused"] is True

    forced = db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements?force=true")
    assert forced.status_code == 200
    assert forced.json()["reused"] is False


def test_get_requirements_404(db_client: TestClient) -> None:
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    response = db_client.get(f"/api/v1/jobs/{job['id']}/requirements")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "requirement_analysis_not_found"


def test_analyze_no_key_stores_failed(db_client: TestClient, db_app) -> None:
    # Override provider to None and settings without key.
    from app.api.deps import get_settings_dependency
    from app.core.config import Settings

    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        redis_url="redis://127.0.0.1:6379/0",
        ai_provider="groq",
        groq_api_key=None,
    )
    db_app.dependency_overrides[get_settings_dependency] = lambda: settings
    db_app.dependency_overrides.pop(get_ai_provider, None)

    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    response = db_client.post(f"/api/v1/jobs/{job['id']}/analyze-requirements")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai_not_configured"

    # Restore default override behavior by removing settings override.
    db_app.dependency_overrides.pop(get_settings_dependency, None)

    # Stored failed analysis exists.
    get_resp = db_client.get(f"/api/v1/jobs/{job['id']}/requirements")
    assert get_resp.status_code == 200
    assert get_resp.json()["status"] == "FAILED"
    assert get_resp.json()["error_code"] == "ai_not_configured"


def test_run_match_happy_path_scores(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]

    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    response = db_client.post(f"/api/v1/jobs/{job_id}/match")
    assert response.status_code == 200
    body = response.json()
    assert body["reused"] is False
    assert body["match_category"] == "high"
    # Expected scores
    assert abs(body["category_scores"]["skills"] - 78.33) < 0.1
    assert abs(body["category_scores"]["experience"] - 92.0) < 0.1
    assert body["category_scores"]["responsibilities"] == 85.0
    assert body["category_scores"]["education"] == 100.0
    assert body["category_scores"]["preferences"] == 100.0
    assert abs(body["match_score"] - 87.42) < 0.1
    assert body["data_completeness"] == 100.0
    assert len(body["evidence"]) > 0
    assert body["missing_skills"]  # Kubernetes, Terraform missing


def test_run_match_reuse_and_force(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")

    first = db_client.post(f"/api/v1/jobs/{job_id}/match")
    assert first.status_code == 200
    assert first.json()["reused"] is False

    second = db_client.post(f"/api/v1/jobs/{job_id}/match")
    assert second.status_code == 200
    assert second.json()["reused"] is True

    forced = db_client.post(f"/api/v1/jobs/{job_id}/match", json={"force": True})
    assert forced.status_code == 200
    assert forced.json()["reused"] is False


def test_get_job_match_and_by_id(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    created = db_client.post(f"/api/v1/jobs/{job_id}/match").json()

    got = db_client.get(f"/api/v1/jobs/{job_id}/match")
    assert got.status_code == 200
    assert got.json()["id"] == created["id"]

    by_id = db_client.get(f"/api/v1/jobs/matches/{created['id']}")
    assert by_id.status_code == 200
    assert by_id.json()["id"] == created["id"]


def test_list_matches_and_history(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    db_client.post(f"/api/v1/jobs/{job_id}/match")

    listed = db_client.get("/api/v1/jobs/matches")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    history = db_client.get(f"/api/v1/jobs/{job_id}/match-history")
    assert history.status_code == 200
    assert history.json()["total"] >= 1


def test_ranked_jobs(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    db_client.post(f"/api/v1/jobs/{job_id}/match")

    ranked = db_client.get("/api/v1/jobs/ranked")
    assert ranked.status_code == 200
    assert ranked.json()["total"] >= 1
    assert ranked.json()["items"][0]["match"]["match_score"] >= 0

    filtered = db_client.get("/api/v1/jobs/ranked", params={"min_score": 90})
    assert filtered.status_code == 200
    # Our score ~83 so filtered out
    assert filtered.json()["total"] == 0


def test_refresh_match(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    first = db_client.post(f"/api/v1/jobs/{job_id}/match").json()

    refreshed = db_client.post(f"/api/v1/jobs/{job_id}/match/refresh")
    assert refreshed.status_code == 200
    assert refreshed.json()["id"] != first["id"]


def test_dashboard(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    db_client.post(f"/api/v1/jobs/{job_id}/match")

    dash = db_client.get("/api/v1/matching/dashboard")
    assert dash.status_code == 200
    body = dash.json()
    assert body["total_jobs"] >= 1
    assert body["analyzed_jobs"] >= 1
    assert body["high_match_jobs"] >= 1


def test_stale_detection_profile_change(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    match = db_client.post(f"/api/v1/jobs/{job_id}/match").json()
    assert match["stale"] is False

    # Change profile
    db_client.post("/api/v1/profile/skills", json={"name": "Rust"})

    got = db_client.get(f"/api/v1/jobs/{job_id}/match")
    assert got.status_code == 200
    assert got.json()["stale"] is True
    assert "profile_changed" in got.json()["stale_reasons"]


def test_stale_detection_settings_change(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    db_client.post(f"/api/v1/jobs/{job_id}/match")

    db_client.put(
        "/api/v1/matching/settings",
        json={"weights": {"skills": 30, "experience": 25, "responsibilities": 20, "education": 15, "preferences": 10}},
    )

    got = db_client.get(f"/api/v1/jobs/{job_id}/match")
    assert got.json()["stale"] is True
    assert "settings_changed" in got.json()["stale_reasons"]


def test_provider_error_timeout(db_client: TestClient, db_app) -> None:
    from app.api.v1.matching import get_ai_provider
    provider = make_fake_provider(errors={"semantic_assessment": provider_error("ai_timeout")})
    db_app.dependency_overrides[get_ai_provider] = lambda: provider

    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")

    response = db_client.post(f"/api/v1/jobs/{job_id}/match")
    assert response.status_code == 504
    assert response.json()["error"]["code"] == "ai_timeout"

    db_app.dependency_overrides.pop(get_ai_provider, None)


def test_match_not_found(db_client: TestClient) -> None:
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    response = db_client.get(f"/api/v1/jobs/{job['id']}/match")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "match_not_found"


def test_match_by_id_not_found(db_client: TestClient) -> None:
    response = db_client.get("/api/v1/jobs/matches/99999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "match_not_found"


def test_incomplete_profile_no_resume(db_client: TestClient, fake_provider) -> None:
    # No profile seeded
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    response = db_client.post(f"/api/v1/jobs/{job_id}/match")
    assert response.status_code == 200
    body = response.json()
    # completeness < 100
    assert body["data_completeness"] < 100.0
    # no resume concern
    assert any("resume" in c.lower() for c in body["potential_concerns"])



def test_no_key_match_fails_and_stores_analysis(db_client: TestClient, db_app) -> None:
    from app.api.deps import get_settings_dependency
    from app.core.config import Settings
    from app.api.v1.matching import get_ai_provider

    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        redis_url="redis://127.0.0.1:6379/0",
        ai_provider="groq",
        groq_api_key=None,
    )
    db_app.dependency_overrides[get_settings_dependency] = lambda: settings
    db_app.dependency_overrides.pop(get_ai_provider, None)

    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    analyze = db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    assert analyze.status_code == 503

    match = db_client.post(f"/api/v1/jobs/{job_id}/match")
    assert match.status_code == 503

    db_app.dependency_overrides.pop(get_settings_dependency, None)


def test_confirmed_resume_skill_used(db_client: TestClient, fake_provider) -> None:
    db_client.put("/api/v1/profile", json={"summary": "Engineer"})
    upload = db_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.docx", make_docx(), DOCX_MIME)},
    ).json()
    extraction = db_client.get(f"/api/v1/resumes/{upload['id']}/extraction").json()
    items = extraction["items"]
    skill_items = [i for i in items if i["item_type"] == "skill"]
    python_item = next(i for i in skill_items if i["suggested_value"]["name"] == "Python")
    db_client.post(
        f"/api/v1/resumes/{upload['id']}/extraction/confirm",
        json={"items": [{"item_id": python_item["id"], "action": "confirm"}]},
    )

    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    response = db_client.post(f"/api/v1/jobs/{job_id}/match")
    assert response.status_code == 200
    skills_rows = [e for e in response.json()["evidence"] if e["category"] == "skills"]
    assert any("Python" in r["requirement"] and r["match_type"] in ("EXACT", "ALIAS") for r in skills_rows)


def test_profile_unchanged_after_match(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    before = db_client.get("/api/v1/profile").json()
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    db_client.post(f"/api/v1/jobs/{job_id}/match")
    after = db_client.get("/api/v1/profile").json()
    assert before == after


def test_job_unchanged_after_match(db_client: TestClient, fake_provider) -> None:
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    before = db_client.get(f"/api/v1/jobs/{job_id}").json()
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    db_client.post(f"/api/v1/jobs/{job_id}/match")
    after = db_client.get(f"/api/v1/jobs/{job_id}").json()
    assert before == after


def test_algorithm_change_stale(monkeypatch, db_client: TestClient, fake_provider) -> None:
    import app.services.matching_service as ms
    import app.matching.scoring as sc
    _seed_profile(db_client)
    job = db_client.post("/api/v1/jobs", json=_job_payload()).json()
    job_id = job["id"]
    db_client.post(f"/api/v1/jobs/{job_id}/analyze-requirements")
    db_client.post(f"/api/v1/jobs/{job_id}/match")

    monkeypatch.setattr(ms, "MATCHING_ALGORITHM_VERSION", "2.0.0")
    monkeypatch.setattr(sc, "MATCHING_ALGORITHM_VERSION", "2.0.0")

    got = db_client.get(f"/api/v1/jobs/{job_id}/match")
    assert got.json()["stale"] is True
    assert "algorithm_changed" in got.json()["stale_reasons"]
