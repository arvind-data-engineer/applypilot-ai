"""Provider-independent AI configuration foundation.

Phase 1 defines configuration only. It does not make AI requests and does
not depend on any provider SDK.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from pydantic import SecretStr

from app.core.config import Settings

SUPPORTED_PROVIDERS: tuple[str, ...] = ("groq", "openai")


class AIProvider(StrEnum):
    """Supported AI provider identifiers."""

    GROQ = "groq"
    OPENAI = "openai"


def resolve_ai_provider(identifier: str) -> AIProvider:
    """Convert a provider identifier string to an AIProvider.

    Raises ValueError for unsupported identifiers.
    """
    normalized = identifier.strip().lower()
    try:
        return AIProvider(normalized)
    except ValueError as exc:
        supported = ", ".join(SUPPORTED_PROVIDERS)
        raise ValueError(
            f"Unsupported AI provider '{identifier}'. Supported providers: {supported}."
        ) from exc


@dataclass(frozen=True)
class AIProviderConfig:
    """Provider-independent AI configuration.

    Future AI services should depend on this object instead of provider SDKs.
    """

    provider: AIProvider
    api_key: SecretStr | None = None
    model: str | None = None

    @property
    def is_configured(self) -> bool:
        """Return True when an API key is set for the selected provider."""
        return bool(self.api_key and self.api_key.get_secret_value().strip())

    @classmethod
    def from_settings(cls, settings: Settings) -> AIProviderConfig:
        provider = resolve_ai_provider(settings.ai_provider)
        if provider is AIProvider.GROQ:
            key = settings.groq_api_key
            model = settings.groq_model
        else:
            key = settings.openai_api_key
            model = settings.openai_model
        return cls(provider=provider, api_key=key, model=model)
