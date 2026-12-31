"""Deterministic resume text extraction and conservative suggestion parsing.

No AI calls are made. Text extraction uses PyMuPDF for PDF files and
python-docx for DOCX files. Suggestions are unverified until the user
confirms them.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from datetime import date

import pymupdf
from docx import Document


class ExtractionError(Exception):
    """Safe extraction failure. The message never contains file contents."""


@dataclass(frozen=True)
class ParsedSuggestion:
    item_type: str
    field_name: str | None
    label: str
    suggested_value: dict[str, object]
    evidence: str | None


# --- Text extraction ---


def _normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    lines = [line.rstrip() for line in text.split("\n")]
    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def _extract_pdf_text(content: bytes) -> str:
    document = None
    try:
        document = pymupdf.open(stream=content, filetype="pdf")
        if document.needs_pass:
            raise ExtractionError("The PDF is encrypted and cannot be read.")
        if document.page_count == 0:
            return ""
        pages = [(page.get_text("text") or "").strip() for page in document]
        return _normalize_text("\n\n".join(page for page in pages if page))
    except ExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001 - convert parser failures to safe errors
        raise ExtractionError("The PDF file could not be read.") from exc
    finally:
        if document is not None:
            try:
                document.close()
            except Exception:  # noqa: BLE001
                pass


def _extract_docx_text(content: bytes) -> str:
    try:
        document = Document(io.BytesIO(content))
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError("The DOCX file could not be read.") from exc

    parts: list[str] = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            row_text = " | ".join(cell for cell in cells if cell)
            if row_text:
                parts.append(row_text)
    return _normalize_text("\n".join(parts))


def extract_text(file_type: str, content: bytes) -> str:
    """Extract readable text from a PDF or DOCX document."""
    if file_type == "pdf":
        return _extract_pdf_text(content)
    if file_type == "docx":
        return _extract_docx_text(content)
    raise ExtractionError("Unsupported resume file type.")


# --- Suggestion parsing ---

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
LINKEDIN_RE = re.compile(
    r"(?:https?://)?(?:[a-z]{2,3}\.)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_%\-/]+",
    re.IGNORECASE,
)
GITHUB_RE = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_.\-]+/?",
    re.IGNORECASE,
)
PHONE_RE = re.compile(
    r"(?<![\w])(?:\+?\d{1,3}[\s.\-]?)?(?:\(?\d{2,4}\)?[\s.\-]?){2,4}\d{2,4}(?![\w])"
)
YEAR_RANGE_RE = re.compile(r"\b(19|20)\d{2}\s*[-–—]\s*(?:(?:19|20)\d{2}|present)\b", re.IGNORECASE)
NAME_RE = re.compile(
    r"^(?:[A-Z]\.|[A-Z][A-Za-z'’\-]+)(?:\s+(?:[A-Z]\.|[A-Z][A-Za-z'’\-]+)){1,4}$"
)

SKILL_HEADINGS = {
    "skills",
    "technical skills",
    "core skills",
    "key skills",
    "technologies",
    "technical proficiencies",
    "core competencies",
    "skills and tools",
    "tools and technologies",
    "tools and technologies",
}
EXPERIENCE_HEADINGS = {
    "experience",
    "work experience",
    "professional experience",
    "employment",
    "employment history",
    "work history",
    "professional background",
}
EDUCATION_HEADINGS = {
    "education",
    "academic background",
    "academic qualifications",
    "education and training",
    "academics",
}
OTHER_HEADINGS = {
    "summary",
    "professional summary",
    "profile",
    "about",
    "about me",
    "projects",
    "certifications",
    "certificates",
    "achievements",
    "awards",
    "publications",
    "languages",
    "interests",
    "references",
    "contact",
    "contact information",
    "personal details",
    "objective",
    "volunteer experience",
    "additional information",
    "hobbies",
}

MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

DATE_TOKEN = (
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s*\d{4}"
    r"|\d{1,2}/\d{4}"
    r"|\d{4}"
)
DATE_RANGE_RE = re.compile(
    rf"(?P<start>{DATE_TOKEN})\s*(?:–|—|-|to)\s*(?P<end>{DATE_TOKEN}|Present|Current|Now)",
    re.IGNORECASE,
)

SKILL_CATEGORY_MAP: dict[str, str] = {
    # programming languages
    "python": "programming_languages",
    "java": "programming_languages",
    "javascript": "programming_languages",
    "typescript": "programming_languages",
    "c++": "programming_languages",
    "c#": "programming_languages",
    "go": "programming_languages",
    "rust": "programming_languages",
    "scala": "programming_languages",
    "r": "programming_languages",
    "sql": "databases",
    "bash": "tools",
    "powershell": "tools",
    # databases
    "postgresql": "databases",
    "postgres": "databases",
    "mysql": "databases",
    "mongodb": "databases",
    "sqlite": "databases",
    "oracle": "databases",
    "sql server": "databases",
    "redis": "databases",
    "snowflake": "databases",
    "bigquery": "databases",
    # cloud
    "aws": "cloud_platforms",
    "azure": "cloud_platforms",
    "gcp": "cloud_platforms",
    "google cloud": "cloud_platforms",
    "docker": "tools",
    "kubernetes": "tools",
    "terraform": "tools",
    # data engineering
    "apache spark": "data_engineering",
    "spark": "data_engineering",
    "airflow": "data_engineering",
    "apache airflow": "data_engineering",
    "kafka": "data_engineering",
    "apache kafka": "data_engineering",
    "dbt": "data_engineering",
    "etl": "data_engineering",
    "data pipelines": "data_engineering",
    "hadoop": "data_engineering",
    "databricks": "data_engineering",
    # data analytics
    "pandas": "data_analytics",
    "numpy": "data_analytics",
    "power bi": "data_analytics",
    "tableau": "data_analytics",
    "excel": "data_analytics",
    "looker": "data_analytics",
    "data analysis": "data_analytics",
    "statistics": "data_analytics",
    # frameworks
    "react": "frameworks",
    "next.js": "frameworks",
    "node.js": "frameworks",
    "fastapi": "frameworks",
    "django": "frameworks",
    "flask": "frameworks",
    "spring boot": "frameworks",
    "tailwind css": "frameworks",
    # tools
    "git": "tools",
    "github": "tools",
    "gitlab": "tools",
    "linux": "tools",
    "jira": "tools",
    "jenkins": "tools",
    # soft skills
    "communication": "soft_skills",
    "leadership": "soft_skills",
    "teamwork": "soft_skills",
    "problem solving": "soft_skills",
    "project management": "soft_skills",
    "time management": "soft_skills",
}

COMMON_SKILLS = [
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "AWS",
    "Azure",
    "Docker",
    "Kubernetes",
    "Terraform",
    "Apache Spark",
    "Airflow",
    "Kafka",
    "dbt",
    "Databricks",
    "Pandas",
    "NumPy",
    "Power BI",
    "Tableau",
    "Excel",
    "React",
    "Next.js",
    "Node.js",
    "FastAPI",
    "Django",
    "Git",
    "Linux",
    "Jira",
    "Communication",
    "Leadership",
    "Teamwork",
    "Problem Solving",
    "Project Management",
]

DEGREE_RE = re.compile(
    r"\b(?:bachelor(?:'s)?|master(?:'s)?|b\.?\s?tech|m\.?\s?tech|b\.?\s?e\b|m\.?\s?e\b|"
    r"b\.?\s?sc|m\.?\s?sc|b\.?\s?com|m\.?\s?com|bca|mca|mba|ph\.?\s?d|doctorate|"
    r"diploma|associate(?:'s)?|high school|secondary|b\.?\s?a\b|m\.?\s?a\b)\b",
    re.IGNORECASE,
)
INSTITUTION_RE = re.compile(
    r"\b(?:university|college|institute|school|academy|polytechnic)\b", re.IGNORECASE
)
COMPANY_RE = re.compile(
    r"\b(?:inc|llc|ltd|limited|corp|corporation|company|co\.|technologies|technology|"
    r"solutions|systems|services|consulting|labs?|group|holdings|bank|analytics|software|"
    r"hospital|partners|ventures)\b",
    re.IGNORECASE,
)
EDU_YEAR_RANGE_RE = re.compile(
    r"(?P<start>(?:19|20)\d{2})\s*(?:–|—|-|to)\s*(?P<end>(?:19|20)\d{2}|Present|Current)",
    re.IGNORECASE,
)
SINGLE_YEAR_RE = re.compile(r"\b(?P<year>(?:19|20)\d{2})\b")


def _parse_month_year(token: str) -> date:
    token = token.strip()
    month_match = re.match(r"([A-Za-z]+)\.?\s*(\d{4})", token)
    if month_match:
        month = MONTHS.get(month_match.group(1).lower()[:3])
        year = int(month_match.group(2))
        return date(year, month or 1, 1)
    slash_match = re.match(r"(\d{1,2})/(\d{4})", token)
    if slash_match:
        month = max(1, min(12, int(slash_match.group(1))))
        return date(int(slash_match.group(2)), month, 1)
    return date(int(token), 1, 1)


def _section_key(line: str) -> str | None:
    candidate = line.strip().strip(":").strip()
    if not candidate or len(candidate) > 45:
        return None
    candidate = re.sub(r"\s+", " ", candidate).casefold()
    if candidate in SKILL_HEADINGS:
        return "skills"
    if candidate in EXPERIENCE_HEADINGS:
        return "experience"
    if candidate in EDUCATION_HEADINGS:
        return "education"
    if candidate in OTHER_HEADINGS:
        return "other"
    return None


def _split_sections(lines: list[str]) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"skills": [], "experience": [], "education": []}
    current: str | None = None
    for line in lines:
        stripped = line.strip()
        key = _section_key(stripped)
        inline_rest = ""
        if key is None and ":" in stripped:
            head, rest = stripped.split(":", 1)
            key = _section_key(head)
            inline_rest = rest.strip()
        if key is not None:
            current = key if key in sections else None
            if current is not None and inline_rest:
                sections[current].append(inline_rest)
            continue
        if current is not None and stripped:
            sections[current].append(stripped)
    return sections


def _skill_category(name: str) -> str:
    return SKILL_CATEGORY_MAP.get(name.strip().casefold(), "other")


def _clean_skill_token(token: str) -> str:
    token = token.strip().strip("•▪◦●*-–—| \t")
    token = re.sub(r"^\d+[.)]\s*", "", token)
    token = re.sub(r"\s{2,}", " ", token).strip(" ,;")
    return token


def _extract_skills(lines: list[str], sections: dict[str, list[str]]) -> list[ParsedSuggestion]:
    suggestions: list[ParsedSuggestion] = []
    seen: set[str] = set()

    def add_skill(name: str, evidence: str) -> None:
        name = _clean_skill_token(name)
        if not name or len(name) > 60 or len(name.split()) > 8:
            return
        if any(char in name for char in "@:/\\"):
            return
        key = name.casefold()
        if key in seen:
            return
        seen.add(key)
        suggestions.append(
            ParsedSuggestion(
                item_type="skill",
                field_name="skill",
                label=f"Skill: {name}",
                suggested_value={"name": name, "category": _skill_category(name)},
                evidence=evidence[:400],
            )
        )

    for line in sections["skills"]:
        if len(suggestions) >= 60:
            break
        raw = line.strip().lstrip("•▪◦●*-–— \t")
        if ":" in raw and len(raw.split(":", 1)[0]) <= 30:
            heading_part, rest = raw.split(":", 1)
            if not re.search(r"[,;|]", heading_part):
                raw = rest
        pieces = re.split(r"[,;|•·]", raw)
        if len(pieces) == 1:
            pieces = re.split(r"\s{2,}", raw)
        for piece in pieces:
            add_skill(piece, f"Skills section: {line[:300]}")

    if not suggestions:
        for skill in COMMON_SKILLS:
            if len(suggestions) >= 60:
                break
            pattern = re.compile(rf"(?<![\w.]){re.escape(skill)}(?![\w])", re.IGNORECASE)
            for line in lines:
                if pattern.search(line):
                    add_skill(skill, f"Text mentions skill: {line[:300]}")
                    break

    return suggestions


def _extract_experience(lines: list[str], sections: dict[str, list[str]]) -> list[ParsedSuggestion]:
    suggestions: list[ParsedSuggestion] = []
    section_lines = sections["experience"]
    if not section_lines:
        return suggestions

    consumed: set[int] = set()
    for index, line in enumerate(section_lines):
        if len(suggestions) >= 10:
            break
        match = DATE_RANGE_RE.search(line)
        if match is None:
            continue

        try:
            start_date = _parse_month_year(match.group("start"))
        except (ValueError, KeyError):
            continue
        end_token = match.group("end").strip()
        is_current = end_token.casefold() in {"present", "current", "now"}
        end_date: date | None = None
        if not is_current:
            try:
                end_date = _parse_month_year(end_token)
            except (ValueError, KeyError):
                continue

        prefix = line[: match.start()].strip(" -–—|,•*")
        text_lines: list[str] = []
        if prefix:
            text_lines.append(prefix)
        for back in (index - 1, index - 2):
            if back < 0 or back in consumed:
                continue
            candidate = section_lines[back].strip()
            if not candidate or DATE_RANGE_RE.search(candidate):
                continue
            text_lines.append(candidate)
        if not text_lines:
            continue

        title = ""
        company = ""
        primary = text_lines[0]
        split_match = re.split(r"\s+(?:at|@|\||-|–|—)\s+", primary, maxsplit=1)
        if len(split_match) == 2 and all(part.strip() for part in split_match):
            title, company = split_match[0].strip(), split_match[1].strip()
        elif len(text_lines) >= 2:
            earlier = text_lines[1]
            closest = primary
            earlier_is_company = bool(COMPANY_RE.search(earlier))
            closest_is_company = bool(COMPANY_RE.search(closest))
            if closest_is_company and not earlier_is_company:
                title, company = earlier, closest
            elif earlier_is_company and not closest_is_company:
                title, company = closest, earlier
            else:
                title, company = earlier, closest
        else:
            continue

        title = title.strip(" -–—|,•*")[:200]
        company = company.strip(" -–—|,•*")[:200]
        if not title or not company:
            continue
        if len(title.split()) > 12 or len(company.split()) > 12:
            continue
        if _section_key(title) or _section_key(company):
            continue

        evidence_lines = [*text_lines, line]
        suggestions.append(
            ParsedSuggestion(
                item_type="experience",
                field_name="experience",
                label=f"Experience: {title} at {company}",
                suggested_value={
                    "company_name": company,
                    "job_title": title,
                    "employment_type": None,
                    "location": None,
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat() if end_date else None,
                    "is_current": is_current,
                },
                evidence=" | ".join(evidence_lines)[:500],
            )
        )
        consumed.update({index, index - 1, index - 2})

    return suggestions


def _clean_institution_text(text: str) -> str:
    text = DATE_RANGE_RE.sub("", text)
    text = EDU_YEAR_RANGE_RE.sub("", text)
    text = re.sub(r"\(\s*\)", "", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip(" ,;|-–—•*")[:200]


def _extract_education(lines: list[str], sections: dict[str, list[str]]) -> list[ParsedSuggestion]:
    suggestions: list[ParsedSuggestion] = []
    section_lines = sections["education"]
    if not section_lines:
        return suggestions

    pending_degree: str | None = None
    pending_institution: tuple[str, str] | None = None

    def parse_dates(combined: str) -> tuple[date | None, date | None, bool]:
        start_date: date | None = None
        end_date: date | None = None
        is_current = False
        range_match = EDU_YEAR_RANGE_RE.search(combined)
        if range_match:
            start_date = date(int(range_match.group("start")), 1, 1)
            end_token = range_match.group("end")
            if end_token.casefold() in {"present", "current"}:
                is_current = True
            else:
                end_date = date(int(end_token), 1, 1)
        else:
            single_match = SINGLE_YEAR_RE.search(combined)
            if single_match:
                end_date = date(int(single_match.group("year")), 1, 1)
        return start_date, end_date, is_current

    def build_entry(institution_line: str, degree_line: str | None, evidence_extra: str | None) -> None:
        combined = f"{degree_line or ''} {institution_line} {evidence_extra or ''}"
        start_date, end_date, is_current = parse_dates(combined)

        institution = _clean_institution_text(institution_line)
        degree: str | None = None
        if degree_line:
            degree_text = _clean_institution_text(degree_line)
            degree = degree_text or None
        if not institution:
            return
        if institution.casefold() == (degree or "").casefold():
            institution = institution[:200]
        suggestions.append(
            ParsedSuggestion(
                item_type="education",
                field_name="education",
                label=f"Education: {institution}",
                suggested_value={
                    "institution_name": institution[:200],
                    "degree": degree[:200] if degree else None,
                    "field_of_study": None,
                    "start_date": start_date.isoformat() if start_date else None,
                    "end_date": end_date.isoformat() if end_date else None,
                    "is_current": is_current,
                },
                evidence=" | ".join(part for part in (degree_line, institution_line, evidence_extra) if part)[:500],
            )
        )

    for line in section_lines:
        if len(suggestions) >= 10:
            break
        has_degree = bool(DEGREE_RE.search(line))
        has_institution = bool(INSTITUTION_RE.search(line))
        if not has_degree and not has_institution:
            if suggestions and (
                EDU_YEAR_RANGE_RE.search(line) or SINGLE_YEAR_RE.search(line)
            ):
                last = suggestions[-1]
                start_date, end_date, is_current = parse_dates(line)
                updated_value = dict(last.suggested_value)
                if start_date is not None:
                    updated_value["start_date"] = start_date.isoformat()
                if end_date is not None:
                    updated_value["end_date"] = end_date.isoformat()
                updated_value["is_current"] = is_current
                suggestions[-1] = ParsedSuggestion(
                    item_type=last.item_type,
                    field_name=last.field_name,
                    label=last.label,
                    suggested_value=updated_value,
                    evidence=f"{last.evidence or ''} | {line}".strip(" |")[:500],
                )
            continue

        if has_degree and has_institution:
            parts = re.split(r"\s+(?:at|from)\s+|[,|–—]\s*|\s+-\s+", line)
            parts = [part.strip() for part in parts if part.strip()]
            degree_part = next((part for part in parts if DEGREE_RE.search(part)), line)
            inst_part = next((part for part in parts if INSTITUTION_RE.search(part)), line)
            if degree_part == inst_part:
                build_entry(line, None, None)
            else:
                build_entry(inst_part, degree_part, line if line not in (degree_part, inst_part) else None)
            pending_degree = None
            pending_institution = None
        elif has_institution:
            if pending_degree is not None:
                build_entry(line, pending_degree, None)
                pending_degree = None
            else:
                pending_institution = (line, line)
        else:  # degree only
            if pending_institution is not None:
                build_entry(pending_institution[0], line, None)
                pending_institution = None
            else:
                pending_degree = line

    if pending_institution is not None:
        build_entry(pending_institution[0], None, None)

    return suggestions


def parse_resume_text(text: str) -> list[ParsedSuggestion]:
    """Parse conservative, deterministic suggestions from resume text.

    Uncertain values are omitted instead of guessed.
    """
    if not text or not text.strip():
        return []

    normalized = _normalize_text(text)
    lines = [line.strip() for line in normalized.split("\n")]
    non_empty = [line for line in lines if line]
    head_lines = non_empty[:15]
    suggestions: list[ParsedSuggestion] = []

    # Name: conservative check on the first lines.
    for line in non_empty[:6]:
        if (
            len(line) <= 80
            and NAME_RE.match(line)
            and not _section_key(line)
            and "@" not in line
            and "http" not in line.casefold()
        ):
            suggestions.append(
                ParsedSuggestion(
                    item_type="profile_field",
                    field_name="full_name",
                    label="Full name",
                    suggested_value={"value": line},
                    evidence=line,
                )
            )
            break

    email_match = EMAIL_RE.search(normalized)
    if email_match:
        email = email_match.group(0).strip(".")
        suggestions.append(
            ParsedSuggestion(
                item_type="profile_field",
                field_name="email",
                label="Email",
                suggested_value={"value": email},
                evidence=email,
            )
        )

    for line in head_lines:
        if EMAIL_RE.search(line) or "http" in line.casefold() or YEAR_RANGE_RE.search(line):
            continue
        for phone_match in PHONE_RE.finditer(line):
            candidate = phone_match.group(0).strip()
            digits = re.sub(r"\D", "", candidate)
            if 8 <= len(digits) <= 15 and not re.fullmatch(r"(?:19|20)\d{2}[\s\-]*(?:19|20)\d{2}", candidate):
                suggestions.append(
                    ParsedSuggestion(
                        item_type="profile_field",
                        field_name="phone",
                        label="Phone",
                        suggested_value={"value": candidate},
                        evidence=line,
                    )
                )
                break
        if any(item.field_name == "phone" for item in suggestions):
            break

    linkedin_match = LINKEDIN_RE.search(normalized)
    if linkedin_match:
        url = linkedin_match.group(0).rstrip("/,.;")
        if not url.casefold().startswith("http"):
            url = f"https://{url}"
        suggestions.append(
            ParsedSuggestion(
                item_type="profile_field",
                field_name="linkedin_url",
                label="LinkedIn URL",
                suggested_value={"value": url},
                evidence=linkedin_match.group(0),
            )
        )

    github_match = GITHUB_RE.search(normalized)
    if github_match:
        url = github_match.group(0).rstrip("/,.;")
        if not url.casefold().startswith("http"):
            url = f"https://{url}"
        suggestions.append(
            ParsedSuggestion(
                item_type="profile_field",
                field_name="github_url",
                label="GitHub URL",
                suggested_value={"value": url},
                evidence=github_match.group(0),
            )
        )

    sections = _split_sections(lines)
    suggestions.extend(_extract_skills(lines, sections))
    suggestions.extend(_extract_experience(lines, sections))
    suggestions.extend(_extract_education(lines, sections))
    return suggestions
