"""Shared API dependencies."""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.db.session import get_db

__all__ = ["get_db", "get_settings_dependency"]


def get_settings_dependency() -> Settings:
    """Return application settings for request handlers.

    Tests and ``create_app`` can override this dependency.
    """
    return get_settings()
