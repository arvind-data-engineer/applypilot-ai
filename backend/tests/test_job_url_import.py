"""Tests for SSRF-safe URL fetching, HTML parsing and URL import endpoints."""

from __future__ import annotations

import socket
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.integrations.job_sources import url_import
from app.integrations.job_sources.base import SourceAdapterError
from app.integrations.job_sources.url_import import HtmlParseError, parse_job_html
from app.services import url_safety
from app.services.url_safety import UrlSafetyError, fetch_url_html, validate_public_url

PUBLIC_IP = "93.184.216.34"
PUBLIC_IPV6 = "2606:2800:220:1:248:1893:25c8:1946"


def public_resolver(host: str, port: int, *args: Any, **kwargs: Any) -> list[Any]:
    return [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC_IP, port)),
        (socket.AF_INET6, socket.SOCK_STREAM, 6, "", (PUBLIC_IPV6, port, 0, 0)),
    ]


def resolver_returning(address: str):
    def _resolver(host: str, port: int, *args: Any, **kwargs: Any) -> list[Any]:
        family = socket.AF_INET6 if ":" in address else socket.AF_INET
        sockaddr: tuple[Any, ...] = (address, port) if family == socket.AF_INET else (address, port, 0, 0)
        return [(family, socket.SOCK_STREAM, 6, "", sockaddr)]

    return _resolver


def make_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)


JSON_LD_HTML = """
<!doctype html>
<html>
<head>
  <title>Senior Data Engineer | Example Jobs</title>
  <meta property="og:title" content="Senior Data Engineer">
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "JobPosting",
    "title": "Senior Data Engineer",
    "description": "<p>Build reliable data pipelines.</p><h3>Responsibilities</h3><ul><li>Design pipelines</li></ul><h3>Requirements</h3><ul><li>5+ years with Python</li></ul><h3>Benefits</h3><ul><li>Health insurance</li></ul>",
    "identifier": {"@type": "PropertyValue", "value": "JOB-123"},
    "datePosted": "2026-12-01",
    "validThrough": "2027-01-31",
    "employmentType": ["FULL_TIME"],
    "hiringOrganization": {"@type": "Organization", "name": "Acme Corp", "url": "https://acme.example.com"},
    "jobLocation": {"@type": "Place", "address": {"addressLocality": "Austin", "addressRegion": "TX", "addressCountry": "US"}},
    "jobLocationType": "TELECOMMUTE",
    "baseSalary": {
      "@type": "MonetaryAmount",
      "currency": "USD",
      "value": {"@type": "QuantitativeValue", "minValue": 120000, "maxValue": 160000, "unitText": "YEAR"}
    },
    "experienceRequirements": {"@type": "OccupationalExperienceRequirements", "monthsOfExperience": 60},
    "url": "https://jobs.example.com/postings/JOB-123"
  }
  </script>
</head>
<body><h1>Senior Data Engineer</h1></body>
</html>
"""

OPEN_GRAPH_HTML = """
<html><head>
  <title>Staff Platform Engineer | Example</title>
  <meta property="og:title" content="Staff Platform Engineer">
  <meta property="og:site_name" content="Example Careers">
  <meta property="og:description" content="Own the platform that powers our product.">
  <meta property="og:url" content="https://careers.example.com/jobs/42">
</head><body><p>Join our team.</p></body></html>
"""


# --- URL safety validation ---


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/job",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "gopher://example.com",
        "http://localhost/job",
        "http://localhost:8000/api/v1/profile",
        "http://127.0.0.1/job",
        "http://127.5.5.5/job",
        "http://10.0.0.5/job",
        "http://172.16.0.1/job",
        "http://192.168.1.10/job",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/job",
        "http://[fc00::1]/job",
        "http://[fe80::1]/job",
        "http://[::ffff:127.0.0.1]/job",
        "http://metadata.google.internal/computeMetadata/v1/",
        "https://user:secret@example.com/job",
        "not a url",
        "",
    ],
)
def test_validate_public_url_rejects_blocked_targets(url: str) -> None:
    with pytest.raises(UrlSafetyError):
        validate_public_url(url, resolver=public_resolver)


@pytest.mark.parametrize(
    "address",
    ["10.1.2.3", "172.20.1.1", "192.168.0.5", "127.0.0.1", "169.254.169.254", "::1", "fc00::1", "fe80::1"],
)
def test_dns_resolution_to_private_address_is_rejected(address: str) -> None:
    with pytest.raises(UrlSafetyError) as excinfo:
        validate_public_url("https://jobs.example.com/1", resolver=resolver_returning(address))
    assert excinfo.value.code == "blocked_address"


def test_validate_public_url_accepts_public_http_and_https() -> None:
    assert validate_public_url("https://jobs.example.com/1", resolver=public_resolver).startswith(
        "https://jobs.example.com/1"
    )
    assert validate_public_url("http://jobs.example.com/1", resolver=public_resolver).startswith(
        "http://jobs.example.com/1"
    )


def test_dns_failure_is_safe() -> None:
    def failing_resolver(*args: Any, **kwargs: Any) -> list[Any]:
        raise socket.gaierror("internal resolver detail")

    with pytest.raises(UrlSafetyError) as excinfo:
        validate_public_url("https://jobs.example.com/1", resolver=failing_resolver)
    assert excinfo.value.code == "dns_failure"
    assert "internal resolver detail" not in excinfo.value.message


# --- Safe fetching ---


def test_fetch_valid_html() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, html="<html><body><h1>Job</h1></body></html>", headers={"content-type": "text/html; charset=utf-8"})

    client = make_client(handler)
    final_url, html_text = fetch_url_html(
        "https://jobs.example.com/1", resolver=public_resolver, client=client
    )
    client.close()
    assert final_url == "https://jobs.example.com/1"
    assert "Job" in html_text
    assert len(calls) == 1
    # The connection URL uses the validated public IP, not the hostname.
    assert calls[0].url.host == PUBLIC_IP
    assert str(calls[0].url) == f"https://{PUBLIC_IP}/1"
    # The original hostname is kept for HTTP Host and TLS SNI/certificate checks.
    assert calls[0].headers["host"] == "jobs.example.com"
    assert calls[0].extensions["sni_hostname"] == "jobs.example.com"


def test_fetch_keeps_non_default_http_port_and_host_header() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, html="<html>OK</html>", headers={"content-type": "text/html"})

    client = make_client(handler)
    final_url, _ = fetch_url_html(
        "http://jobs.example.com:8080/job", resolver=public_resolver, client=client
    )
    client.close()
    assert final_url == "http://jobs.example.com:8080/job"
    assert str(calls[0].url) == f"http://{PUBLIC_IP}:8080/job"
    assert calls[0].headers["host"] == "jobs.example.com:8080"
    assert calls[0].extensions["sni_hostname"] == "jobs.example.com"


def test_redirect_to_public_page_is_followed() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(302, headers={"location": "https://jobs.example.com/final"})
        return httpx.Response(200, html="<html>Final</html>", headers={"content-type": "text/html"})

    client = make_client(handler)
    final_url, html_text = fetch_url_html(
        "https://jobs.example.com/start", resolver=public_resolver, client=client
    )
    client.close()
    assert final_url == "https://jobs.example.com/final"
    assert html_text == "<html>Final</html>"
    assert len(calls) == 2
    assert [str(request.url) for request in calls] == [
        f"https://{PUBLIC_IP}/start",
        f"https://{PUBLIC_IP}/final",
    ]
    assert [request.headers["host"] for request in calls] == [
        "jobs.example.com",
        "jobs.example.com",
    ]


def test_redirect_to_another_public_host_pins_that_host_ip() -> None:
    calls: list[httpx.Request] = []
    first_ip = "93.184.216.34"
    second_ip = "93.184.216.35"
    addresses = {"first.example.com": first_ip, "second.example.com": second_ip}
    resolved_hosts: list[str] = []

    def resolver(host: str, port: int, *args: Any, **kwargs: Any) -> list[Any]:
        resolved_hosts.append(host)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (addresses[host], port))]

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(302, headers={"location": "https://second.example.com/final"})
        return httpx.Response(200, html="<html>Moved</html>", headers={"content-type": "text/html"})

    client = make_client(handler)
    final_url, html_text = fetch_url_html(
        "https://first.example.com/start", resolver=resolver, client=client
    )
    client.close()
    assert final_url == "https://second.example.com/final"
    assert html_text == "<html>Moved</html>"
    assert resolved_hosts == ["first.example.com", "second.example.com"]
    assert [request.url.host for request in calls] == [first_ip, second_ip]
    assert [request.headers["host"] for request in calls] == [
        "first.example.com",
        "second.example.com",
    ]
    assert [request.extensions["sni_hostname"] for request in calls] == [
        "first.example.com",
        "second.example.com",
    ]


def test_redirect_to_private_address_is_blocked_before_request() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(302, headers={"location": "http://127.0.0.1:8000/api/v1/profile"})

    client = make_client(handler)
    with pytest.raises(UrlSafetyError) as excinfo:
        fetch_url_html("https://jobs.example.com/start", resolver=public_resolver, client=client)
    client.close()
    assert excinfo.value.code == "blocked_address"
    assert len(calls) == 1
    assert calls[0].url.host == PUBLIC_IP
    assert calls[0].headers["host"] == "jobs.example.com"


def test_dns_rebinding_cannot_redirect_connection_after_validation() -> None:
    """A DNS answer that changes after validation must not change the peer IP."""
    calls: list[httpx.Request] = []
    answers = [PUBLIC_IP, "127.0.0.1", "10.0.0.5", "169.254.169.254"]
    resolved_hosts: list[str] = []

    def rebinding_resolver(host: str, port: int, *args: Any, **kwargs: Any) -> list[Any]:
        resolved_hosts.append(host)
        index = min(len(resolved_hosts) - 1, len(answers) - 1)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (answers[index], port))]

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, html="<html>Pinned</html>", headers={"content-type": "text/html"})

    client = make_client(handler)
    final_url, html_text = fetch_url_html(
        "https://rebind.example.com/job", resolver=rebinding_resolver, client=client
    )
    client.close()
    assert final_url == "https://rebind.example.com/job"
    assert html_text == "<html>Pinned</html>"
    # The hostname is resolved once per hop. The connection uses that validated IP.
    assert resolved_hosts == ["rebind.example.com"]
    assert len(calls) == 1
    assert calls[0].url.host == PUBLIC_IP
    assert str(calls[0].url) == f"https://{PUBLIC_IP}/job"
    assert calls[0].headers["host"] == "rebind.example.com"
    assert calls[0].extensions["sni_hostname"] == "rebind.example.com"


def test_redirect_hop_is_revalidated_against_dns_change() -> None:
    """A redirect to a hostname that now resolves privately is blocked."""
    calls: list[httpx.Request] = []
    resolved_hosts: list[str] = []

    def resolver(host: str, port: int, *args: Any, **kwargs: Any) -> list[Any]:
        resolved_hosts.append(host)
        if host == "first.example.com":
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC_IP, port))]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(302, headers={"location": "https://internal.example.com/job"})

    client = make_client(handler)
    with pytest.raises(UrlSafetyError) as excinfo:
        fetch_url_html("https://first.example.com/start", resolver=resolver, client=client)
    client.close()
    assert excinfo.value.code == "blocked_address"
    assert resolved_hosts == ["first.example.com", "internal.example.com"]
    assert len(calls) == 1
    assert calls[0].url.host == PUBLIC_IP
    assert calls[0].headers["host"] == "first.example.com"



def test_too_many_redirects() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://jobs.example.com/loop"})

    client = make_client(handler)
    with pytest.raises(UrlSafetyError) as excinfo:
        fetch_url_html(
            "https://jobs.example.com/loop",
            resolver=public_resolver,
            client=client,
            max_redirects=2,
        )
    client.close()
    assert excinfo.value.code == "too_many_redirects"


def test_timeout_is_mapped_to_safe_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out talking to internal host")

    client = make_client(handler)
    with pytest.raises(UrlSafetyError) as excinfo:
        fetch_url_html("https://jobs.example.com/1", resolver=public_resolver, client=client)
    client.close()
    assert excinfo.value.code == "timeout"
    assert "internal host" not in excinfo.value.message


def test_oversized_response_is_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=b"<html>" + b"x" * 5000 + b"</html>", headers={"content-type": "text/html"}
        )

    client = make_client(handler)
    with pytest.raises(UrlSafetyError) as excinfo:
        fetch_url_html(
            "https://jobs.example.com/1",
            resolver=public_resolver,
            client=client,
            max_bytes=1000,
        )
    client.close()
    assert excinfo.value.code == "response_too_large"


def test_invalid_content_type_is_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"%PDF-1.4 fake", headers={"content-type": "application/pdf"})

    client = make_client(handler)
    with pytest.raises(UrlSafetyError) as excinfo:
        fetch_url_html("https://jobs.example.com/1", resolver=public_resolver, client=client)
    client.close()
    assert excinfo.value.code == "invalid_content_type"


def test_non_200_response_fails_safely() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, html="<html>Forbidden</html>", headers={"content-type": "text/html"})

    client = make_client(handler)
    with pytest.raises(UrlSafetyError) as excinfo:
        fetch_url_html("https://jobs.example.com/1", resolver=public_resolver, client=client)
    client.close()
    assert excinfo.value.code == "fetch_failed"


def test_fetch_uses_default_resolver_and_validates_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(url_safety.socket, "getaddrinfo", resolver_returning("127.0.0.1"))

    def forbidden_client(*args: Any, **kwargs: Any) -> httpx.Client:
        raise AssertionError("HTTP client must not be created for a blocked address.")

    monkeypatch.setattr(url_safety, "_default_client", forbidden_client)
    with pytest.raises(UrlSafetyError) as excinfo:
        fetch_url_html("http://example.com/job")
    assert excinfo.value.code == "blocked_address"


# --- HTML extraction ---


def test_parse_json_ld_jobposting_preferred() -> None:
    job, method, metadata = parse_job_html(JSON_LD_HTML, "https://jobs.example.com/postings/JOB-123")
    assert method == "json_ld"
    assert job.title == "Senior Data Engineer"
    assert job.company_name == "Acme Corp"
    assert job.company_website == "https://acme.example.com"
    assert job.job_location == "Austin, TX, US"
    assert job.country == "US"
    assert job.employment_type == "full_time"
    assert job.workplace_type == "remote"
    assert job.minimum_experience_years == 5.0
    assert job.salary_min == 120000.0
    assert job.salary_max == 160000.0
    assert job.salary_currency == "USD"
    assert job.salary_period == "year"
    assert job.external_job_id == "JOB-123"
    assert job.source_job_id == "JOB-123"
    assert job.application_url == "https://jobs.example.com/postings/JOB-123"
    assert job.posted_at is not None and job.posted_at.year == 2026
    assert job.expires_at is not None and job.expires_at.month == 1
    assert "Build reliable data pipelines." in (job.description or "")
    assert job.responsibilities is not None and "Design pipelines" in job.responsibilities
    assert job.requirements is not None and "5+ years with Python" in job.requirements
    assert job.benefits is not None and "Health insurance" in job.benefits
    assert metadata["identifier"] == "JOB-123"


def test_parse_open_graph_fallback_when_no_jobposting() -> None:
    job, method, _ = parse_job_html(OPEN_GRAPH_HTML, "https://careers.example.com/jobs/42")
    assert method == "opengraph"
    assert job.title == "Staff Platform Engineer"
    assert job.company_name == "Example Careers"
    assert job.description == "Own the platform that powers our product."
    assert job.application_url == "https://careers.example.com/jobs/42"
    assert job.salary_min is None
    assert job.workplace_type == "unknown"
    assert job.external_job_id is None


def test_parse_plain_html_without_metadata() -> None:
    html_text = "<html><head><title>Data Analyst</title><meta name='description' content='Analyze data.'></head><body><h1>Data Analyst</h1></body></html>"
    job, method, _ = parse_job_html(html_text, "https://example.org/job")
    assert method == "html"
    assert job.title == "Data Analyst"
    assert job.company_name is None
    assert job.description == "Analyze data."
    assert job.workplace_type == "unknown"


def test_parse_missing_jobposting_metadata_returns_partial_job() -> None:
    job, method, _ = parse_job_html("<html><body><p>Hello</p></body></html>", "https://example.org/job")
    assert method == "html"
    assert job.title is None
    assert job.company_name is None
    assert job.salary_min is None
    assert job.minimum_experience_years is None
    assert job.workplace_type == "unknown"


def test_parse_invalid_html_raises_safe_error() -> None:
    with pytest.raises(HtmlParseError):
        parse_job_html("   ", "https://example.org/job")


def test_adapter_maps_safety_error_to_source_error(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = url_import.UrlImportAdapter()

    def fail(url: str, **kwargs: Any):
        raise UrlSafetyError("blocked_host", "This host is not allowed.")

    monkeypatch.setattr(url_import, "fetch_url_html", fail)
    with pytest.raises(SourceAdapterError) as excinfo:
        adapter.extract(url="http://localhost/job")
    assert excinfo.value.code == "blocked_host"


# --- API workflow ---


def _preview_payload(url: str = "https://jobs.example.com/postings/JOB-123") -> dict[str, str]:
    return {"url": url}


def test_import_preview_returns_extracted_fields_and_does_not_save_job(
    db_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def fake_fetch(url: str, **kwargs: Any) -> tuple[str, str]:
        calls.append(url)
        return url, JSON_LD_HTML

    monkeypatch.setattr(url_import, "fetch_url_html", fake_fetch)
    response = db_client.post("/api/v1/jobs/import/preview", json=_preview_payload())
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "EXTRACTED"
    assert body["extraction_method"] == "json_ld"
    assert body["source_name"] == "URL Import"
    assert body["input_url"] == "https://jobs.example.com/postings/JOB-123"
    assert body["job"]["title"] == "Senior Data Engineer"
    assert body["job"]["company_name"] == "Acme Corp"
    assert body["job"]["salary_min"] == 120000
    assert body["job"]["workplace_type"] == "remote"
    assert "salary_currency" not in body["missing_fields"]
    assert body["duplicates"] == []
    assert body["error_code"] is None
    assert calls == ["https://jobs.example.com/postings/JOB-123"]

    jobs = db_client.get("/api/v1/jobs").json()
    assert jobs["total"] == 0

    imports = db_client.get("/api/v1/jobs/imports").json()
    assert imports["total"] == 1
    assert imports["items"][0]["id"] == body["import_id"]
    assert imports["items"][0]["status"] == "EXTRACTED"

    detail = db_client.get(f"/api/v1/jobs/imports/{body['import_id']}")
    assert detail.status_code == 200
    assert detail.json()["extracted_job"]["title"] == "Senior Data Engineer"


def test_import_failed_preview_returns_safe_error_and_records_attempt(
    db_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(url: str, **kwargs: Any):
        raise UrlSafetyError("blocked_address", "This address is not allowed.")

    monkeypatch.setattr(url_import, "fetch_url_html", fail)
    response = db_client.post(
        "/api/v1/jobs/import/preview", json=_preview_payload("http://127.0.0.1:8000/api/v1/profile")
    )
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "blocked_address"
    assert body["error"]["message"] == "This address is not allowed."

    imports = db_client.get("/api/v1/jobs/imports").json()
    assert imports["total"] == 1
    failed = imports["items"][0]
    assert failed["status"] == "FAILED"
    assert failed["error_code"] == "blocked_address"
    assert failed["imported_job_id"] is None

    confirm = db_client.post(
        "/api/v1/jobs/import/confirm",
        json={
            "import_id": failed["id"],
            "job": {"title": "Manual Fallback", "company_name": "Acme"},
        },
    )
    assert confirm.status_code == 400
    assert confirm.json()["error"]["code"] == "import_not_confirmable"
    assert db_client.get("/api/v1/jobs").json()["total"] == 0


def test_import_preview_blocks_ssrf_through_dns_without_http_client(
    db_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(url_safety.socket, "getaddrinfo", resolver_returning("10.0.0.9"))

    def forbidden_client(*args: Any, **kwargs: Any) -> httpx.Client:
        raise AssertionError("HTTP client must not be created for a private address.")

    monkeypatch.setattr(url_safety, "_default_client", forbidden_client)
    response = db_client.post(
        "/api/v1/jobs/import/preview", json=_preview_payload("https://internal.example.com/job")
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "blocked_address"


@pytest.mark.parametrize(
    "url,expected_code",
    [
        ("ftp://jobs.example.com/job", "unsupported_scheme"),
        ("http://localhost:8000/jobs", "blocked_host"),
        ("http://169.254.169.254/latest/meta-data/", "blocked_address"),
        ("http://[::1]/", "blocked_address"),
    ],
)
def test_import_preview_rejects_unsafe_urls(
    db_client: TestClient, url: str, expected_code: str
) -> None:
    response = db_client.post("/api/v1/jobs/import/preview", json=_preview_payload(url))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == expected_code


def test_import_preview_maps_timeout_and_invalid_content_type(
    db_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def timeout(url: str, **kwargs: Any):
        raise UrlSafetyError("timeout", "The page took too long to respond.")

    monkeypatch.setattr(url_import, "fetch_url_html", timeout)
    response = db_client.post("/api/v1/jobs/import/preview", json=_preview_payload())
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "timeout"

    def bad_type(url: str, **kwargs: Any):
        raise UrlSafetyError("invalid_content_type", "The page is not an HTML document.")

    monkeypatch.setattr(url_import, "fetch_url_html", bad_type)
    response = db_client.post("/api/v1/jobs/import/preview", json=_preview_payload())
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_content_type"


def test_import_preview_fallback_without_jobposting_shows_missing_fields(
    db_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        url_import, "fetch_url_html", lambda url, **kwargs: (url, OPEN_GRAPH_HTML)
    )
    response = db_client.post(
        "/api/v1/jobs/import/preview",
        json=_preview_payload("https://careers.example.com/jobs/42"),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["extraction_method"] == "opengraph"
    for field_name in ("job_location", "salary_min", "salary_max", "posted_at", "workplace_type"):
        assert field_name in body["missing_fields"]
    assert body["notes"]


def test_import_confirm_saves_edited_job_and_links_import(
    db_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        url_import, "fetch_url_html", lambda url, **kwargs: (url, JSON_LD_HTML)
    )
    preview = db_client.post("/api/v1/jobs/import/preview", json=_preview_payload()).json()
    assert db_client.get("/api/v1/jobs").json()["total"] == 0

    job = dict(preview["job"])
    job["title"] = "Senior Data Engineer (Edited)"
    job["job_location"] = "Austin, TX"
    confirm = db_client.post(
        "/api/v1/jobs/import/confirm",
        json={"import_id": preview["import_id"], "job": job},
    )
    assert confirm.status_code == 201
    body = confirm.json()
    assert body["merged"] is False
    saved_job = body["job"]
    assert saved_job["title"] == "Senior Data Engineer (Edited)"
    assert saved_job["source_name"] == "URL Import"
    assert saved_job["source_type"] == "url_import"
    assert saved_job["external_job_id"] == "JOB-123"
    assert saved_job["salary_currency"] == "USD"
    assert body["import_record"]["status"] == "IMPORTED"
    assert body["import_record"]["imported_job_id"] == saved_job["id"]

    listed = db_client.get("/api/v1/jobs").json()
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == saved_job["id"]

    again = db_client.post(
        "/api/v1/jobs/import/confirm",
        json={"import_id": preview["import_id"], "job": job},
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "import_already_confirmed"


def test_import_confirm_blocks_duplicates_and_supports_merge(
    db_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = db_client.post(
        "/api/v1/jobs",
        json={
            "title": "Senior Data Engineer",
            "company_name": "Acme Corp",
            "job_location": "Austin, TX, US",
            "description": "Build reliable data pipelines.",
            "application_url": "https://jobs.example.com/postings/JOB-123",
        },
    )
    assert first.status_code == 201
    existing = first.json()

    monkeypatch.setattr(
        url_import, "fetch_url_html", lambda url, **kwargs: (url, JSON_LD_HTML)
    )
    preview = db_client.post("/api/v1/jobs/import/preview", json=_preview_payload()).json()
    reasons = preview["duplicates"][0]["reasons"]
    assert "same_application_url" in reasons
    assert (
        "same_source_job_id" in reasons
        or "same_content_hash" in reasons
        or "same_company_title_location" in reasons
    )

    duplicate = db_client.post(
        "/api/v1/jobs/import/confirm",
        json={"import_id": preview["import_id"], "job": preview["job"]},
    )
    assert duplicate.status_code == 409
    error_body = duplicate.json()["error"]
    assert error_body["code"] == "duplicate_job"
    assert error_body["details"]["duplicates"][0]["job_id"] == existing["id"]
    assert "same_application_url" in error_body["details"]["duplicates"][0]["reasons"]

    job_data = dict(preview["job"])
    job_data["title"] = "Different Supplied Title"
    job_data["benefits"] = "Health insurance, equity"
    merged = db_client.post(
        "/api/v1/jobs/import/confirm",
        json={
            "import_id": preview["import_id"],
            "job": job_data,
            "merge_into_job_id": existing["id"],
        },
    )
    assert merged.status_code == 201
    merged_body = merged.json()
    assert merged_body["merged"] is True
    assert merged_body["job"]["id"] == existing["id"]
    assert merged_body["job"]["title"] == "Senior Data Engineer"
    assert merged_body["job"]["benefits"] == "Health insurance, equity"
    assert merged_body["job"]["source_name"] == "Manual Entry"
    assert merged_body["import_record"]["status"] == "IMPORTED"
    assert merged_body["import_record"]["imported_job_id"] == existing["id"]
    assert db_client.get("/api/v1/jobs").json()["total"] == 1


def test_import_confirm_allow_duplicate_creates_separate_record(
    db_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = db_client.post(
        "/api/v1/jobs",
        json={
            "title": "Senior Data Engineer",
            "company_name": "Acme Corp",
            "job_location": "Austin, TX, US",
            "description": "Build reliable data pipelines.",
            "benefits": "Health insurance",
            "application_url": "https://other.example.com/job/1",
        },
    )
    assert first.status_code == 201

    html = JSON_LD_HTML.replace(
        "https://jobs.example.com/postings/JOB-123", "https://jobs.example.com/postings/JOB-999"
    ).replace("JOB-123", "JOB-999")
    monkeypatch.setattr(url_import, "fetch_url_html", lambda url, **kwargs: (url, html))
    preview = db_client.post(
        "/api/v1/jobs/import/preview",
        json=_preview_payload("https://jobs.example.com/postings/JOB-999"),
    ).json()
    assert preview["duplicates"]

    blocked = db_client.post(
        "/api/v1/jobs/import/confirm",
        json={"import_id": preview["import_id"], "job": preview["job"]},
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "duplicate_job"

    preview2 = db_client.post(
        "/api/v1/jobs/import/preview",
        json=_preview_payload("https://jobs.example.com/postings/JOB-999"),
    ).json()
    allowed = db_client.post(
        "/api/v1/jobs/import/confirm",
        json={
            "import_id": preview2["import_id"],
            "job": preview2["job"],
            "allow_duplicate": True,
        },
    )
    assert allowed.status_code == 201
    assert allowed.json()["job"]["source_name"] == "URL Import"
    assert db_client.get("/api/v1/jobs").json()["total"] == 2


def test_import_not_found_and_validation(db_client: TestClient) -> None:
    assert db_client.get("/api/v1/jobs/imports/9999").status_code == 404
    assert db_client.get("/api/v1/jobs/imports/9999").json()["error"]["code"] == "import_not_found"
    bad_confirm = db_client.post(
        "/api/v1/jobs/import/confirm",
        json={"import_id": 1, "job": {"title": ""}},
    )
    assert bad_confirm.status_code == 422
    missing_import = db_client.post(
        "/api/v1/jobs/import/confirm",
        json={"import_id": 9999, "job": {"title": "X", "company_name": "Y"}},
    )
    assert missing_import.status_code == 404
    assert missing_import.json()["error"]["code"] == "import_not_found"
    bad_url = db_client.post("/api/v1/jobs/import/preview", json={"url": ""})
    assert bad_url.status_code == 422
