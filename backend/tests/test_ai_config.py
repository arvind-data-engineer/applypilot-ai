"""AI provider configuration abstraction tests."""

from __future__ import annotations

import pytest
from pydantic import SecretStr

from app.core.ai import AIProvider, AIProviderConfig, resolve_ai_provider
from app.core.config import Settings


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "database_url": "postgresql+psycopg://u:p@127.0.0.1:5432/db",
        "redis_url": "redis://127.0.0.1:6379/0",
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_groq_provider_configuration() -> None:
    settings = _settings(ai_provider="groq", groq_api_key="groq-key", openai_api_key="openai-key")
    config = AIProviderConfig.from_settings(settings)

    assert config.provider is AIProvider.GROQ
    assert config.is_configured is True
    assert config.api_key is not None
    assert config.api_key.get_secret_value() == "groq-key"


def test_openai_provider_configuration() -> None:
    settings = _settings(ai_provider="openai", groq_api_key="groq-key", openai_api_key="openai-key")
    config = AIProviderConfig.from_settings(settings)

    assert config.provider is AIProvider.OPENAI
    assert config.is_configured is True
    assert config.api_key is not None
    assert config.api_key.get_secret_value() == "openai-key"


def test_provider_without_key_is_not_configured() -> None:
    settings = _settings(ai_provider="openai")
    config = AIProviderConfig.from_settings(settings)

    assert config.provider is AIProvider.OPENAI
    assert config.api_key is None
    assert config.is_configured is False


def test_resolve_ai_provider_accepts_supported_identifiers() -> None:
    assert resolve_ai_provider("groq") is AIProvider.GROQ
    assert resolve_ai_provider(" OpenAI ") is AIProvider.OPENAI


def test_resolve_ai_provider_rejects_unknown_identifier() -> None:
    with pytest.raises(ValueError, match="Unsupported AI provider"):
        resolve_ai_provider("unknown")


def test_provider_config_keeps_key_secret() -> None:
    config = AIProviderConfig(provider=AIProvider.GROQ, api_key=SecretStr("top-secret"))
    assert "top-secret" not in repr(config)
