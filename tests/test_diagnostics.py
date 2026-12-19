import asyncio

import httpx

from freedom_claude import main
from freedom_claude.config import AppConfig, ProviderConfig


def sample_config(enabled: bool = True) -> AppConfig:
    return AppConfig(providers={
        "demo": ProviderConfig(
            enabled=enabled,
            base_url="https://provider.example/v1",
            api_key_env="DEMO_API_KEY",
            model="demo-model",
        )
    })


def request(path: str, *, headers: dict | None = None):
    async def send():
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get(path, headers=headers or {})
    return asyncio.run(send())


def test_diagnostics_success_returns_limited_model_catalog(monkeypatch):
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    captured = {}

    async def fake_list(provider_id, provider, api_key_override=None):
        captured.update(provider_id=provider_id, key=api_key_override)
        return [{"id": f"model-{i}"} for i in range(8)]

    monkeypatch.setattr(main, "list_models", fake_list)
    response = request(
        "/api/providers/demo/diagnostics",
        headers={"X-Provider-Key": "provider-secret"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["model_count"] == 8
    assert response.json()["models"] == [f"model-{i}" for i in range(5)]
    assert captured == {"provider_id": "demo", "key": "provider-secret"}
    assert "provider-secret" not in response.text


def test_diagnostics_distinguishes_missing_key(monkeypatch):
    monkeypatch.setattr(main, "load_config", lambda: sample_config())

    async def missing_key(*args, **kwargs):
        raise main.ProviderError("Missing API key for demo.")

    monkeypatch.setattr(main, "list_models", missing_key)
    response = request("/api/providers/demo/diagnostics")

    assert response.status_code == 200
    assert response.json()["status"] == "missing_key"
    assert "Chave de API ausente" in response.json()["message"]


def test_diagnostics_distinguishes_rejected_credentials_without_leaking(monkeypatch):
    monkeypatch.setattr(main, "load_config", lambda: sample_config())

    async def unauthorized(*args, **kwargs):
        raise main.ProviderError(
            "demo returned HTTP 401 during model discovery.",
            status_code=401,
            error_code="invalid_api_key",
        )

    monkeypatch.setattr(main, "list_models", unauthorized)
    response = request(
        "/api/providers/demo/diagnostics",
        headers={"X-Provider-Key": "do-not-leak-this"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "invalid_credentials"
    assert "do-not-leak-this" not in response.text
    assert "invalid_api_key" not in response.text


def test_diagnostics_distinguishes_rate_limit(monkeypatch):
    monkeypatch.setattr(main, "load_config", lambda: sample_config())

    async def limited(*args, **kwargs):
        raise main.ProviderError("rate limited", status_code=429, error_code="rate_limit_exceeded")

    monkeypatch.setattr(main, "list_models", limited)
    response = request("/api/providers/demo/diagnostics")

    assert response.status_code == 200
    assert response.json()["status"] == "rate_limited"


def test_diagnostics_rejects_disabled_and_unknown_providers(monkeypatch):
    monkeypatch.setattr(main, "load_config", lambda: sample_config(enabled=False))
    disabled = request("/api/providers/demo/diagnostics")
    unknown = request("/api/providers/missing/diagnostics")

    assert disabled.status_code == 403
    assert unknown.status_code == 404


def test_diagnostics_requires_gateway_auth_when_configured(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "gateway-secret")
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    response = request("/api/providers/demo/diagnostics")

    assert response.status_code == 401
