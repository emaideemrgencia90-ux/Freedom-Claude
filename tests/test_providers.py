import asyncio

import httpx
import pytest

from freedom_claude.config import ProviderConfig
from freedom_claude.providers import ProviderError, chat_completion, list_models


class FakeResponse:
    def __init__(self, payload=None, status_code=200):
        self.payload = payload or {"choices": [{"message": {"content": "hello"}}]}
        self.status_code = status_code
        self.headers = {}
        self.is_error = status_code >= 400

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("POST", "https://provider.example/v1/chat/completions")
            response = httpx.Response(self.status_code, request=request)
            raise httpx.HTTPStatusError("provider error", request=request, response=response)

    def json(self):
        return self.payload


class FakeClient:
    def __init__(self, *args, response=None, **kwargs):
        self.response = response or FakeResponse()
        self.request_args = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def post(self, url, headers, json):
        self.request_args = {"url": url, "headers": headers, "json": json}
        return self.response

    async def get(self, url, headers):
        self.request_args = {"url": url, "headers": headers}
        return self.response


def provider(**overrides):
    values = {
        "enabled": True,
        "base_url": "https://provider.example/v1/",
        "api_key_env": "TEST_PROVIDER_KEY",
        "model": "default-model",
    }
    values.update(overrides)
    return ProviderConfig(**values)


def test_chat_completion_sends_key_model_and_payload(monkeypatch):
    fake = FakeClient()
    monkeypatch.setattr("freedom_claude.providers.httpx.AsyncClient", lambda **kwargs: fake)
    monkeypatch.setenv("TEST_PROVIDER_KEY", "env-secret")
    result = asyncio.run(chat_completion(
        "sample", provider(),
        {"messages": [{"role": "user", "content": "hi"}]},
        model_override="chosen-model",
    ))
    assert result["choices"][0]["message"]["content"] == "hello"
    assert fake.request_args["url"] == "https://provider.example/v1/chat/completions"
    assert fake.request_args["headers"]["Authorization"] == "Bearer env-secret"
    assert fake.request_args["json"]["model"] == "chosen-model"


def test_dashboard_key_override_takes_precedence(monkeypatch):
    fake = FakeClient()
    monkeypatch.setattr("freedom_claude.providers.httpx.AsyncClient", lambda **kwargs: fake)
    monkeypatch.setenv("TEST_PROVIDER_KEY", "server-secret")
    asyncio.run(chat_completion(
        "sample", provider(),
        {"messages": [{"role": "user", "content": "hi"}]},
        api_key_override="dashboard-secret",
    ))
    assert fake.request_args["headers"]["Authorization"] == "Bearer dashboard-secret"


def test_missing_required_provider_key_is_rejected(monkeypatch):
    monkeypatch.delenv("TEST_PROVIDER_KEY", raising=False)
    with pytest.raises(ProviderError, match="Missing API key"):
        asyncio.run(chat_completion(
            "sample", provider(),
            {"messages": [{"role": "user", "content": "hi"}]},
        ))


def test_ollama_can_run_without_api_key(monkeypatch):
    fake = FakeClient()
    monkeypatch.setattr("freedom_claude.providers.httpx.AsyncClient", lambda **kwargs: fake)
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    asyncio.run(chat_completion(
        "ollama",
        provider(api_key_env="OLLAMA_API_KEY", base_url="http://127.0.0.1:11434/v1"),
        {"messages": [{"role": "user", "content": "hi"}]},
    ))
    assert "Authorization" not in fake.request_args["headers"]


def test_provider_http_error_is_sanitized(monkeypatch):
    fake = FakeClient(response=FakeResponse(status_code=429))
    monkeypatch.setattr("freedom_claude.providers.httpx.AsyncClient", lambda **kwargs: fake)
    monkeypatch.setenv("TEST_PROVIDER_KEY", "secret")
    with pytest.raises(ProviderError, match="HTTP 429"):
        asyncio.run(chat_completion(
            "sample", provider(),
            {"messages": [{"role": "user", "content": "hi"}]},
        ))


def test_unexpected_provider_payload_is_rejected(monkeypatch):
    fake = FakeClient(response=FakeResponse(payload={"unexpected": True}))
    monkeypatch.setattr("freedom_claude.providers.httpx.AsyncClient", lambda **kwargs: fake)
    monkeypatch.setenv("TEST_PROVIDER_KEY", "secret")
    with pytest.raises(ProviderError, match="unexpected response"):
        asyncio.run(chat_completion(
            "sample", provider(),
            {"messages": [{"role": "user", "content": "hi"}]},
        ))


def test_list_models_uses_provider_key_and_filters_invalid_entries(monkeypatch):
    class ModelsClient(FakeClient):
        async def get(self, url, headers):
            self.request_args = {"url": url, "headers": headers}
            return FakeResponse(payload={
                "data": [
                    {"id": "model-a", "object": "model"},
                    {"id": "model-b"},
                    {"name": "missing-id"},
                    "invalid",
                ]
            })

    fake = ModelsClient()
    monkeypatch.setattr("freedom_claude.providers.httpx.AsyncClient", lambda **kwargs: fake)
    monkeypatch.setenv("TEST_PROVIDER_KEY", "catalog-secret")
    result = asyncio.run(list_models("sample", provider()))
    assert [item["id"] for item in result] == ["model-a", "model-b"]
    assert fake.request_args["url"] == "https://provider.example/v1/models"
    assert fake.request_args["headers"]["Authorization"] == "Bearer catalog-secret"


def test_list_models_rejects_missing_key(monkeypatch):
    monkeypatch.delenv("TEST_PROVIDER_KEY", raising=False)
    with pytest.raises(ProviderError, match="Missing API key"):
        asyncio.run(list_models("sample", provider()))


def test_list_models_rejects_invalid_catalog(monkeypatch):
    fake = FakeClient(response=FakeResponse(payload={"models": []}))
    monkeypatch.setattr("freedom_claude.providers.httpx.AsyncClient", lambda **kwargs: fake)
    monkeypatch.setenv("TEST_PROVIDER_KEY", "catalog-secret")
    with pytest.raises(ProviderError, match="unexpected model catalog"):
        asyncio.run(list_models("sample", provider()))


def test_payment_required_is_terminal_quota_error():
    error = ProviderError("payment required", status_code=402)
    assert error.quota_exhausted is True
    assert error.safe_to_fallback is False


def test_insufficient_quota_code_is_terminal_even_with_rate_limit_status():
    error = ProviderError(
        "quota exhausted",
        status_code=429,
        error_code="insufficient_quota",
    )
    assert error.quota_exhausted is True
    assert error.safe_to_fallback is False
