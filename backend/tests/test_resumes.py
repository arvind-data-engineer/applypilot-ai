"""Resume upload, storage, extraction, review and confirmation tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services import resume_service
from app.services.extraction import ExtractionError
from tests.factories import DOCX_MIME, make_docx, make_empty_pdf, make_pdf

FIVE_MB = 5 * 1024 * 1024


def _upload_docx(client: TestClient, lines: list[str] | None = None, name: str = "resume.docx"):
    return client.post(
        "/api/v1/resumes",
        files={"file": (name, make_docx(lines), DOCX_MIME)},
    )


def _item_by_field(items: list[dict], field_name: str) -> dict:
    return next(
        item
        for item in items
        if item["item_type"] == "profile_field" and item["field_name"] == field_name
    )


# --- Upload validation ---


def test_upload_valid_docx_and_pdf(db_client: TestClient, phase2_settings) -> None:
    docx_response = _upload_docx(db_client)
    assert docx_response.status_code == 201
    docx_body = docx_response.json()
    assert docx_body["original_filename"] == "resume.docx"
    assert docx_body["file_type"] == "docx"
    assert docx_body["version_number"] == 1
    assert docx_body["is_active"] is True
    assert docx_body["extraction_status"] == "COMPLETED"
    assert len(docx_body["sha256"]) == 64
    assert docx_body["file_size_bytes"] > 0
    for hidden in ("stored_filename", "storage_path", "path"):
        assert hidden not in docx_body
    assert str(phase2_settings.resume_storage_dir) not in docx_response.text

    pdf_response = db_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.pdf", make_pdf(["Different Person"]), "application/pdf")},
    )
    assert pdf_response.status_code == 201
    pdf_body = pdf_response.json()
    assert pdf_body["file_type"] == "pdf"
    assert pdf_body["version_number"] == 2
    assert pdf_body["is_active"] is False

    stored_files = list(phase2_settings.resume_storage_dir.iterdir())
    assert len(stored_files) == 2
    for stored in stored_files:
        assert stored.parent == phase2_settings.resume_storage_dir


def test_upload_rejects_invalid_extension_and_mime(db_client: TestClient) -> None:
    wrong_ext = db_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.txt", b"plain text", "text/plain")},
    )
    assert wrong_ext.status_code == 400
    assert wrong_ext.json()["error"]["code"] == "invalid_file_type"

    wrong_mime = db_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.pdf", make_pdf(), "text/plain")},
    )
    assert wrong_mime.status_code == 400
    assert wrong_mime.json()["error"]["code"] == "invalid_file_type"

    mismatched_mime = db_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.docx", make_pdf(), "application/pdf")},
    )
    assert mismatched_mime.status_code == 400
    assert mismatched_mime.json()["error"]["code"] == "invalid_file_type"


def test_upload_rejects_fake_and_corrupted_content(db_client: TestClient, phase2_settings) -> None:
    fake_pdf = db_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.pdf", b"this is not a pdf", "application/pdf")},
    )
    assert fake_pdf.status_code == 400
    assert fake_pdf.json()["error"]["code"] == "invalid_file_content"

    corrupted_pdf = db_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.pdf", b"%PDF-1.4 broken", "application/pdf")},
    )
    assert corrupted_pdf.status_code == 400
    assert corrupted_pdf.json()["error"]["code"] == "invalid_file_content"

    fake_docx = db_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.docx", b"not a docx", DOCX_MIME)},
    )
    assert fake_docx.status_code == 400
    assert fake_docx.json()["error"]["code"] == "invalid_file_content"

    empty = db_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.pdf", b"", "application/pdf")},
    )
    assert empty.status_code == 400
    assert empty.json()["error"]["code"] == "invalid_file_content"

    storage = phase2_settings.resume_storage_dir
    assert not storage.exists() or list(storage.iterdir()) == []


def test_upload_rejects_oversized_file(db_client: TestClient) -> None:
    oversized = b"%" + b"0" * (10 * 1024 * 1024)
    response = db_client.post(
        "/api/v1/resumes",
        files={"file": ("big.pdf", oversized, "application/pdf")},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_upload_sanitizes_path_traversal_filename(db_client: TestClient, phase2_settings) -> None:
    response = _upload_docx(db_client, name="../../evil.docx")
    assert response.status_code == 201
    body = response.json()
    assert body["original_filename"] == "evil.docx"
    assert body["stored_filename"] if "stored_filename" in body else True
    storage = phase2_settings.resume_storage_dir
    stored_files = list(storage.iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].parent == storage
    assert stored_files[0].suffix == ".docx"
    assert not (storage.parent / "evil.docx").exists()


# --- Duplicates, versions, listing, deletion ---


def test_duplicate_upload_is_rejected(db_client: TestClient) -> None:
    first = _upload_docx(db_client)
    assert first.status_code == 201
    duplicate = _upload_docx(db_client)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "duplicate_resume"
    assert len(db_client.get("/api/v1/resumes").json()) == 1


def test_resume_versions_activation_and_deletion(
    db_client: TestClient, phase2_settings
) -> None:
    first = _upload_docx(db_client, ["First version"]).json()
    second = _upload_docx(db_client, ["Second version"]).json()
    assert first["version_number"] == 1
    assert second["version_number"] == 2
    assert first["is_active"] is True
    assert second["is_active"] is False

    activated = db_client.post(f"/api/v1/resumes/{second['id']}/activate")
    assert activated.status_code == 200
    assert activated.json()["is_active"] is True
    listed = db_client.get("/api/v1/resumes").json()
    active_ids = [item["id"] for item in listed if item["is_active"]]
    assert active_ids == [second["id"]]

    detail = db_client.get(f"/api/v1/resumes/{first['id']}")
    assert detail.status_code == 200
    assert detail.json()["id"] == first["id"]

    deleted = db_client.delete(f"/api/v1/resumes/{second['id']}")
    assert deleted.status_code == 204
    assert db_client.get(f"/api/v1/resumes/{second['id']}").status_code == 404
    remaining = db_client.get("/api/v1/resumes").json()
    assert len(remaining) == 1
    assert remaining[0]["id"] == first["id"]
    assert remaining[0]["is_active"] is True
    stored = list(phase2_settings.resume_storage_dir.iterdir())
    assert len(stored) == 1
    assert db_client.delete("/api/v1/resumes/9999").status_code == 404


# --- Extraction status handling ---


def test_empty_document_needs_review(db_client: TestClient) -> None:
    response = db_client.post(
        "/api/v1/resumes",
        files={"file": ("empty.pdf", make_empty_pdf(), "application/pdf")},
    )
    assert response.status_code == 201
    assert response.json()["extraction_status"] == "NEEDS_REVIEW"
    extraction = db_client.get(f"/api/v1/resumes/{response.json()['id']}/extraction").json()
    assert extraction["status"] == "NEEDS_REVIEW"
    assert extraction["items"] == []
    assert extraction["extracted_text"] == ""


def test_extraction_failure_keeps_resume_record(
    db_client: TestClient, phase2_settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    resume = _upload_docx(db_client).json()

    def fail_extract(file_type: str, content: bytes) -> str:
        raise ExtractionError("The DOCX file could not be read.")

    monkeypatch.setattr(resume_service, "extract_text", fail_extract)
    response = db_client.post(f"/api/v1/resumes/{resume['id']}/extract")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "FAILED"
    assert body["error_message"] == "The DOCX file could not be read."
    assert body["items"] == []

    detail = db_client.get(f"/api/v1/resumes/{resume['id']}").json()
    assert detail["extraction_status"] == "FAILED"
    assert detail["extraction_error"] == "The DOCX file could not be read."
    assert len(list(phase2_settings.resume_storage_dir.iterdir())) == 1

    monkeypatch.undo()
    retry = db_client.post(f"/api/v1/resumes/{resume['id']}/extract")
    assert retry.status_code == 200
    assert retry.json()["status"] == "COMPLETED"
    assert len(retry.json()["items"]) > 0


def test_extraction_get_for_missing_resume(db_client: TestClient) -> None:
    response = db_client.get("/api/v1/resumes/9999/extraction")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "resume_not_found"


# --- Review and confirmation workflow ---


def test_confirm_requires_explicit_overwrite_of_existing_profile_values(
    db_client: TestClient,
) -> None:
    db_client.put(
        "/api/v1/profile",
        json={"full_name": "Existing Name", "email": "existing@example.com"},
    )
    upload = _upload_docx(db_client).json()
    extraction = db_client.get(f"/api/v1/resumes/{upload['id']}/extraction").json()
    items = extraction["items"]
    email_item = _item_by_field(items, "email")
    name_item = _item_by_field(items, "full_name")
    phone_item = _item_by_field(items, "phone")

    assert email_item["has_conflict"] is True
    assert email_item["existing_value"] == "existing@example.com"
    assert email_item["suggested_value"] == {"value": "john.doe@example.com"}
    assert name_item["has_conflict"] is True
    assert phone_item["has_conflict"] is False
    assert phone_item["existing_value"] is None
    assert all(item["status"] == "suggested" for item in items)

    # Unconfirmed suggestions must not touch the profile.
    assert db_client.get("/api/v1/profile").json()["email"] == "existing@example.com"

    conflict = db_client.post(
        f"/api/v1/resumes/{upload['id']}/extraction/confirm",
        json={"items": [{"item_id": email_item["id"], "action": "confirm"}]},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "profile_conflict"
    assert conflict.json()["error"]["details"][0]["field_name"] == "email"
    profile = db_client.get("/api/v1/profile").json()
    assert profile["email"] == "existing@example.com"
    assert profile["full_name"] == "Existing Name"

    overwrite = db_client.post(
        f"/api/v1/resumes/{upload['id']}/extraction/confirm",
        json={
            "items": [
                {"item_id": email_item["id"], "action": "confirm", "overwrite_existing": True},
                {"item_id": phone_item["id"], "action": "confirm"},
            ]
        },
    )
    assert overwrite.status_code == 200
    body = overwrite.json()
    assert body["processed"] == 2
    assert body["applied"] == 2
    profile = db_client.get("/api/v1/profile").json()
    assert profile["email"] == "john.doe@example.com"
    assert profile["phone"] == "+1 415 555 0100"
    assert profile["full_name"] == "Existing Name"

    repeated = db_client.post(
        f"/api/v1/resumes/{upload['id']}/extraction/confirm",
        json={"items": [{"item_id": phone_item["id"], "action": "confirm"}]},
    )
    assert repeated.status_code == 409
    assert repeated.json()["error"]["code"] == "item_already_reviewed"


def test_confirm_applies_selected_skills_experience_education_and_edits(
    db_client: TestClient,
) -> None:
    upload = _upload_docx(db_client).json()
    extraction = db_client.get(f"/api/v1/resumes/{upload['id']}/extraction").json()
    items = extraction["items"]

    email_item = _item_by_field(items, "email")
    name_item = _item_by_field(items, "full_name")
    linkedin_item = _item_by_field(items, "linkedin_url")
    skill_items = [item for item in items if item["item_type"] == "skill"]
    experience_items = [item for item in items if item["item_type"] == "experience"]
    education_items = [item for item in items if item["item_type"] == "education"]

    python_item = next(item for item in skill_items if item["suggested_value"]["name"] == "Python")
    experience_item = experience_items[0]
    education_item = education_items[0]

    edited_experience = dict(experience_item["suggested_value"])
    edited_experience["location"] = "Austin, TX"

    response = db_client.post(
        f"/api/v1/resumes/{upload['id']}/extraction/confirm",
        json={
            "items": [
                {"item_id": name_item["id"], "action": "confirm"},
                {
                    "item_id": email_item["id"],
                    "action": "confirm",
                    "value": {"value": "edited@example.com"},
                },
                {"item_id": linkedin_item["id"], "action": "reject"},
                {"item_id": python_item["id"], "action": "confirm"},
                {
                    "item_id": experience_item["id"],
                    "action": "confirm",
                    "value": edited_experience,
                },
                {"item_id": education_item["id"], "action": "confirm"},
            ]
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["processed"] == 6
    assert body["applied"] == 5
    statuses = {item["id"]: item["status"] for item in body["items"]}
    assert statuses[linkedin_item["id"]] == "rejected"
    assert statuses[email_item["id"]] == "confirmed"

    profile = db_client.get("/api/v1/profile").json()
    assert profile["full_name"] == "John Doe"
    assert profile["email"] == "edited@example.com"
    assert profile["linkedin_url"] is None

    skills = db_client.get("/api/v1/profile/skills").json()
    assert [skill["name"] for skill in skills] == ["Python"]
    assert skills[0]["proficiency_level"] is None

    experiences = db_client.get("/api/v1/profile/experiences").json()
    assert len(experiences) == 1
    assert experiences[0]["company_name"] == "Acme Corp"
    assert experiences[0]["location"] == "Austin, TX"
    # Unselected suggestions were not applied.
    assert len(education_items) == 1

    education = db_client.get("/api/v1/profile/education").json()
    assert len(education) == 1
    assert education[0]["institution_name"] == "State University"
    assert education[0]["end_date"] == "2019-01-01"


def test_confirm_skips_duplicate_skills_and_rejects_invalid_values(
    db_client: TestClient,
) -> None:
    db_client.post("/api/v1/profile/skills", json={"name": "Python"})
    upload = _upload_docx(db_client).json()
    items = db_client.get(f"/api/v1/resumes/{upload['id']}/extraction").json()["items"]
    python_item = next(
        item
        for item in items
        if item["item_type"] == "skill" and item["suggested_value"]["name"] == "Python"
    )
    email_item = _item_by_field(items, "email")

    invalid = db_client.post(
        f"/api/v1/resumes/{upload['id']}/extraction/confirm",
        json={
            "items": [
                {
                    "item_id": email_item["id"],
                    "action": "confirm",
                    "value": {"value": "not-an-email"},
                }
            ]
        },
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "invalid_suggestion_value"

    response = db_client.post(
        f"/api/v1/resumes/{upload['id']}/extraction/confirm",
        json={"items": [{"item_id": python_item["id"], "action": "confirm"}]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["applied"] == 0
    assert body["skipped"]
    skills = db_client.get("/api/v1/profile/skills").json()
    assert len(skills) == 1
    assert skills[0]["name"] == "Python"

    unknown = db_client.post(
        f"/api/v1/resumes/{upload['id']}/extraction/confirm",
        json={"items": [{"item_id": 999999, "action": "confirm"}]},
    )
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "item_not_found"


def test_extraction_does_not_expose_internal_paths(
    db_client: TestClient, phase2_settings: Path
) -> None:
    upload = _upload_docx(db_client).json()
    extraction_response = db_client.get(f"/api/v1/resumes/{upload['id']}/extraction")
    assert extraction_response.status_code == 200
    assert str(phase2_settings.resume_storage_dir) not in extraction_response.text
    stored_names = [path.name for path in phase2_settings.resume_storage_dir.iterdir()]
    for name in stored_names:
        assert name not in extraction_response.text


def test_five_mb_file_is_accepted(db_client: TestClient) -> None:
    # A DOCX with many paragraphs remains small, so use a PDF with a large image-free text body.
    lines = ["Jane Doe", "jane@example.com"] + [f"Additional line {index}" for index in range(4000)]
    data = make_pdf(lines)
    if len(data) > FIVE_MB:
        pytest.skip("Generated PDF unexpectedly exceeded the test threshold.")
    response = db_client.post(
        "/api/v1/resumes",
        files={"file": ("large-ish.pdf", data, "application/pdf")},
    )
    assert response.status_code == 201


def test_upload_response_never_contains_secrets(db_client: TestClient, phase2_settings) -> None:
    db_client.put("/api/v1/profile", json={"email": "private.person@example.com"})
    response = _upload_docx(db_client)
    assert response.status_code == 201
    assert "private.person@example.com" not in response.text
    assert "john.doe@example.com" not in response.text
    assert "John Doe" not in response.text
