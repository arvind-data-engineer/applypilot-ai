"""Helpers to build small valid PDF and DOCX resume files for tests."""

from __future__ import annotations

import io
import zipfile
from datetime import datetime

import pymupdf
from docx import Document

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

SAMPLE_RESUME_LINES = [
    "John Doe",
    "Email: john.doe@example.com",
    "Phone: +1 415 555 0100",
    "LinkedIn: https://www.linkedin.com/in/johndoe",
    "GitHub: https://github.com/johndoe",
    "",
    "Summary",
    "Data engineer focused on reliable pipelines.",
    "",
    "Skills",
    "Python, SQL, PostgreSQL, AWS, Docker, Airflow",
    "",
    "Experience",
    "Data Engineer | Acme Corp",
    "Jan 2022 - Present",
    "",
    "Senior Data Analyst",
    "Beta LLC",
    "Jun 2019 - Dec 2021",
    "",
    "Education",
    "Bachelor of Science in Computer Science",
    "State University",
    "2015 - 2019",
]


def _make_docx_bytes_deterministic(raw: bytes) -> bytes:
    """Rebuild the DOCX zip with fixed timestamps so equal input gives equal bytes."""
    source = zipfile.ZipFile(io.BytesIO(raw))
    output_buffer = io.BytesIO()
    with zipfile.ZipFile(output_buffer, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            fixed = zipfile.ZipInfo(info.filename, date_time=(2024, 1, 1, 0, 0, 0))
            fixed.compress_type = zipfile.ZIP_DEFLATED
            fixed.external_attr = info.external_attr
            target.writestr(fixed, source.read(info.filename))
    return output_buffer.getvalue()


def make_docx(lines: list[str] | None = None) -> bytes:
    document = Document()
    fixed_time = datetime(2024, 1, 1, 0, 0, 0)
    document.core_properties.created = fixed_time
    document.core_properties.modified = fixed_time
    document.core_properties.last_modified_by = "test"
    document.core_properties.revision = 1
    for line in lines if lines is not None else SAMPLE_RESUME_LINES:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return _make_docx_bytes_deterministic(buffer.getvalue())


def make_pdf(lines: list[str] | None = None) -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    text = "\n".join(lines if lines is not None else SAMPLE_RESUME_LINES)
    page.insert_textbox(pymupdf.Rect(50, 50, 545, 790), text, fontsize=10)
    data = document.tobytes()
    document.close()
    return data


def make_empty_pdf() -> bytes:
    document = pymupdf.open()
    document.new_page()
    data = document.tobytes()
    document.close()
    return data
