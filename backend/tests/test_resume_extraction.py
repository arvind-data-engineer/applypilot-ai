"""Deterministic text extraction and parser unit tests."""

from __future__ import annotations

from datetime import date

import pytest

from app.services.extraction import (
    ExtractionError,
    extract_text,
    parse_resume_text,
)
from tests.factories import (
    SAMPLE_RESUME_LINES,
    make_docx,
    make_empty_pdf,
    make_pdf,
)


def test_extract_text_from_pdf_preserves_readable_lines() -> None:
    text = extract_text("pdf", make_pdf())
    assert "John Doe" in text
    assert "john.doe@example.com" in text
    assert "Skills" in text
    assert "\n" in text


def test_extract_text_from_docx_preserves_paragraphs() -> None:
    text = extract_text("docx", make_docx(["First paragraph", "", "Second paragraph"]))
    assert "First paragraph" in text
    assert "Second paragraph" in text


def test_extract_text_handles_empty_documents() -> None:
    assert extract_text("pdf", make_empty_pdf()) == ""
    assert extract_text("docx", make_docx([])) == ""


def test_extract_text_handles_corrupted_documents() -> None:
    with pytest.raises(ExtractionError, match="PDF file could not be read"):
        extract_text("pdf", b"%PDF-1.4 corrupted bytes")
    with pytest.raises(ExtractionError, match="DOCX file could not be read"):
        extract_text("docx", b"not a zip file")


def test_extract_text_rejects_unknown_file_type() -> None:
    with pytest.raises(ExtractionError, match="Unsupported"):
        extract_text("txt", b"hello")


def test_parse_resume_text_extracts_clear_fields_and_sections() -> None:
    text = "\n".join(SAMPLE_RESUME_LINES)
    suggestions = parse_resume_text(text)
    by_field = {
        item.field_name: item.suggested_value
        for item in suggestions
        if item.item_type == "profile_field"
    }
    assert by_field["full_name"] == {"value": "John Doe"}
    assert by_field["email"] == {"value": "john.doe@example.com"}
    assert by_field["phone"] == {"value": "+1 415 555 0100"}
    assert by_field["linkedin_url"]["value"] == "https://www.linkedin.com/in/johndoe"
    assert by_field["github_url"]["value"] == "https://github.com/johndoe"

    skills = [item.suggested_value for item in suggestions if item.item_type == "skill"]
    skill_names = [skill["name"] for skill in skills]
    assert "Python" in skill_names
    assert "PostgreSQL" in skill_names
    assert "Airflow" in skill_names
    python = next(skill for skill in skills if skill["name"] == "Python")
    assert python["category"] == "programming_languages"
    assert "proficiency_level" not in python

    experiences = [item.suggested_value for item in suggestions if item.item_type == "experience"]
    assert len(experiences) == 2
    current = experiences[0]
    assert current["company_name"] == "Acme Corp"
    assert current["job_title"] == "Data Engineer"
    assert current["start_date"] == "2022-01-01"
    assert current["end_date"] is None
    assert current["is_current"] is True
    previous = experiences[1]
    assert previous["company_name"] == "Beta LLC"
    assert previous["job_title"] == "Senior Data Analyst"
    assert previous["start_date"] == "2019-06-01"
    assert previous["end_date"] == "2021-12-01"
    assert previous["is_current"] is False

    education = [item.suggested_value for item in suggestions if item.item_type == "education"]
    assert len(education) == 1
    assert education[0]["institution_name"] == "State University"
    assert "Bachelor of Science" in education[0]["degree"]
    assert education[0]["start_date"] == "2015-01-01"
    assert education[0]["end_date"] == "2019-01-01"

    assert all(item.evidence for item in suggestions)


def test_parse_resume_text_leaves_uncertain_fields_empty() -> None:
    text = "Some notes about a career in data.\nNo clear name or contact details."
    suggestions = parse_resume_text(text)
    assert all(item.item_type != "profile_field" for item in suggestions)
    assert all(item.item_type != "experience" for item in suggestions)
    assert all(item.item_type != "education" for item in suggestions)


def test_parse_resume_text_handles_inline_skill_heading() -> None:
    text = "Jane Smith\njane.smith@example.com\n\nSkills: Go, Redis, Tableau\n"
    suggestions = parse_resume_text(text)
    skills = [item.suggested_value["name"] for item in suggestions if item.item_type == "skill"]
    assert skills == ["Go", "Redis", "Tableau"]
    dates = [item for item in suggestions if item.item_type == "experience"]
    assert dates == []


def test_parse_resume_text_deduplicates_skills() -> None:
    text = "Skills\nPython, python, PYTHON, SQL"
    suggestions = parse_resume_text(text)
    names = [item.suggested_value["name"] for item in suggestions if item.item_type == "skill"]
    assert len(names) == 2


def test_parse_resume_text_does_not_use_latest_experience_as_current() -> None:
    text = (
        "Experience\n"
        "Analyst\nAcme Corp\n2018 - 2020\n"
        "Engineer\nBeta LLC\n2021 - 2023\n"
    )
    suggestions = parse_resume_text(text)
    experiences = [item.suggested_value for item in suggestions if item.item_type == "experience"]
    assert experiences
    assert all(experience["is_current"] is False for experience in experiences)
    assert all(experience["company_name"] in {"Acme Corp", "Beta LLC"} for experience in experiences)
