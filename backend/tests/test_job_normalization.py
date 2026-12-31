"""Unit tests for deterministic job normalization helpers."""

from __future__ import annotations

from datetime import datetime, timezone

from app.services.job_normalization import (
    application_url_key,
    compute_content_hash,
    normalize_company_name,
    normalize_currency,
    normalize_datetime,
    normalize_employment_type,
    normalize_key,
    normalize_location,
    normalize_multiline,
    normalize_number,
    normalize_salary_period,
    normalize_title,
    normalize_url,
    normalize_whitespace,
    normalize_workplace_type,
)


def test_whitespace_and_multiline() -> None:
    assert normalize_whitespace("  Senior   Data\n Engineer ") == "Senior Data Engineer"
    assert normalize_whitespace("   ") is None
    assert normalize_whitespace(None) is None
    assert normalize_multiline("Line 1  \r\n\r\n\r\nLine 2") == "Line 1\n\nLine 2"
    assert normalize_multiline("   ") is None


def test_company_title_and_location() -> None:
    assert normalize_company_name("  Acme   Corp ") == "Acme Corp"
    assert normalize_title(" Data   Engineer ") == "Data Engineer"
    assert normalize_key("Senior Data-Engineer!") == "senior data engineer"
    assert normalize_location(" Austin ,  TX ") == "Austin, TX"
    assert normalize_location(["Austin", "TX"]) == "Austin, TX"
    assert normalize_location("   ") is None


def test_employment_workplace_and_currency() -> None:
    assert normalize_employment_type("Full-time") == "full_time"
    assert normalize_employment_type("Contract") == "contract"
    assert normalize_employment_type("Intern") == "internship"
    assert normalize_employment_type("Something odd") == "other"
    assert normalize_employment_type(None) is None

    assert normalize_workplace_type("Remote") == "remote"
    assert normalize_workplace_type("Hybrid") == "hybrid"
    assert normalize_workplace_type("On-site") == "onsite"
    assert normalize_workplace_type("") == "unknown"
    assert normalize_workplace_type("Mars base") == "unknown"

    assert normalize_currency("$") == "USD"
    assert normalize_currency("usd") == "USD"
    assert normalize_currency("EUR") == "EUR"
    assert normalize_currency("rupees") == "INR"
    assert normalize_currency("dollars?") is None
    assert normalize_currency("") is None

    assert normalize_salary_period("Yearly") == "year"
    assert normalize_salary_period("per month") == "month"
    assert normalize_salary_period("hourly") == "hour"
    assert normalize_salary_period("sometimes") is None


def test_numbers_and_dates() -> None:
    assert normalize_number("120,000") == 120000.0
    assert normalize_number("12.5") == 12.5
    assert normalize_number("abc") is None
    assert normalize_number(True) is None
    assert normalize_number(None) is None

    parsed = normalize_datetime("2026-12-01")
    assert parsed == datetime(2026, 12, 1, tzinfo=timezone.utc)
    parsed_z = normalize_datetime("2026-12-01T10:30:00Z")
    assert parsed_z == datetime(2026, 12, 1, 10, 30, tzinfo=timezone.utc)
    naive = normalize_datetime(datetime(2026, 12, 1, 10, 30))
    assert naive is not None and naive.tzinfo == timezone.utc
    assert normalize_datetime("not a date") is None
    assert normalize_datetime("") is None


def test_url_normalization() -> None:
    assert normalize_url("https://Jobs.Example.com/123/?a=1#frag") == "https://jobs.example.com/123?a=1"
    assert normalize_url("jobs.example.com/apply") == "https://jobs.example.com/apply"
    assert normalize_url("http://example.com:80/path/") == "http://example.com/path"
    assert normalize_url("https://example.com:443/") == "https://example.com"
    assert normalize_url("ftp://example.com/file") is None
    assert normalize_url("https://user:pass@example.com") is None
    assert normalize_url("javascript:alert(1)") is None
    assert normalize_url("   ") is None
    assert application_url_key("https://Example.com/Job/1") == "https://example.com/job/1"


def test_content_hash_is_stable_and_whitespace_insensitive() -> None:
    first = compute_content_hash(
        title="Data Engineer",
        company_name="Acme Corp",
        job_location="Austin, TX",
        description="Build  data pipelines.",
    )
    second = compute_content_hash(
        title=" data  engineer ",
        company_name="acme corp",
        job_location="Austin,  TX",
        description="Build data\npipelines.",
    )
    different = compute_content_hash(
        title="Data Engineer",
        company_name="Acme Corp",
        job_location="Dallas, TX",
        description="Build data pipelines.",
    )
    assert first == second
    assert first != different
    assert len(first) == 64
