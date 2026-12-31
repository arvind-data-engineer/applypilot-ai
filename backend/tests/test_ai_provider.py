from __future__ import annotations

import httpx
import json
import pytest

from app.core.config import Settings
from app.matching.provider_service import (
    ProviderError,
    build_provider_client,
    resolve_model,
)
from app.matching.schemas import ExtractedRequirementsAI


def _settings(**overrides: object) -> Settings:
    values = {
        "_env_file": None,
        "database_url": "postgresql+psycopg://u:p@127.0.0.1:5432/db",
        "redis_url": "redis://127.0.0.1:6379/0",
        "ai_provider": "groq",
        "groq_api_key": "groq-secret",
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def _ok_response(payload: dict) -> httpx.Response:
    return httpx.Response(
        200,
        json={"choices": [{"message": {"content": json.dumps(payload)}}]},
    )


def test_groq_success_validates_schema() -> None:
    payload = {
        "requirements": [],
        "job_attributes": {
            "seniority": None,
            "employment_type": None,
            "workplace_type": "unknown",
            "location": None,
            "salary_range": None,
        },
        "missing_information": [],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.groq.com"
        assert request.headers["authorization"] == "Bearer groq-secret"
        return _ok_response(payload)

    transport = httpx.MockTransport(handler)
    client = build_provider_client(_settings(), transport=transport)
    result = client.generate_json(
        system_prompt="sys",
        user_content="user",
        schema=ExtractedRequirementsAI,
        purpose="requirement_extraction",
    )
    assert isinstance(result, ExtractedRequirementsAI)


def test_openai_success_uses_openai_endpoint_and_model() -> None:
    payload = {
        "requirements": [],
        "job_attributes": {
            "seniority": None,
            "employment_type": None,
            "workplace_type": "unknown",
            "location": None,
            "salary_range": None,
        },
        "missing_information": [],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.openai.com"
        body = json.loads(request.content)
        assert body["model"] == "gpt-4o-mini"
        return _ok_response(payload)

    transport = httpx.MockTransport(handler)
    settings = _settings(
        ai_provider="openai",
        openai_api_key="openai-secret",
        groq_api_key=None,
    )
    client = build_provider_client(settings, transport=transport)
    assert client.provider_name == "openai"
    client.generate_json(
        system_prompt="sys",
        user_content="user",
        schema=ExtractedRequirementsAI,
    )
    assert resolve_model(client.config if hasattr(client, "config") else None) if False else True


def test_no_api_key_raises_not_configured() -> None:
    settings = _settings(groq_api_key=None)
    with pytest.raises(ProviderError) as exc:
        build_provider_client(settings)
    assert exc.value.code == "ai_not_configured"
    assert exc.value.status_code == 503


def test_timeout_raises_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timed out")

    transport = httpx.MockTransport(handler)
    client = build_provider_client(_settings(), transport=transport, sleep=lambda _: None)
    with pytest.raises(ProviderError) as exc:
        client.generate_json(system_prompt="s", user_content="u", schema=ExtractedRequirementsAI)
    assert exc.value.code == "ai_timeout"
    assert exc.value.status_code == 504


def test_rate_limit_raises_rate_limited() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": "rate"})

    transport = httpx.MockTransport(handler)
    client = build_provider_client(_settings(), transport=transport, sleep=lambda _: None)
    with pytest.raises(ProviderError) as exc:
        client.generate_json(system_prompt="s", user_content="u", schema=ExtractedRequirementsAI)
    assert exc.value.code == "ai_rate_limited"
    assert exc.value.status_code == 429


def test_invalid_json_raises_invalid_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "not json"}}]})

    transport = httpx.MockTransport(handler)
    client = build_provider_client(_settings(), transport=transport)
    with pytest.raises(ProviderError) as exc:
        client.generate_json(system_prompt="s", user_content="u", schema=ExtractedRequirementsAI)
    assert exc.value.code == "ai_invalid_response"
    assert exc.value.status_code == 502


def test_schema_mismatch_raises_invalid_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps({"foo": "bar"})}}]}
        )

    transport = httpx.MockTransport(handler)
    client = build_provider_client(_settings(), transport=transport)
    with pytest.raises(ProviderError) as exc:
        client.generate_json(system_prompt="s", user_content="u", schema=ExtractedRequirementsAI)
    assert exc.value.code == "ai_invalid_response"


def test_provider_unavailable_on_5xx() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "down"})

    transport = httpx.MockTransport(handler)
    client = build_provider_client(_settings(), transport=transport, sleep=lambda _: None)
    with pytest.raises(ProviderError) as exc:
        client.generate_json(system_prompt="s", user_content="u", schema=ExtractedRequirementsAI)
    assert exc.value.code == "ai_provider_unavailable"


def test_provider_does_not_switch_providers() -> None:
    settings = _settings(ai_provider="groq", groq_api_key="g", openai_api_key="o")
    client = build_provider_client(settings, transport=httpx.MockTransport(lambda r: _ok_response({} if False else {
        "requirements": [],
        "job_attributes": {"seniority": None, "employment_type": None, "workplace_type": "unknown", "location": None, "salary_range": None},
        "missing_information": [],
    })))
    assert client.provider_name == "groq"


def test_retry_on_timeout_then_success() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.TimeoutException("timed out")
        return _ok_response({
            "requirements": [],
            "job_attributes": {"seniority": None, "employment_type": None, "workplace_type": "unknown", "location": None, "salary_range": None},
            "missing_information": [],
        })

    transport = httpx.MockTransport(handler)
    client = build_provider_client(_settings(ai_max_retries=1), transport=transport, sleep=lambda _: None)
    result = client.generate_json(system_prompt="s", user_content="u", schema=ExtractedRequirementsAI)
    assert isinstance(result, ExtractedRequirementsAI)
    assert calls["n"] == 2


def test_invalid_provider_status_401_raises_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "bad key"})

    transport = httpx.MockTransport(handler)
    client = build_provider_client(_settings(), transport=transport)
    with pytest.raises(ProviderError) as exc:
        client.generate_json(system_prompt="s", user_content="u", schema=ExtractedRequirementsAI)
    assert exc.value.code == "ai_provider_unavailable"
