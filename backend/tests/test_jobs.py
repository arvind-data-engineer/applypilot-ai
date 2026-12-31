"""Tests for job CRUD, duplicate detection, search, filters and saved jobs."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


def job_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": "Senior Data Engineer",
        "company_name": "Acme Corp",
        "company_website": "https://acme.example.com",
        "job_location": "Austin, TX",
        "country": "USA",
        "employment_type": "Full-time",
        "workplace_type": "Hybrid",
        "experience_level": "Senior",
        "minimum_experience_years": 4,
        "maximum_experience_years": 8,
        "salary_min": 120000,
        "salary_max": 160000,
        "salary_currency": "usd",
        "salary_period": "Yearly",
        "description": "Build reliable data pipelines.",
        "requirements": "Python, SQL, 5 years experience",
        "responsibilities": "Design and operate pipelines",
        "qualifications": "Bachelor degree",
        "benefits": "Health insurance",
        "application_url": "https://jobs.example.com/123",
        "posted_at": "2026-12-01T00:00:00Z",
        "expires_at": "2027-01-31T00:00:00Z",
    }
    payload.update(overrides)
    return payload


def create_job(client: TestClient, **overrides: Any) -> dict[str, Any]:
    response = client.post("/api/v1/jobs", json=job_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


# --- Manual creation, update, read, delete ---


def test_manual_job_creation_and_normalization(db_client: TestClient) -> None:
    response = db_client.post("/api/v1/jobs", json=job_payload())
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["title"] == "Senior Data Engineer"
    assert body["company_name"] == "Acme Corp"
    assert body["employment_type"] == "full_time"
    assert body["workplace_type"] == "hybrid"
    assert body["salary_currency"] == "USD"
    assert body["salary_period"] == "year"
    assert body["salary_min"] == 120000
    assert body["salary_max"] == 160000
    assert body["description"] == "Build reliable data pipelines."
    assert body["source_name"] == "Manual Entry"
    assert body["source_type"] == "manual"
    assert body["status"] == "NEW"
    assert body["is_saved"] is False
    assert body["content_hash"] and len(body["content_hash"]) == 64
    assert body["discovered_at"] and body["last_seen_at"]
    assert body["posted_at"].startswith("2026-12-01")
    assert body["expires_at"].startswith("2027-01-31")

    detail = db_client.get(f"/api/v1/jobs/{body['id']}")
    assert detail.status_code == 200
    assert detail.json() == body

    listed = db_client.get("/api/v1/jobs")
    assert listed.status_code == 200
    list_body = listed.json()
    assert list_body["total"] == 1
    assert list_body["pages"] == 1
    assert list_body["items"][0]["id"] == body["id"]


def test_job_optional_fields_stay_null_and_are_not_invented(db_client: TestClient) -> None:
    minimal = create_job(
        db_client,
        title="  Data   Analyst ",
        company_name="  Beta   LLC ",
        company_website=None,
        job_location="",
        country=None,
        employment_type=None,
        workplace_type=None,
        experience_level=None,
        minimum_experience_years=None,
        maximum_experience_years=None,
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        salary_period=None,
        description=None,
        requirements=None,
        responsibilities=None,
        qualifications=None,
        benefits=None,
        application_url=None,
        posted_at=None,
        expires_at=None,
    )
    assert minimal["title"] == "Data Analyst"
    assert minimal["company_name"] == "Beta LLC"
    assert minimal["workplace_type"] == "unknown"
    for field_name in (
        "company_website",
        "job_location",
        "country",
        "employment_type",
        "experience_level",
        "minimum_experience_years",
        "maximum_experience_years",
        "salary_min",
        "salary_max",
        "salary_currency",
        "salary_period",
        "description",
        "requirements",
        "responsibilities",
        "qualifications",
        "benefits",
        "application_url",
        "posted_at",
        "expires_at",
        "external_job_id",
    ):
        assert minimal[field_name] is None, field_name


def test_manual_job_validation_errors(db_client: TestClient) -> None:
    assert db_client.post("/api/v1/jobs", json={"company_name": "Acme"}).status_code == 422
    assert db_client.post("/api/v1/jobs", json={"title": "Dev"}).status_code == 422
    assert (
        db_client.post("/api/v1/jobs", json=job_payload(title="   ")).status_code == 422
    )
    invalid_payloads = [
        job_payload(application_url="not a url"),
        job_payload(application_url="ftp://jobs.example.com/1"),
        job_payload(company_website="javascript:alert(1)"),
        job_payload(salary_min=200000, salary_max=100000),
        job_payload(salary_min=-10),
        job_payload(salary_currency="US"),
        job_payload(salary_period="decade"),
        job_payload(posted_at="2026-12-10T00:00:00Z", expires_at="2026-12-01T00:00:00Z"),
        job_payload(posted_at="not a date"),
        job_payload(minimum_experience_years=10, maximum_experience_years=2),
        job_payload(unknown_field="x"),
    ]
    for payload in invalid_payloads:
        response = db_client.post("/api/v1/jobs", json=payload)
        assert response.status_code == 422, payload
        assert response.json()["error"]["code"] == "validation_error"
    assert db_client.get("/api/v1/jobs").json()["total"] == 0


def test_job_update_and_partial_validation(db_client: TestClient) -> None:
    job = create_job(db_client)
    updated = db_client.patch(
        f"/api/v1/jobs/{job['id']}",
        json={
            "title": "Lead Data Engineer",
            "workplace_type": "remote",
            "salary_max": 180000,
            "benefits": "Health insurance, equity",
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["title"] == "Lead Data Engineer"
    assert body["workplace_type"] == "remote"
    assert body["salary_max"] == 180000
    assert body["salary_min"] == 120000
    assert body["benefits"] == "Health insurance, equity"
    assert body["content_hash"] != job["content_hash"]

    bad_salary = db_client.patch(f"/api/v1/jobs/{job['id']}", json={"salary_min": 300000})
    assert bad_salary.status_code == 400
    assert bad_salary.json()["error"]["code"] == "invalid_salary_range"

    bad_exp = db_client.patch(f"/api/v1/jobs/{job['id']}", json={"minimum_experience_years": 20})
    assert bad_exp.status_code == 400
    assert bad_exp.json()["error"]["code"] == "invalid_experience_range"

    bad_date = db_client.patch(
        f"/api/v1/jobs/{job['id']}", json={"expires_at": "2026-11-01T00:00:00Z"}
    )
    assert bad_date.status_code == 400
    assert bad_date.json()["error"]["code"] == "invalid_date_range"

    bad_null = db_client.patch(f"/api/v1/jobs/{job['id']}", json={"title": None})
    assert bad_null.status_code == 400
    assert bad_null.json()["error"]["code"] == "validation_error"

    invalid_enum = db_client.patch(
        f"/api/v1/jobs/{job['id']}", json={"salary_period": "decade"}
    )
    assert invalid_enum.status_code == 422

    assert db_client.patch("/api/v1/jobs/9999", json={"title": "X"}).status_code == 404


def test_job_delete_and_not_found(db_client: TestClient) -> None:
    job = create_job(db_client)
    db_client.post(f"/api/v1/jobs/{job['id']}/save", json={})
    deleted = db_client.delete(f"/api/v1/jobs/{job['id']}")
    assert deleted.status_code == 204
    missing = db_client.get(f"/api/v1/jobs/{job['id']}")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "job_not_found"
    assert db_client.get("/api/v1/saved-jobs").json()["total"] == 0
    assert db_client.delete("/api/v1/jobs/9999").status_code == 404


# --- Duplicate detection ---


def test_duplicate_same_application_url_is_rejected_even_with_allow_duplicate(
    db_client: TestClient,
) -> None:
    first = create_job(db_client)
    duplicate = db_client.post(
        "/api/v1/jobs",
        json=job_payload(
            title="Completely Different Title",
            company_name="Other Company",
            description="Different description.",
        ),
    )
    assert duplicate.status_code == 409
    error = duplicate.json()["error"]
    assert error["code"] == "duplicate_job"
    assert error["details"]["duplicates"][0]["job_id"] == first["id"]
    assert "same_application_url" in error["details"]["duplicates"][0]["reasons"]
    assert error["details"]["duplicates"][0]["source_name"] == "Manual Entry"

    override = db_client.post(
        "/api/v1/jobs?allow_duplicate=true",
        json=job_payload(
            title="Completely Different Title",
            company_name="Other Company",
            description="Different description.",
        ),
    )
    assert override.status_code == 409
    assert db_client.get("/api/v1/jobs").json()["total"] == 1


def test_likely_duplicate_company_title_location_requires_explicit_override(
    db_client: TestClient,
) -> None:
    first = create_job(db_client)
    likely_payload = job_payload(
        application_url="https://other.example.com/job/9",
        description="A totally different description.",
    )
    likely = db_client.post("/api/v1/jobs", json=likely_payload)
    assert likely.status_code == 409
    error = likely.json()["error"]
    assert error["code"] == "duplicate_job"
    reasons = error["details"]["duplicates"][0]["reasons"]
    assert "same_company_title_location" in reasons
    assert error["details"]["duplicates"][0]["job_id"] == first["id"]

    allowed = db_client.post("/api/v1/jobs?allow_duplicate=true", json=likely_payload)
    assert allowed.status_code == 201
    assert allowed.json()["id"] != first["id"]
    assert db_client.get("/api/v1/jobs").json()["total"] == 2


def test_different_company_or_location_is_not_treated_as_duplicate(
    db_client: TestClient,
) -> None:
    create_job(db_client)
    other_location = db_client.post(
        "/api/v1/jobs",
        json=job_payload(
            job_location="Dallas, TX",
            application_url="https://jobs.example.com/456",
            description="Different city role.",
        ),
    )
    assert other_location.status_code == 201
    other_company = db_client.post(
        "/api/v1/jobs",
        json=job_payload(
            company_name="Globex Inc",
            application_url="https://jobs.example.com/789",
            description="Same title, other company.",
        ),
    )
    assert other_company.status_code == 201
    only_title = db_client.post(
        "/api/v1/jobs",
        json=job_payload(
            title="Senior Data Engineer",
            company_name="Initech",
            job_location="Remote",
            application_url="https://jobs.example.com/321",
            description="Another company.",
        ),
    )
    assert only_title.status_code == 201


def test_duplicate_content_hash_detects_cross_url_repost(db_client: TestClient) -> None:
    first = create_job(db_client)
    repost = job_payload(
        company_name="Shared Description Company",
        job_location="Remote",
        application_url="https://jobs.example.com/first",
    )
    assert db_client.post("/api/v1/jobs", json=repost).status_code == 201
    copy = db_client.post(
        "/api/v1/jobs",
        json=job_payload(
            company_name="Shared Description Company",
            job_location="Remote",
            application_url="https://elsewhere.example.com/second",
        ),
    )
    assert copy.status_code == 409
    assert copy.json()["error"]["code"] == "duplicate_job"
    assert db_client.get(f"/api/v1/jobs/{first['id']}").status_code == 200


# --- Search, filters, sorting, pagination ---


def _seed_jobs(client: TestClient) -> list[dict[str, Any]]:
    jobs = [
        create_job(
            client,
            title="Senior Data Engineer",
            company_name="Acme Corp",
            job_location="Austin, TX",
            country="USA",
            workplace_type="hybrid",
            employment_type="Full-time",
            experience_level="Senior",
            salary_min=120000,
            salary_max=160000,
            salary_currency="USD",
            posted_at="2026-12-01T00:00:00Z",
            application_url="https://jobs.example.com/1",
            description="Pipelines one.",
        ),
        create_job(
            client,
            title="Data Analyst",
            company_name="Beta LLC",
            job_location="Remote",
            country="Canada",
            workplace_type="remote",
            employment_type="Contract",
            experience_level="Mid",
            salary_min=60000,
            salary_max=80000,
            salary_currency="CAD",
            posted_at="2026-11-15T00:00:00Z",
            application_url="https://jobs.example.com/2",
            description="Analytics two.",
        ),
        create_job(
            client,
            title="Backend Engineer",
            company_name="Globex Inc",
            job_location="London",
            country="UK",
            workplace_type="onsite",
            employment_type="Full-time",
            experience_level="Senior",
            salary_min=90000,
            salary_max=110000,
            salary_currency="GBP",
            posted_at="2026-10-01T00:00:00Z",
            application_url="https://jobs.example.com/3",
            description="APIs three.",
        ),
    ]
    return jobs


def test_search_and_filters(db_client: TestClient) -> None:
    jobs = _seed_jobs(db_client)

    by_keyword = db_client.get("/api/v1/jobs", params={"q": "data"}).json()
    assert by_keyword["total"] == 2
    assert {item["title"] for item in by_keyword["items"]} == {"Senior Data Engineer", "Data Analyst"}

    multi_keyword = db_client.get("/api/v1/jobs", params={"q": "senior engineer"}).json()
    assert multi_keyword["total"] == 1
    assert multi_keyword["items"][0]["id"] == jobs[0]["id"]

    by_company = db_client.get("/api/v1/jobs", params={"company": "acme"}).json()
    assert by_company["total"] == 1

    by_location = db_client.get("/api/v1/jobs", params={"location": "london"}).json()
    assert by_location["total"] == 1

    by_country = db_client.get("/api/v1/jobs", params={"country": "Canada"}).json()
    assert by_country["total"] == 1

    by_workplace = db_client.get("/api/v1/jobs", params={"workplace_type": "remote"}).json()
    assert by_workplace["total"] == 1
    assert by_workplace["items"][0]["title"] == "Data Analyst"

    by_employment = db_client.get("/api/v1/jobs", params={"employment_type": "full_time"}).json()
    assert by_employment["total"] == 2

    by_experience = db_client.get("/api/v1/jobs", params={"experience_level": "senior"}).json()
    assert by_experience["total"] == 2

    by_min_salary = db_client.get("/api/v1/jobs", params={"min_salary": 100000}).json()
    assert by_min_salary["total"] == 2

    by_max_salary = db_client.get("/api/v1/jobs", params={"max_salary": 70000}).json()
    assert by_max_salary["total"] == 1
    assert by_max_salary["items"][0]["title"] == "Data Analyst"

    by_currency = db_client.get("/api/v1/jobs", params={"salary_currency": "gbp"}).json()
    assert by_currency["total"] == 1

    posted_after = db_client.get("/api/v1/jobs", params={"posted_after": "2026-11-20T00:00:00Z"}).json()
    assert posted_after["total"] == 1

    posted_before = db_client.get("/api/v1/jobs", params={"posted_before": "2026-11-30T00:00:00Z"}).json()
    assert posted_before["total"] == 2

    by_source_type = db_client.get("/api/v1/jobs", params={"source_type": "url_import"}).json()
    assert by_source_type["total"] == 0
    manual = db_client.get("/api/v1/jobs", params={"source_type": "manual"}).json()
    assert manual["total"] == 3
    by_source_id = db_client.get("/api/v1/jobs", params={"source_id": jobs[0]["source_id"]}).json()
    assert by_source_id["total"] == 3

    empty = db_client.get("/api/v1/jobs", params={"q": "nonexistent"}).json()
    assert empty["total"] == 0
    assert empty["items"] == []
    assert empty["pages"] == 0

    assert db_client.get("/api/v1/jobs", params={"q": "%"}).json()["total"] == 0


def test_sorting_and_pagination(db_client: TestClient) -> None:
    jobs = _seed_jobs(db_client)

    newest = db_client.get("/api/v1/jobs", params={"sort": "newest"}).json()
    assert [item["id"] for item in newest["items"]] == [jobs[2]["id"], jobs[1]["id"], jobs[0]["id"]]

    oldest = db_client.get("/api/v1/jobs", params={"sort": "oldest"}).json()
    assert [item["id"] for item in oldest["items"]] == [jobs[0]["id"], jobs[1]["id"], jobs[2]["id"]]

    by_company = db_client.get("/api/v1/jobs", params={"sort": "company"}).json()
    assert [item["company_name"] for item in by_company["items"]] == [
        "Acme Corp",
        "Beta LLC",
        "Globex Inc",
    ]

    by_title = db_client.get("/api/v1/jobs", params={"sort": "title"}).json()
    assert [item["title"] for item in by_title["items"]] == [
        "Backend Engineer",
        "Data Analyst",
        "Senior Data Engineer",
    ]

    page1 = db_client.get("/api/v1/jobs", params={"page": 1, "page_size": 2}).json()
    assert page1["total"] == 3
    assert page1["pages"] == 2
    assert len(page1["items"]) == 2
    page2 = db_client.get("/api/v1/jobs", params={"page": 2, "page_size": 2}).json()
    assert len(page2["items"]) == 1
    assert page2["page"] == 2

    beyond = db_client.get("/api/v1/jobs", params={"page": 5, "page_size": 2}).json()
    assert beyond["items"] == []
    assert beyond["total"] == 3

    assert db_client.get("/api/v1/jobs", params={"page": 0}).status_code == 422
    assert db_client.get("/api/v1/jobs", params={"page_size": 101}).status_code == 422
    assert db_client.get("/api/v1/jobs", params={"sort": "random"}).status_code == 422


# --- Saved jobs and status management ---


def test_save_status_notes_and_saved_jobs_list(db_client: TestClient) -> None:
    job = create_job(db_client)
    other = create_job(
        db_client,
        title="Data Analyst",
        company_name="Beta LLC",
        application_url="https://jobs.example.com/2",
        description="Other role.",
    )

    saved = db_client.post(f"/api/v1/jobs/{job['id']}/save", json={})
    assert saved.status_code == 201
    saved_body = saved.json()
    assert saved_body["job_id"] == job["id"]
    assert saved_body["user_key"] == "local"
    assert saved_body["user_status"] == "SAVED"
    assert saved_body["notes"] is None
    assert saved_body["job"]["is_saved"] is True
    assert saved_body["job"]["status"] == "SAVED"

    detail = db_client.get(f"/api/v1/jobs/{job['id']}").json()
    assert detail["is_saved"] is True
    assert detail["user_status"] == "SAVED"
    assert detail["status"] == "SAVED"

    listed = db_client.get("/api/v1/saved-jobs").json()
    assert listed["total"] == 1
    assert listed["items"][0]["job_id"] == job["id"]

    status_update = db_client.patch(
        f"/api/v1/jobs/{job['id']}/status", json={"status": "REVIEW_LATER"}
    )
    assert status_update.status_code == 200
    assert status_update.json()["status"] == "REVIEW_LATER"
    assert status_update.json()["user_status"] == "REVIEW_LATER"

    by_status = db_client.get("/api/v1/saved-jobs", params={"status": "REVIEW_LATER"}).json()
    assert by_status["total"] == 1
    assert db_client.get("/api/v1/saved-jobs", params={"status": "ARCHIVED"}).json()["total"] == 0

    notes = db_client.patch(
        f"/api/v1/jobs/{job['id']}/notes", json={"notes": "  Referred by Sam. Follow up Friday.  "}
    )
    assert notes.status_code == 200
    assert notes.json()["notes"] == "Referred by Sam. Follow up Friday."

    search_notes = db_client.get("/api/v1/saved-jobs", params={"q": "referred"}).json()
    assert search_notes["total"] == 1
    search_title = db_client.get("/api/v1/saved-jobs", params={"q": "data engineer"}).json()
    assert search_title["total"] == 1
    search_miss = db_client.get("/api/v1/saved-jobs", params={"q": "nothing"}).json()
    assert search_miss["total"] == 0

    saved_filter = db_client.get("/api/v1/jobs", params={"saved": "true"}).json()
    assert saved_filter["total"] == 1
    unsaved_filter = db_client.get("/api/v1/jobs", params={"saved": "false"}).json()
    assert unsaved_filter["total"] == 1
    assert unsaved_filter["items"][0]["id"] == other["id"]

    # Status can be changed on an unsaved job and creates a saved entry.
    dismissed = db_client.patch(
        f"/api/v1/jobs/{other['id']}/status", json={"status": "DISMISSED"}
    )
    assert dismissed.status_code == 200
    assert dismissed.json()["is_saved"] is True
    assert dismissed.json()["status"] == "DISMISSED"
    assert db_client.get("/api/v1/saved-jobs").json()["total"] == 2

    # Notes can be added to an unsaved job; it becomes saved.
    third = create_job(
        db_client,
        title="Support Engineer",
        company_name="Initech",
        application_url="https://jobs.example.com/3",
        description="Third role.",
    )
    noted = db_client.patch(f"/api/v1/jobs/{third['id']}/notes", json={"notes": "Interesting"})
    assert noted.status_code == 200
    assert noted.json()["is_saved"] is True
    assert noted.json()["notes"] == "Interesting"

    cleared_notes = db_client.patch(f"/api/v1/jobs/{third['id']}/notes", json={"notes": None})
    assert cleared_notes.json()["notes"] is None

    reset = db_client.patch(f"/api/v1/jobs/{job['id']}/status", json={"status": "NEW"})
    assert reset.status_code == 200
    assert reset.json()["status"] == "NEW"
    assert reset.json()["is_saved"] is False
    assert reset.json()["notes"] is None

    removed = db_client.delete(f"/api/v1/jobs/{job['id']}/save")
    assert removed.status_code == 204
    detail_after = db_client.get(f"/api/v1/jobs/{job['id']}").json()
    assert detail_after["is_saved"] is False
    assert detail_after["status"] == "NEW"

    assert db_client.post("/api/v1/jobs/9999/save", json={}).status_code == 404
    assert db_client.delete("/api/v1/jobs/9999/save").status_code == 404
    assert db_client.patch("/api/v1/jobs/9999/status", json={"status": "SAVED"}).status_code == 404
    assert db_client.patch("/api/v1/jobs/9999/notes", json={"notes": "x"}).status_code == 404
    bad_status = db_client.patch(f"/api/v1/jobs/{job['id']}/status", json={"status": "APPLIED"})
    assert bad_status.status_code == 422
    assert db_client.patch(f"/api/v1/jobs/{job['id']}/status", json={"status": None}).status_code == 422


def test_saved_jobs_pagination_and_validation(db_client: TestClient) -> None:
    jobs = _seed_jobs(db_client)
    for job in jobs:
        assert db_client.post(f"/api/v1/jobs/{job['id']}/save", json={}).status_code == 201
    assert db_client.post(f"/api/v1/jobs/{jobs[0]['id']}/save", json={}).status_code == 201

    page1 = db_client.get("/api/v1/saved-jobs", params={"page": 1, "page_size": 2}).json()
    assert page1["total"] == 3
    assert page1["pages"] == 2
    assert len(page1["items"]) == 2
    page2 = db_client.get("/api/v1/saved-jobs", params={"page": 2, "page_size": 2}).json()
    assert len(page2["items"]) == 1
    assert db_client.get("/api/v1/saved-jobs", params={"status": "BOGUS"}).status_code == 422
    assert db_client.get("/api/v1/saved-jobs", params={"page_size": 101}).status_code == 422


def test_job_source_relationships_and_no_duplicate_sources(db_client: TestClient) -> None:
    first = create_job(db_client)
    second = create_job(
        db_client,
        title="Other Role",
        company_name="Other Co",
        application_url="https://jobs.example.com/other",
        description="Other.",
    )
    assert first["source_id"] == second["source_id"]
    assert first["source_type"] == "manual"
    assert second["source_name"] == "Manual Entry"
