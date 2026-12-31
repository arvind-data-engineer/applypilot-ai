"""Provider-independent AI completion client for Groq and OpenAI.

Both providers expose an OpenAI-compatible chat completions endpoint. This
module owns endpoint and model selection, timeouts, bounded retries, safe
error mapping and Pydantic validation of JSON responses. It never logs API
keys, request bodies or provider response bodies.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Callable
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, SecretStr, ValidationError

from app.core.ai import AIProvider, AIProviderConfig
from app.core.config import Settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

PROVIDER_ENDPOINTS: dict[AIProvider, str] = {
    AIProvider.GROQ: "https://api.groq.com/openai/v1/chat/completions",
    AIProvider.OPENAI: "https://api.openai.com/v1/chat/completions",
}

DEFAULT_MODELS: dict[AIProvider, str] = {
    AIProvider.GROQ: "llama-3.3-70b-versatile",
    AIProvider.OPENAI: "gpt-4o-mini",
}

_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)

_SAFE_MESSAGES: dict[str, tuple[str, int]] = {
    "ai_not_configured": (
        "The configured AI provider has no API key. Set it in the backend environment.",
        503,
    ),
    "ai_timeout": ("The AI provider did not respond in time.", 504),
    "ai_rate_limited": ("The AI provider rate limit was reached. Try again later.", 429),
    "ai_provider_unavailable": ("The configured AI provider is not available.", 503),
    "ai_invalid_response": ("The AI provider returned an invalid response.", 502),
    "ai_request_failed": ("The AI provider request failed.", 502),
}


class ProviderError(Exception):
    """Safe AI provider error. Messages never include provider internals or keys."""

    def __init__(self, code: str) -> None:
        message, status_code = _SAFE_MESSAGES.get(
            code, ("The AI provider request failed.", 502)
        )
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code

    def to_app_error(self) -> AppError:
        return AppError(self.message, code=self.code, status_code=self.status_code)


def resolve_model(config: AIProviderConfig) -> str:
    """Central model selection for the configured provider."""
    if config.model and config.model.strip():
        return config.model.strip()
    return DEFAULT_MODELS[config.provider]


def resolve_endpoint(provider: AIProvider) -> str:
    return PROVIDER_ENDPOINTS[provider]


class AIProviderClient:
    """Minimal JSON completion client behind a provider-independent interface."""

    def __init__(
        self,
        *,
        provider_name: str,
        model: str,
        endpoint: str,
        api_key: str,
        timeout_seconds: float = 30.0,
        max_retries: int = 1,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.provider_name = provider_name
        self.model = model
        self.endpoint = endpoint
        self.timeout_seconds = timeout_seconds
        self.max_retries = max(0, int(max_retries))
        self._api_key = api_key
        self._transport = transport
        self._sleep = sleep

    def __repr__(self) -> str:  # pragma: no cover - defensive
        return f"AIProviderClient(provider_name={self.provider_name!r}, model={self.model!r})"

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_content: str,
        schema: type[T],
        purpose: str = "matching",
    ) -> T:
        """Request one JSON object from the configured provider and validate it."""
        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        attempts = self.max_retries + 1
        last_code = "ai_request_failed"
        with httpx.Client(
            timeout=httpx.Timeout(self.timeout_seconds),
            transport=self._transport,
            trust_env=False,
        ) as client:
            for attempt in range(attempts):
                try:
                    response = client.post(self.endpoint, headers=headers, json=payload)
                except httpx.TimeoutException:
                    last_code = "ai_timeout"
                except httpx.HTTPError:
                    last_code = "ai_provider_unavailable"
                else:
                    status = response.status_code
                    if status == 200:
                        return self._parse_response(response, schema)
                    if status == 429:
                        last_code = "ai_rate_limited"
                    elif status in (401, 403):
                        logger.warning(
                            "AI provider %s rejected credentials for purpose=%s",
                            self.provider_name,
                            purpose,
                        )
                        raise ProviderError("ai_provider_unavailable")
                    elif status >= 500:
                        last_code = "ai_provider_unavailable"
                    else:
                        logger.warning(
                            "AI provider %s returned status %s for purpose=%s",
                            self.provider_name,
                            status,
                            purpose,
                        )
                        raise ProviderError("ai_request_failed")
                if attempt < attempts - 1:
                    self._sleep(min(2.0 ** attempt, 4.0))
            logger.warning(
                "AI provider %s failed for purpose=%s with code=%s",
                self.provider_name,
                purpose,
                last_code,
            )
            raise ProviderError(last_code)

    def _parse_response(self, response: httpx.Response, schema: type[T]) -> T:
        try:
            body = response.json()
        except ValueError as exc:
            raise ProviderError("ai_invalid_response") from exc
        content: Any = None
        if isinstance(body, dict):
            choices = body.get("choices")
            if isinstance(choices, list) and choices and isinstance(choices[0], dict):
                message = choices[0].get("message")
                if isinstance(message, dict):
                    content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("ai_invalid_response")
        text = content.strip()
        fenced = _FENCE_RE.match(text)
        if fenced:
            text = fenced.group(1).strip()
        try:
            data = json.loads(text)
        except (ValueError, TypeError) as exc:
            raise ProviderError("ai_invalid_response") from exc
        if not isinstance(data, dict):
            raise ProviderError("ai_invalid_response")
        try:
            return schema.model_validate(data)
        except ValidationError as exc:
            raise ProviderError("ai_invalid_response") from exc


def build_provider_client(
    settings: Settings,
    *,
    transport: httpx.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> AIProviderClient:
    """Build a client for the configured provider. Never switches providers."""
    config = AIProviderConfig.from_settings(settings)
    if not config.is_configured or config.api_key is None:
        raise ProviderError("ai_not_configured")
    secret: SecretStr = config.api_key
    return AIProviderClient(
        provider_name=config.provider.value,
        model=resolve_model(config),
        endpoint=resolve_endpoint(config.provider),
        api_key=secret.get_secret_value().strip(),
        timeout_seconds=float(settings.ai_request_timeout_seconds),
        max_retries=int(settings.ai_max_retries),
        transport=transport,
        sleep=sleep,
    )


__all__ = [
    "AIProviderClient",
    "DEFAULT_MODELS",
    "PROVIDER_ENDPOINTS",
    "ProviderError",
    "build_provider_client",
    "resolve_endpoint",
    "resolve_model",
]
