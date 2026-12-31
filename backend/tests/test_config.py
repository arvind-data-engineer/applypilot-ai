"""Configuration tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "database_url": "postgresql+psycopg://u:p@127.0.0.1:5432/db",
        "redis_url": "redis://127.0.0.1:6379/0",
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_configuration_loads_correctly() -> None:
    settings = _settings(
        app_name="ApplyPilot AI",
        environment="development",
        api_host="127.0.0.1",
        api_port=8123,
        log_level="debug",
        cors_origins="http://localhost:3000, http://127.0.0.1:3000",
        ai_provider="openai",
    )

    assert settings.app_name == "ApplyPilot AI"
    assert settings.environment == "development"
    assert settings.api_port == 8123
    assert settings.log_level == "DEBUG"
    assert settings.cors_origin_list == [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    assert settings.ai_provider == "openai"


def test_ai_keys_are_optional_and_app_starts_without_them() -> None:
    settings = _settings()
    assert settings.groq_api_key is None
    assert settings.openai_api_key is None

    app = create_app(settings)
    assert app.title == "ApplyPilot AI"


def test_unsupported_ai_provider_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _settings(ai_provider="some_other_provider")


def test_invalid_log_level_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _settings(log_level="LOUD")


def test_invalid_database_url_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _settings(database_url="sqlite:///local.db")


def test_invalid_redis_url_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _settings(redis_url="http://localhost:6379")


def test_api_keys_are_not_exposed_in_repr() -> None:
    settings = _settings(groq_api_key="super-secret-groq-key")
    assert settings.groq_api_key is not None
    assert "super-secret-groq-key" not in repr(settings)
    assert "super-secret-groq-key" not in str(settings)
