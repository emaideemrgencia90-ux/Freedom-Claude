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
    async def no_models(*args, **kwargs):
        return []
    monkeypatch.setattr(main, "list_models", no_models)
    response = request("GET", "/v1/models")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["data"]] == ["backup/backup-model"]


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


def test_explicit_provider_forwards_key_and_model_override(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    captured = {}

    async def fake_chat(provider_id, provider, payload, api_key_override=None, model_override=None):
        captured.update({
            "provider_id": provider_id,
            "api_key": api_key_override,
            "model": model_override,
            "payload_model": payload.get("model"),
        })
        return {"choices": [{"message": {"content": "ok"}}]}

    monkeypatch.setattr(main, "chat_completion", fake_chat)
    response = request(
        "POST", "/v1/chat/completions",
        headers={
            "X-Provider-ID": "groq",
            "X-Provider-Key": "provider-secret",
            "X-Model": "custom-model",
        },
        json={"model": "request-model", "messages": [{"role": "user", "content": "hello"}]},
    )
    assert response.status_code == 200
    assert captured == {
        "provider_id": "groq",
        "api_key": "provider-secret",
        "model": "custom-model",
        "payload_model": "request-model",
    }


def test_automatic_routing_falls_back_after_provider_error(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    monkeypatch.setattr(main, "_routing_index", 0)
    calls = []

    async def fake_chat(provider_id, provider, payload, api_key_override=None, model_override=None):
        calls.append(provider_id)
        if provider_id == "groq":
            raise main.ProviderError("simulated provider outage")
        return {"choices": [{"message": {"content": "backup works"}}]}

    async def no_models(*args, **kwargs):
        return []

    monkeypatch.setattr(main, "list_models", no_models)
    monkeypatch.setattr(main, "chat_completion", fake_chat)
    response = request(
        "POST", "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "hello"}]},
    )
    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"] == "backup works"
    assert calls == ["groq", "backup"]


def test_automatic_routing_skips_disabled_providers(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    config = sample_config(enabled=False)
    monkeypatch.setattr(main, "load_config", lambda: config)
    calls = []

    async def fake_chat(provider_id, provider, payload, api_key_override=None, model_override=None):
        calls.append(provider_id)
        return {"choices": [{"message": {"content": "ok"}}]}

    monkeypatch.setattr(main, "chat_completion", fake_chat)
    response = request(
        "POST", "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "hello"}]},
    )
    assert response.status_code == 200
    assert calls == ["backup"]


def test_provider_model_discovery_requires_enabled_provider(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config(enabled=False))
    response = request("GET", "/api/providers/groq/models")
    assert response.status_code == 403


def test_provider_model_discovery_returns_model_ids(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    captured = {}

    async def fake_list_models(provider_id, provider, api_key_override=None):
        captured["provider_id"] = provider_id
        captured["key"] = api_key_override
        return [{"id": "model-a", "object": "model"}, {"id": "model-b", "object": "model"}]

    monkeypatch.setattr(main, "list_models", fake_list_models)
    response = request(
        "GET", "/api/providers/groq/models",
        headers={"X-Provider-Key": "provider-secret"},
    )
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["data"]] == ["model-a", "model-b"]
    assert captured == {"provider_id": "groq", "key": "provider-secret"}


def test_provider_model_discovery_rejects_unknown_provider(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    response = request("GET", "/api/providers/unknown/models")
    assert response.status_code == 404


def test_automatic_mode_tries_discovered_models_after_temporary_limit(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    monkeypatch.setattr(main, "_routing_index", 0)
    calls = []

    async def fake_chat(provider_id, provider, payload, api_key_override=None, model_override=None):
        calls.append((provider_id, model_override))
        if provider_id == "groq" and model_override is None:
            raise main.ProviderError("model unavailable", status_code=404, error_code="model_not_found")
        return {"choices": [{"message": {"content": "model fallback worked"}}]}

    async def fake_list(provider_id, provider, api_key_override=None):
        assert provider_id == "groq"
        return [{"id": "test-model"}, {"id": "model-a"}, {"id": "model-b"}]

    monkeypatch.setattr(main, "chat_completion", fake_chat)
    monkeypatch.setattr(main, "list_models", fake_list)
    response = request(
        "POST", "/v1/chat/completions",
        json={"model": "auto", "messages": [{"role": "user", "content": "hello"}]},
    )
    assert response.status_code == 200
    assert calls == [("groq", None), ("groq", "model-a")]


def test_generic_429_skips_same_provider_models_and_uses_next_provider(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    monkeypatch.setattr(main, "_routing_index", 0)
    calls = []

    async def fake_chat(provider_id, provider, payload, api_key_override=None, model_override=None):
        calls.append((provider_id, model_override))
        if provider_id == "groq":
            raise main.ProviderError(
                "account rate limit",
                status_code=429,
                error_code="rate_limit_exceeded",
            )
        return {"choices": [{"message": {"content": "backup provider works"}}]}

    async def unexpected_list(provider_id, *args, **kwargs):
        if provider_id == "groq":
            raise AssertionError("A generic 429 must not trigger same-provider model rotation")
        return []

    monkeypatch.setattr(main, "chat_completion", fake_chat)
    monkeypatch.setattr(main, "list_models", unexpected_list)
    response = request(
        "POST", "/v1/chat/completions",
        json={"model": "auto", "messages": [{"role": "user", "content": "hello"}]},
    )
    assert response.status_code == 200
    assert calls == [("groq", None), ("backup", None)]


def test_exhausted_billing_quota_does_not_rotate_to_another_provider(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    monkeypatch.setattr(main, "_routing_index", 0)
    calls = []

    async def fake_chat(provider_id, provider, payload, api_key_override=None, model_override=None):
        calls.append(provider_id)
        raise main.ProviderError(
            "billing quota exhausted",
            status_code=429,
            error_code="insufficient_quota",
        )

    async def unexpected_list(*args, **kwargs):
        raise AssertionError("Model discovery must not run after billing quota exhaustion")

    monkeypatch.setattr(main, "chat_completion", fake_chat)
    monkeypatch.setattr(main, "list_models", unexpected_list)
    response = request(
        "POST", "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "hello"}]},
    )
    assert response.status_code == 503
    assert calls == ["groq"]


def test_v1_models_lists_provider_prefixed_discovered_models(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config())

    async def fake_list(provider_id, provider, api_key_override=None):
        return [{"id": provider.model}, {"id": provider_id + "-extra"}]

    monkeypatch.setattr(main, "list_models", fake_list)
    response = request("GET", "/v1/models")
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()["data"]]
    assert "groq/test-model" in ids
    assert "groq/groq-extra" in ids
    assert "backup/backup-model" in ids


def test_provider_prefixed_model_id_routes_to_matching_provider(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    captured = {}

    async def fake_chat(provider_id, provider, payload, api_key_override=None, model_override=None):
        captured.update(provider=provider_id, model=model_override, payload_model=payload.get("model"))
        return {"choices": [{"message": {"content": "selected"}}]}

    monkeypatch.setattr(main, "chat_completion", fake_chat)
    response = request(
        "POST", "/v1/chat/completions",
        json={"model": "groq/model-z", "messages": [{"role": "user", "content": "hello"}]},
    )
    assert response.status_code == 200
    assert captured == {"provider": "groq", "model": "model-z", "payload_model": "model-z"}
