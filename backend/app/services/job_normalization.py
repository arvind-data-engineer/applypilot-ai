"""Deterministic normalization helpers for job data.

These functions clean whitespace, names, URLs, locations, employment type,
workplace type, currency, salary periods, dates and content hashes. They do
not invent missing values.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timezone
from typing import Any
from urllib.parse import urlsplit, urlunsplit

EMPLOYMENT_TYPE_MAP: dict[str, str] = {
    "full-time": "full_time",
    "full time": "full_time",
    "fulltime": "full_time",
    "full_time": "full_time",
    "permanent": "full_time",
    "part-time": "part_time",
    "part time": "part_time",
    "parttime": "part_time",
    "part_time": "part_time",
    "contract": "contract",
    "contractor": "contract",
    "contractual": "contract",
    "internship": "internship",
    "intern": "internship",
    "trainee": "internship",
    "temporary": "temporary",
    "temp": "temporary",
    "freelance": "freelance",
    "freelancer": "freelance",
    "other": "other",
}

WORKPLACE_TYPE_MAP: dict[str, str] = {
    "remote": "remote",
    "work from home": "remote",
    "wfh": "remote",
    "telecommute": "remote",
    "hybrid": "hybrid",
    "hybrid remote": "hybrid",
    "on-site": "onsite",
    "on site": "onsite",
    "onsite": "onsite",
    "in-office": "onsite",
    "in office": "onsite",
    "office": "onsite",
}

SALARY_PERIOD_MAP: dict[str, str] = {
    "year": "year",
    "yearly": "year",
    "annual": "year",
    "annually": "year",
    "per year": "year",
    "month": "month",
    "monthly": "month",
    "per month": "month",
    "week": "week",
    "weekly": "week",
    "per week": "week",
    "day": "day",
    "daily": "day",
    "per day": "day",
    "hour": "hour",
    "hourly": "hour",
    "per hour": "hour",
}

CURRENCY_SYMBOLS: dict[str, str] = {
    "$": "USD",
    "us$": "USD",
    "€": "EUR",
    "£": "GBP",
    "₹": "INR",
    "¥": "JPY",
    "cad$": "CAD",
    "aud$": "AUD",
}

CURRENCY_WORD_MAP: dict[str, str] = {
    "dollar": "USD",
    "dollars": "USD",
    "euro": "EUR",
    "euros": "EUR",
    "pound": "GBP",
    "pounds": "GBP",
    "rupee": "INR",
    "rupees": "INR",
}

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_whitespace(value: Any) -> str | None:
    """Collapse all whitespace to single spaces. Empty text becomes None."""
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    cleaned = _WHITESPACE_RE.sub(" ", value).strip()
    return cleaned or None


def normalize_multiline(value: Any) -> str | None:
    """Keep line breaks and meaningful content, clean trailing spaces only."""
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    text = value.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    lines = [line.rstrip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip() or None


def normalize_company_name(value: Any) -> str | None:
    return normalize_whitespace(value)


def normalize_title(value: Any) -> str | None:
    return normalize_whitespace(value)


def normalize_key(value: str | None) -> str:
    """Stable lowercase comparison key for names and titles."""
    if not value:
        return ""
    text = value.casefold()
    text = re.sub(r"[^\w\s]", " ", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


def normalize_location(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        parts = [normalize_location(item) for item in value]
        joined = ", ".join(part for part in parts if part)
        return joined or None
    cleaned = normalize_whitespace(value)
    if not cleaned:
        return None
    cleaned = re.sub(r"\s*,\s*", ", ", cleaned)
    cleaned = re.sub(r"(?:,\s*){2,}", ", ", cleaned)
    return cleaned.strip(", ") or None


def normalize_employment_type(value: Any) -> str | None:
    cleaned = normalize_whitespace(value)
    if not cleaned:
        return None
    key = cleaned.casefold()
    if key in EMPLOYMENT_TYPE_MAP:
        return EMPLOYMENT_TYPE_MAP[key]
    # Handle combined values like "Full-time / Contract" by the first known type.
    for separator in ("/", ",", "|", ";"):
        if separator in key:
            first = key.split(separator, 1)[0].strip()
            if first in EMPLOYMENT_TYPE_MAP:
                return EMPLOYMENT_TYPE_MAP[first]
    return "other"


def normalize_workplace_type(value: Any) -> str:
    cleaned = normalize_whitespace(value)
    if not cleaned:
        return "unknown"
    key = cleaned.casefold()
    if key in WORKPLACE_TYPE_MAP:
        return WORKPLACE_TYPE_MAP[key]
    for token, canonical in (
        ("remote", "remote"),
        ("hybrid", "hybrid"),
        ("onsite", "onsite"),
        ("on-site", "onsite"),
        ("on site", "onsite"),
        ("in office", "onsite"),
    ):
        if token in key:
            return canonical
    return "unknown"


def normalize_currency(value: Any) -> str | None:
    if value is None:
        return None
    cleaned = normalize_whitespace(value)
    if not cleaned:
        return None
    lowered = cleaned.casefold()
    if lowered in CURRENCY_SYMBOLS:
        return CURRENCY_SYMBOLS[lowered]
    if lowered in CURRENCY_WORD_MAP:
        return CURRENCY_WORD_MAP[lowered]
    letters = cleaned.upper()
    if re.fullmatch(r"[A-Z]{3}", letters):
        return letters
    return None


def normalize_salary_period(value: Any) -> str | None:
    cleaned = normalize_whitespace(value)
    if not cleaned:
        return None
    key = cleaned.casefold()
    if key in SALARY_PERIOD_MAP:
        return SALARY_PERIOD_MAP[key]
    if key in {"year", "month", "week", "day", "hour"}:
        return key
    return None


def normalize_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace(",", "").replace(" ", "").strip()
        if not cleaned:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def normalize_datetime(value: Any) -> datetime | None:
    """Normalize date or datetime values to timezone-aware UTC datetimes."""
    if value is None:
        return None
    parsed: datetime | None = None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d %b %Y", "%b %d, %Y"):
                try:
                    parsed = datetime.strptime(text, fmt)
                    break
                except ValueError:
                    continue
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def normalize_url(value: Any) -> str | None:
    """Normalize an HTTP(S) URL for storage and comparison.

    Adds https:// when the scheme is missing. Returns None for invalid or
    non-HTTP(S) URLs. Original source URLs are stored separately where needed.
    """
    cleaned = normalize_whitespace(value)
    if not cleaned or any(char.isspace() for char in cleaned):
        return None
    if "://" not in cleaned:
        cleaned = f"https://{cleaned}"
    try:
        parts = urlsplit(cleaned)
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"} or not parts.hostname:
        return None
    if parts.username or parts.password:
        return None
    try:
        port = parts.port
    except ValueError:
        return None
    host = parts.hostname.lower().rstrip(".")
    if ":" in host:
        host = f"[{host}]"
    if port is None or (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        netloc = host
    else:
        netloc = f"{host}:{port}"
    path = parts.path.rstrip("/") or ""
    if parts.path == "/":
        path = ""
    return urlunsplit((scheme, netloc, path, parts.query, ""))


def application_url_key(value: str | None) -> str | None:
    normalized = normalize_url(value)
    if normalized is None:
        return None
    return normalized.casefold()


def compute_content_hash(
    *,
    title: str | None,
    company_name: str | None,
    job_location: str | None,
    description: str | None,
    requirements: str | None = None,
) -> str:
    """Hash the core normalized content used for duplicate detection."""
    description_text = normalize_multiline(description) or ""
    description_key = _WHITESPACE_RE.sub(" ", description_text.casefold()).strip()
    parts = [
        normalize_key(title),
        normalize_key(company_name),
        normalize_key(job_location),
        description_key[:6000],
        (_WHITESPACE_RE.sub(" ", (requirements or "").casefold()).strip())[:2000],
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
