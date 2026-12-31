"""URL import adapter: safe HTML fetch and structured job data extraction.

Supports JSON-LD JobPosting, Open Graph metadata, standard HTML metadata and
conservative section splitting. It never executes scripts, never follows links
found in the page and never bypasses login, paywall or anti-bot controls.
"""

from __future__ import annotations

import json
import re
from typing import Any

from lxml import html as lxml_html

from app.integrations.job_sources.base import (
    JobSourceAdapter,
    NormalizedJob,
    SourceAdapterError,
    SourceExtractionResult,
)
from app.integrations.job_sources.manual import compute_missing_fields
from app.services.job_normalization import (
    normalize_company_name,
    normalize_currency,
    normalize_datetime,
    normalize_employment_type,
    normalize_location,
    normalize_multiline,
    normalize_number,
    normalize_salary_period,
    normalize_title,
    normalize_url,
    normalize_whitespace,
    normalize_workplace_type,
)
from app.services.url_safety import UrlSafetyError, fetch_url_html, validate_public_url

EXTRACTED = "EXTRACTED"
FAILED = "FAILED"

_SECTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "requirements": re.compile(r"^(?:requirements|required skills|what you need|must have)\b", re.I),
    "responsibilities": re.compile(
        r"^(?:responsibilities|what you(?:'| wi)ll do|key responsibilities|duties|the role)\b", re.I
    ),
    "qualifications": re.compile(
        r"^(?:qualifications|preferred qualifications|nice to have|desired skills|education)\b", re.I
    ),
    "benefits": re.compile(r"^(?:benefits|perks|what we offer|why join)\b", re.I),
}

_HEADING_LINE_RE = re.compile(
    r"^(?:[A-Z][A-Za-z /&'-]{2,60}):?$",
)


class HtmlParseError(Exception):
    """Safe HTML parsing failure."""


def _strip_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        parts = [_strip_text(item) for item in value]
        return "\n".join(part for part in parts if part) or None
    text = str(value)
    if "<" in text and ">" in text:
        # Keep block boundaries as line breaks before converting HTML to text.
        prepared = re.sub(r"<\s*br\s*/?\s*>", "\n", text, flags=re.I)
        prepared = re.sub(
            r"<\s*/?\s*(?:p|div|li|h[1-6]|ul|ol|tr|section|article)\b[^>]*>",
            "\n",
            prepared,
            flags=re.I,
        )
        try:
            fragment = lxml_html.fragment_fromstring(prepared, create_parent="div")
            text = fragment.text_content()
        except Exception:  # noqa: BLE001 - treat as plain text
            text = re.sub(r"<[^>]+>", " ", prepared)
    return normalize_multiline(text)


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _find_job_postings(node: Any, found: list[dict[str, Any]]) -> None:
    if isinstance(node, list):
        for item in node:
            _find_job_postings(item, found)
        return
    if not isinstance(node, dict):
        return
    node_type = node.get("@type")
    types = [str(item).casefold() for item in _as_list(node_type)]
    if "jobposting" in types:
        found.append(node)
    graph = node.get("@graph")
    if graph is not None:
        _find_job_postings(graph, found)


def _extract_json_ld_job(html_text: str) -> dict[str, Any] | None:
    try:
        document = lxml_html.fromstring(html_text, parser=lxml_html.HTMLParser(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    found: list[dict[str, Any]] = []
    for script in document.xpath("//script"):
        script_type = (script.get("type") or "").split(";", 1)[0].strip().casefold()
        if script_type != "application/ld+json":
            continue
        raw = script.text_content().strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            continue
        _find_job_postings(data, found)
    return found[0] if found else None


def _parse_address(address: Any) -> tuple[str | None, str | None]:
    """Return (location string, country) from a schema.org address value."""
    if address is None:
        return None, None
    if isinstance(address, str):
        return normalize_location(address), None
    if not isinstance(address, dict):
        return None, None
    country_raw = address.get("addressCountry")
    country: str | None = None
    if isinstance(country_raw, dict):
        country = normalize_whitespace(country_raw.get("name"))
    else:
        country = normalize_whitespace(country_raw)
    parts = [
        normalize_whitespace(address.get("addressLocality")),
        normalize_whitespace(address.get("addressRegion")),
        country,
    ]
    location = ", ".join(part for part in parts if part) or None
    return normalize_location(location), country


def _extract_location(job_data: dict[str, Any]) -> tuple[str | None, str | None]:
    locations = _as_list(job_data.get("jobLocation"))
    strings: list[str] = []
    country: str | None = None
    for location in locations:
        if isinstance(location, dict):
            address = location.get("address")
            location_text, location_country = _parse_address(address)
            if location_text is None:
                location_text = normalize_location(location.get("name"))
            if location_text:
                strings.append(location_text)
            country = country or location_country
        else:
            text = normalize_location(location)
            if text:
                strings.append(text)
    if not country:
        _, country = _parse_address(job_data.get("applicantLocationRequirements"))
    return normalize_location(strings) if strings else None, country


def _extract_employment_type(value: Any) -> str | None:
    for item in _as_list(value):
        normalized = normalize_employment_type(item)
        if normalized and normalized != "other":
            return normalized
    return normalize_employment_type(value) if value else None


def _extract_workplace_type(job_data: dict[str, Any], description: str | None) -> str:
    candidate = job_data.get("jobLocationType") or job_data.get("workplaceType")
    if candidate:
        normalized = normalize_workplace_type(candidate)
        if normalized != "unknown":
            return normalized
    if description:
        lower = description.casefold()
        words = re.findall(r"[a-z-]+", lower)
        found: set[str] = set()
        for word in words:
            normalized = normalize_workplace_type(word)
            if normalized != "unknown":
                found.add(normalized)
        if found == {"remote"}:
            return "remote"
        if "hybrid" in found:
            return "hybrid"
    return "unknown"


def _parse_experience(job_data: dict[str, Any]) -> tuple[float | None, float | None, str | None]:
    minimum: float | None = None
    maximum: float | None = None
    experience_level: str | None = None
    raw = job_data.get("experienceRequirements")
    if raw is not None:
        if isinstance(raw, dict):
            months = normalize_number(raw.get("monthsOfExperience"))
            if months is not None and months >= 0:
                minimum = round(months / 12, 2)
        text = _strip_text(raw if isinstance(raw, str) else raw.get("description") if isinstance(raw, dict) else None)
        if text:
            match = re.search(r"(\d+(?:\.\d+)?)\s*(?:\+|-|–|to)?\s*(\d+(?:\.\d+)?)?\+?\s*years?", text, re.I)
            if match:
                minimum = minimum if minimum is not None else float(match.group(1))
                if match.group(2):
                    maximum = float(match.group(2))
            elif "entry" in text.casefold():
                experience_level = "entry"
            elif "senior" in text.casefold():
                experience_level = "senior"
    if job_data.get("experienceLevel"):
        experience_level = (
            normalize_whitespace(job_data.get("experienceLevel")) or experience_level
        )
    if minimum is not None and maximum is not None and maximum < minimum:
        minimum, maximum = maximum, minimum
    return minimum, maximum, experience_level


def _extract_salary(job_data: dict[str, Any]) -> tuple[float | None, float | None, str | None, str | None]:
    raw = job_data.get("baseSalary") or job_data.get("estimatedSalary")
    if raw is None:
        return None, None, None, None
    if isinstance(raw, (int, float)):
        return normalize_number(raw), None, None, None
    if not isinstance(raw, dict):
        return None, None, None, None
    currency = normalize_currency(raw.get("currency"))
    unit = raw.get("unitText")
    value = raw.get("value")
    minimum: float | None = None
    maximum: float | None = None
    if isinstance(value, dict):
        currency = currency or normalize_currency(value.get("currency"))
        minimum = normalize_number(value.get("minValue"))
        maximum = normalize_number(value.get("maxValue"))
        single = normalize_number(value.get("value"))
        if single is not None:
            if minimum is None and maximum is None:
                minimum = maximum = single
            elif minimum is None:
                minimum = single
            elif maximum is None:
                maximum = single
        unit = value.get("unitText") or unit
    else:
        single = normalize_number(value)
        if single is not None:
            minimum = maximum = single
    if minimum is not None and minimum < 0:
        minimum = None
    if maximum is not None and maximum < 0:
        maximum = None
    if minimum is not None and maximum is not None and maximum < minimum:
        minimum, maximum = maximum, minimum
    return minimum, maximum, currency, normalize_salary_period(unit)


def _identifier_value(raw: Any) -> str | None:
    if raw is None:
        return None
    if isinstance(raw, dict):
        return normalize_whitespace(raw.get("value") or raw.get("@id"))
    if isinstance(raw, list):
        for item in raw:
            value = _identifier_value(item)
            if value:
                return value
        return None
    return normalize_whitespace(raw)


def _split_description_sections(
    description: str | None,
) -> dict[str, str | None]:
    sections: dict[str, list[str]] = {
        "requirements": [],
        "responsibilities": [],
        "qualifications": [],
        "benefits": [],
    }
    if not description:
        return {key: None for key in sections}
    current: str | None = None
    for raw_line in description.split("\n"):
        line = raw_line.strip()
        if not line:
            if current:
                sections[current].append("")
            continue
        heading = line.rstrip(":").strip()
        matched: str | None = None
        if len(heading) <= 80 and not line.startswith(("-", "*", "•")):
            for key, pattern in _SECTION_PATTERNS.items():
                if pattern.match(heading):
                    matched = key
                    break
        if matched:
            current = matched
            continue
        if current and not line.startswith(("-", "*", "•")) and (
            line.endswith(":") or (heading.isupper() and len(heading) <= 80)
        ):
            # A new unknown section heading ends the current section.
            if not any(pattern.match(heading) for pattern in _SECTION_PATTERNS.values()):
                current = None
                continue
        if current:
            sections[current].append(line)
    result: dict[str, str | None] = {}
    for key, lines in sections.items():
        text = normalize_multiline("\n".join(lines))
        result[key] = text
    return result


def _meta_content(document: Any, *, property_name: str | None = None, name: str | None = None) -> str | None:
    if property_name:
        values = document.xpath(
            f"//meta[@property='{property_name}']/@content | //meta[@name='{property_name}']/@content"
        )
    elif name:
        values = document.xpath(f"//meta[@name='{name}']/@content")
    else:
        return None
    for value in values:
        cleaned = normalize_whitespace(value)
        if cleaned:
            return cleaned
    return None


def _extract_open_graph_or_html(html_text: str) -> tuple[dict[str, Any], str]:
    try:
        document = lxml_html.fromstring(html_text, parser=lxml_html.HTMLParser(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise HtmlParseError("The page HTML could not be parsed.") from exc
    if document is None:
        raise HtmlParseError("The page HTML could not be parsed.")

    data: dict[str, Any] = {}
    og_title = _meta_content(document, property_name="og:title")
    og_description = _meta_content(document, property_name="og:description")
    og_site_name = _meta_content(document, property_name="og:site_name")
    og_url = _meta_content(document, property_name="og:url")
    page_title = normalize_whitespace(document.findtext(".//title"))
    meta_description = _meta_content(document, name="description")

    title = og_title or page_title
    if title and not og_title and "|" in title:
        title = normalize_whitespace(title.split("|", 1)[0])
    data["title"] = title
    data["company_name"] = og_site_name
    description = og_description or meta_description
    data["description"] = normalize_multiline(description)
    data["application_url"] = og_url if og_url and normalize_url(og_url) else None

    body = document.find("body")
    body_text = normalize_multiline(body.text_content() if body is not None else "")
    if body_text and (not data["description"] or len(body_text) > len(data["description"] or "")):
        low, high = len(body_text), len(body_text)
        # Prefer the longer body text only when metadata is absent.
        if not data["description"]:
            data["description"] = body_text
    items = document.xpath("//h1|//h2|//h3")
    data["_headings"] = [normalize_whitespace(item.text_content()) for item in items if normalize_whitespace(item.text_content())]
    method = "opengraph" if (og_title or og_description or og_site_name) else "html"
    return data, method


def parse_job_html(html_text: str, url: str) -> tuple[NormalizedJob, str, dict[str, Any]]:
    """Parse job data from HTML. Prefer JSON-LD JobPosting when present."""
    if not isinstance(html_text, str) or not html_text.strip():
        raise HtmlParseError("The page HTML is empty.")

    json_ld = _extract_json_ld_job(html_text)
    metadata: dict[str, Any] = {}
    method = "html"
    raw: dict[str, Any] = {}

    if json_ld is not None:
        method = "json_ld"
        raw = json_ld
    else:
        try:
            raw, method = _extract_open_graph_or_html(html_text)
        except HtmlParseError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise HtmlParseError("The page HTML could not be parsed.") from exc

    description = _strip_text(raw.get("description")) if json_ld is not None else raw.get("description")
    sections = _split_description_sections(description)

    requirements = _strip_text(raw.get("requirements")) or sections["requirements"]
    responsibilities = _strip_text(raw.get("responsibilities")) or sections["responsibilities"]
    qualifications = (
        _strip_text(raw.get("qualifications"))
        or _strip_text(raw.get("educationRequirements"))
        or sections["qualifications"]
    )
    benefits = (
        _strip_text(raw.get("benefits"))
        or _strip_text(raw.get("jobBenefits"))
        or sections["benefits"]
    )

    if json_ld is not None:
        organization = raw.get("hiringOrganization")
        if isinstance(organization, list):
            organization = organization[0] if organization else None
        company_name = None
        company_website = None
        if isinstance(organization, dict):
            company_name = normalize_company_name(organization.get("name"))
            company_website = normalize_url(organization.get("url") or organization.get("sameAs"))
        elif isinstance(organization, str):
            company_name = normalize_company_name(organization)
        job_location, country = _extract_location(raw)
        minimum, maximum, experience_level = _parse_experience(raw)
        salary_min, salary_max, currency, period = _extract_salary(raw)
        workplace = _extract_workplace_type(raw, description)
        application_url = normalize_url(raw.get("url")) or normalize_url(url)
        external_id = _identifier_value(raw.get("identifier")) or normalize_whitespace(raw.get("@id"))
        title = normalize_title(raw.get("title"))
        posted_at = normalize_datetime(raw.get("datePosted"))
        expires_at = normalize_datetime(raw.get("validThrough"))
        metadata = {
            "identifier": external_id,
            "source_url": normalize_url(raw.get("url")),
            "hiring_organization": company_name,
        }
    else:
        title = normalize_title(raw.get("title"))
        company_name = normalize_company_name(raw.get("company_name"))
        company_website = None
        job_location = None
        country = None
        minimum = maximum = None
        experience_level = None
        salary_min = salary_max = currency = period = None
        description_text = description or ""
        workplace = _extract_workplace_type({}, description_text)
        application_url = normalize_url(raw.get("application_url")) or normalize_url(url)
        external_id = None
        posted_at = None
        expires_at = None
        notes = raw.get("_headings") or []
        metadata = {"headings": notes[:10]}

    job = NormalizedJob(
        title=title,
        company_name=company_name,
        company_website=company_website,
        company_location=None,
        job_location=job_location,
        country=country,
        employment_type=_extract_employment_type(raw.get("employmentType")),
        workplace_type=workplace,
        experience_level=experience_level,
        minimum_experience_years=minimum,
        maximum_experience_years=maximum,
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=currency,
        salary_period=period,
        description=description,
        requirements=requirements,
        responsibilities=responsibilities,
        qualifications=qualifications,
        benefits=benefits,
        application_url=application_url,
        source_job_id=external_id,
        external_job_id=external_id,
        posted_at=posted_at,
        expires_at=expires_at,
    )
    return job, method, metadata


class UrlImportAdapter(JobSourceAdapter):
    """Import a job posting from a user-provided public HTTP(S) URL."""

    source_type = "url_import"
    source_name = "URL Import"

    def extract(
        self, *, url: str | None = None, payload: Any | None = None
    ) -> SourceExtractionResult:
        if not url or not url.strip():
            raise SourceAdapterError("invalid_url", "Enter a job posting URL.")
        try:
            final_url, html_text = fetch_url_html(url)
            job, method, metadata = parse_job_html(html_text, final_url)
        except UrlSafetyError as exc:
            raise SourceAdapterError(exc.code, exc.message) from exc
        except HtmlParseError as exc:
            raise SourceAdapterError("invalid_html", str(exc)) from exc
        notes: list[str] = []
        if method != "json_ld":
            notes.append(
                "No structured JobPosting data was found. Review and complete the fields below."
            )
        if final_url != url.strip():
            notes.append("The page redirected to a different address.")
            metadata["final_url"] = final_url
        metadata["original_url"] = url.strip()
        return SourceExtractionResult(
            source_type=self.source_type,
            source_name=self.source_name,
            extraction_method=method,
            job=job,
            missing_fields=compute_missing_fields(job),
            notes=notes,
            input_url=url.strip(),
            original_metadata=metadata,
        )


__all__ = [
    "EXTRACTED",
    "FAILED",
    "HtmlParseError",
    "UrlImportAdapter",
    "parse_job_html",
    "validate_public_url",
]
