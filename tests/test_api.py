import asyncio

import httpx

from freedom_claude import main
from freedom_claude.config import AppConfig, ProviderConfig, RoutingConfig


def sample_config(enabled: bool = True) -> AppConfig:
    return AppConfig(
        providers={
            "groq": ProviderConfig(
                enabled=enabled,
                base_url="https://example.com/v1",
                api_key_env="GROQ_API_KEY",
                model="test-model",
            ),
            "backup": ProviderConfig(
                enabled=True,
                base_url="https://backup.example.com/v1",
                api_key_env="BACKUP_API_KEY",
                model="backup-model",
            ),
        },
        routing=RoutingConfig(fallback=["groq", "backup"]),
    )


def request(method: str, path: str, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_health_is_available_without_gateway_key(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    response = request("GET", "/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_provider_catalog_rejects_missing_gateway_key(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    response = request("GET", "/api/providers")
    assert response.status_code == 401


def test_provider_catalog_accepts_valid_gateway_key(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    response = request(
        "GET", "/api/providers",
        headers={"Authorization": "Bearer test-secret"},
    )
    assert response.status_code == 200
    assert [p["id"] for p in response.json()["providers"]] == ["groq", "backup"]


def test_streaming_request_is_rejected_with_clear_message(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    response = request(
        "POST", "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "hello"}], "stream": True},
    )
    assert response.status_code == 400
    assert "Streaming is not supported" in response.json()["detail"]


def test_explicit_disabled_provider_is_not_used(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")
    monkeypatch.setattr(main, "load_config", lambda: sample_config(enabled=False))
    response = request(
        "POST", "/v1/chat/completions",
        headers={
            "Authorization": "Bearer test-secret",
            "X-Provider-ID": "groq",
        },
        json={"messages": [{"role": "user", "content": "hello"}]},
    )
    assert response.status_code == 403
    assert "disabled" in response.json()["detail"]


def test_explicit_unknown_provider_is_rejected(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    response = request(
        "POST", "/v1/chat/completions",
        headers={"X-Provider-ID": "missing"},
        json={"messages": [{"role": "user", "content": "hello"}]},
    )
    assert response.status_code == 400
    assert "Unknown provider" in response.json()["detail"]


def test_models_lists_only_enabled_providers(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config(enabled=False))
    response = request("GET", "/v1/models")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["data"]] == ["backup"]


def test_provider_catalog_marks_ollama_key_as_optional(monkeypatch):
    config = AppConfig(providers={
        "ollama": ProviderConfig(
            enabled=False, base_url="http://127.0.0.1:11434/v1",
            api_key_env="OLLAMA_API_KEY", model="llama3.2"
        )
    })
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: config)
    response = request("GET", "/api/providers")
    assert response.status_code == 200
    assert response.json()["providers"][0]["needs_key"] is False


def test_provider_enable_requires_server_gateway_key(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    response = request(
        "POST", "/api/providers/groq/enabled", json={"enabled": True}
    )
    assert response.status_code == 403


def test_provider_enable_rejects_unknown_id(monkeypatch, tmp_path):
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    monkeypatch.setattr(main, "set_provider_enabled", lambda *_: (_ for _ in ()).throw(KeyError("missing")))
    response = request(
        "POST", "/api/providers/missing/enabled",
        headers={"Authorization": "Bearer test-secret"},
        json={"enabled": True},
    )
    assert response.status_code == 404
