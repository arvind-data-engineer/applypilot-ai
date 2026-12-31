"""Registry of job source adapters for future integrations."""

from __future__ import annotations

from app.integrations.job_sources.base import JobSourceAdapter
from app.integrations.job_sources.manual import ManualSourceAdapter
from app.integrations.job_sources.url_import import UrlImportAdapter

_ADAPTERS: dict[str, JobSourceAdapter] = {}


def register_adapter(adapter: JobSourceAdapter) -> None:
    _ADAPTERS[adapter.source_type] = adapter


def get_adapter(source_type: str) -> JobSourceAdapter:
    try:
        return _ADAPTERS[source_type]
    except KeyError as exc:
        raise LookupError(f"Unknown job source adapter: {source_type}") from exc


def list_adapters() -> list[JobSourceAdapter]:
    return list(_ADAPTERS.values())


register_adapter(ManualSourceAdapter())
register_adapter(UrlImportAdapter())

__all__ = ["get_adapter", "list_adapters", "register_adapter"]
