"""Employment, education and skill CRUD tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


# --- Employment history ---


def test_experience_crud_and_multiple_records(db_client: TestClient) -> None:
    empty = db_client.get("/api/v1/profile/experiences")
    assert empty.status_code == 200
    assert empty.json() == []

    first = db_client.post(
        "/api/v1/profile/experiences",
        json={
            "company_name": "Acme Corp",
            "job_title": "Data Engineer",
            "employment_type": "Full-time",
            "location": "Austin, TX",
            "start_date": "2022-01-15",
            "end_date": None,
            "is_current": True,
            "responsibilities": "Built pipelines.",
            "achievements": "Cut runtime by 40%.",
            "technologies": ["Python", "SQL"],
        },
    )
    assert first.status_code == 201
    first_body = first.json()
    assert first_body["company_name"] == "Acme Corp"
    assert first_body["is_current"] is True
    assert first_body["technologies"] == ["Python", "SQL"]

    second = db_client.post(
        "/api/v1/profile/experiences",
        json={
            "company_name": "Beta LLC",
            "job_title": "Data Analyst",
            "start_date": "2019-06-01",
            "end_date": "2021-12-31",
        },
    )
    assert second.status_code == 201

    listed = db_client.get("/api/v1/profile/experiences").json()
    assert len(listed) == 2
    # Ordered by start date descending, both records preserved.
    assert [item["company_name"] for item in listed] == ["Acme Corp", "Beta LLC"]

    updated = db_client.patch(
        f"/api/v1/profile/experiences/{second.json()['id']}",
        json={"job_title": "Senior Data Analyst", "technologies": ["Excel", "SQL"]},
    )
    assert updated.status_code == 200
    assert updated.json()["job_title"] == "Senior Data Analyst"
    assert updated.json()["technologies"] == ["Excel", "SQL"]
    assert updated.json()["company_name"] == "Beta LLC"

    deleted = db_client.delete(f"/api/v1/profile/experiences/{second.json()['id']}")
    assert deleted.status_code == 204
    remaining = db_client.get("/api/v1/profile/experiences").json()
    assert len(remaining) == 1
    assert remaining[0]["id"] == first_body["id"]

    missing = db_client.delete(f"/api/v1/profile/experiences/{second.json()['id']}")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "experience_not_found"


def test_experience_rejects_end_date_before_start_date(db_client: TestClient) -> None:
    response = db_client.post(
        "/api/v1/profile/experiences",
        json={
            "company_name": "Acme",
            "job_title": "Engineer",
            "start_date": "2022-05-01",
            "end_date": "2021-05-01",
        },
    )
    assert response.status_code == 422

    created = db_client.post(
        "/api/v1/profile/experiences",
        json={
            "company_name": "Acme",
            "job_title": "Engineer",
            "start_date": "2022-05-01",
            "end_date": "2023-05-01",
        },
    )
    assert created.status_code == 201
    experience_id = created.json()["id"]
    bad_update = db_client.patch(
        f"/api/v1/profile/experiences/{experience_id}",
        json={"end_date": "2021-01-01"},
    )
    assert bad_update.status_code == 400
    assert bad_update.json()["error"]["code"] == "invalid_date_range"


def test_experience_current_requires_no_end_date(db_client: TestClient) -> None:
    response = db_client.post(
        "/api/v1/profile/experiences",
        json={
            "company_name": "Acme",
            "job_title": "Engineer",
            "start_date": "2022-05-01",
            "end_date": "2023-05-01",
            "is_current": True,
        },
    )
    assert response.status_code == 422

    created = db_client.post(
        "/api/v1/profile/experiences",
        json={
            "company_name": "Acme",
            "job_title": "Engineer",
            "start_date": "2022-05-01",
            "end_date": "2023-05-01",
        },
    )
    experience_id = created.json()["id"]
    conflict = db_client.patch(
        f"/api/v1/profile/experiences/{experience_id}", json={"is_current": True}
    )
    assert conflict.status_code == 400
    ok = db_client.patch(
        f"/api/v1/profile/experiences/{experience_id}",
        json={"is_current": True, "end_date": None},
    )
    assert ok.status_code == 200
    assert ok.json()["is_current"] is True
    assert ok.json()["end_date"] is None


def test_experience_invalid_payloads(db_client: TestClient) -> None:
    missing_company = db_client.post(
        "/api/v1/profile/experiences",
        json={"company_name": "", "job_title": "Engineer", "start_date": "2022-01-01"},
    )
    assert missing_company.status_code == 422
    missing_start = db_client.post(
        "/api/v1/profile/experiences",
        json={"company_name": "Acme", "job_title": "Engineer"},
    )
    assert missing_start.status_code == 422
    unknown_record = db_client.patch("/api/v1/profile/experiences/9999", json={"job_title": "X"})
    assert unknown_record.status_code == 404


# --- Education history ---


def test_education_crud_and_incomplete_information(db_client: TestClient) -> None:
    assert db_client.get("/api/v1/profile/education").json() == []

    minimal = db_client.post(
        "/api/v1/profile/education",
        json={"institution_name": "State University"},
    )
    assert minimal.status_code == 201
    minimal_body = minimal.json()
    assert minimal_body["degree"] is None
    assert minimal_body["grade"] is None
    assert minimal_body["start_date"] is None
    assert minimal_body["is_current"] is False

    complete = db_client.post(
        "/api/v1/profile/education",
        json={
            "institution_name": "Institute of Technology",
            "degree": "Bachelor of Science",
            "field_of_study": "Computer Science",
            "start_date": "2015-08-01",
            "end_date": "2019-05-01",
            "grade": "8.5 CGPA",
            "description": "Coursework in data systems.",
        },
    )
    assert complete.status_code == 201
    listed = db_client.get("/api/v1/profile/education").json()
    assert len(listed) == 2
    assert listed[0]["institution_name"] == "Institute of Technology"

    updated = db_client.patch(
        f"/api/v1/profile/education/{complete.json()['id']}",
        json={"grade": "9.0 CGPA"},
    )
    assert updated.status_code == 200
    assert updated.json()["grade"] == "9.0 CGPA"

    deleted = db_client.delete(f"/api/v1/profile/education/{minimal_body['id']}")
    assert deleted.status_code == 204
    assert len(db_client.get("/api/v1/profile/education").json()) == 1
    assert db_client.delete(f"/api/v1/profile/education/{minimal_body['id']}").status_code == 404


def test_education_date_validation(db_client: TestClient) -> None:
    bad = db_client.post(
        "/api/v1/profile/education",
        json={
            "institution_name": "State University",
            "start_date": "2020-01-01",
            "end_date": "2019-01-01",
        },
    )
    assert bad.status_code == 422

    current_with_end = db_client.post(
        "/api/v1/profile/education",
        json={
            "institution_name": "State University",
            "start_date": "2020-01-01",
            "end_date": "2024-01-01",
            "is_current": True,
        },
    )
    assert current_with_end.status_code == 422

    created = db_client.post(
        "/api/v1/profile/education",
        json={
            "institution_name": "State University",
            "start_date": "2020-01-01",
            "end_date": "2024-01-01",
        },
    )
    edu_id = created.json()["id"]
    bad_update = db_client.patch(
        f"/api/v1/profile/education/{edu_id}", json={"end_date": "2019-01-01"}
    )
    assert bad_update.status_code == 400
    assert bad_update.json()["error"]["code"] == "invalid_date_range"
    ok = db_client.patch(
        f"/api/v1/profile/education/{edu_id}",
        json={"is_current": True, "end_date": None},
    )
    assert ok.status_code == 200
    assert ok.json()["is_current"] is True


# --- Skills ---


def test_skill_crud_and_categories(db_client: TestClient) -> None:
    assert db_client.get("/api/v1/profile/skills").json() == []

    created = db_client.post(
        "/api/v1/profile/skills",
        json={
            "name": "Python",
            "category": "programming_languages",
            "proficiency_level": "advanced",
            "years_of_experience": 5,
            "description": "Backend and data work.",
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "Python"
    assert body["category"] == "programming_languages"
    assert body["proficiency_level"] == "advanced"

    default_skill = db_client.post("/api/v1/profile/skills", json={"name": "Git"})
    assert default_skill.status_code == 201
    assert default_skill.json()["category"] == "other"
    assert default_skill.json()["proficiency_level"] is None
    assert default_skill.json()["years_of_experience"] is None

    updated = db_client.patch(
        f"/api/v1/profile/skills/{body['id']}",
        json={"category": "data_engineering", "proficiency_level": "expert"},
    )
    assert updated.status_code == 200
    assert updated.json()["category"] == "data_engineering"
    assert updated.json()["proficiency_level"] == "expert"

    listed = db_client.get("/api/v1/profile/skills").json()
    assert len(listed) == 2

    deleted = db_client.delete(f"/api/v1/profile/skills/{body['id']}")
    assert deleted.status_code == 204
    assert [item["name"] for item in db_client.get("/api/v1/profile/skills").json()] == ["Git"]
    assert db_client.delete(f"/api/v1/profile/skills/{body['id']}").status_code == 404


def test_skill_duplicates_are_rejected_case_insensitively(db_client: TestClient) -> None:
    first = db_client.post("/api/v1/profile/skills", json={"name": "PostgreSQL"})
    assert first.status_code == 201
    duplicate = db_client.post("/api/v1/profile/skills", json={"name": "  postgresql  "})
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "skill_exists"

    other = db_client.post("/api/v1/profile/skills", json={"name": "Docker"})
    assert other.status_code == 201
    rename_conflict = db_client.patch(
        f"/api/v1/profile/skills/{other.json()['id']}", json={"name": "POSTGRESQL"}
    )
    assert rename_conflict.status_code == 409
    assert rename_conflict.json()["error"]["code"] == "skill_exists"
    # Renaming to its own name with different case is allowed.
    self_rename = db_client.patch(
        f"/api/v1/profile/skills/{other.json()['id']}", json={"name": "docker"}
    )
    assert self_rename.status_code == 200


def test_skill_validation(db_client: TestClient) -> None:
    invalid_category = db_client.post(
        "/api/v1/profile/skills", json={"name": "Python", "category": "magic"}
    )
    assert invalid_category.status_code == 422
    invalid_level = db_client.post(
        "/api/v1/profile/skills", json={"name": "Python", "proficiency_level": "guru"}
    )
    assert invalid_level.status_code == 422
    invalid_years = db_client.post(
        "/api/v1/profile/skills", json={"name": "Python", "years_of_experience": -2}
    )
    assert invalid_years.status_code == 422
    empty_name = db_client.post("/api/v1/profile/skills", json={"name": "   "})
    assert empty_name.status_code == 422
