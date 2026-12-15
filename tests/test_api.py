from fastapi.testclient import TestClient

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
            )
        },
        routing=RoutingConfig(fallback=["groq"]),
    )


def test_health_is_available_without_gateway_key(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    client = TestClient(main.app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_provider_catalog_rejects_missing_gateway_key(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    client = TestClient(main.app)

    response = client.get("/api/providers")

    assert response.status_code == 401


def test_provider_catalog_accepts_valid_gateway_key(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")
    monkeypatch.setattr(main, "load_config", lambda: sample_config())
    client = TestClient(main.app)

    response = client.get(
        "/api/providers",
        headers={"Authorization": "Bearer test-secret"},
    )

    assert response.status_code == 200
    assert response.json()["providers"][0]["id"] == "groq"


def test_streaming_request_is_rejected_with_clear_message(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    client = TestClient(main.app)

    response = client.post(
        "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "hello"}], "stream": True},
    )

    assert response.status_code == 400
    assert "Streaming is not supported" in response.json()["detail"]


def test_explicit_disabled_provider_is_not_used(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")
    monkeypatch.setattr(main, "load_config", lambda: sample_config(enabled=False))
    client = TestClient(main.app)

    response = client.post(
        "/v1/chat/completions",
        headers={
            "Authorization": "Bearer test-secret",
            "X-Provider-ID": "groq",
        },
        json={"messages": [{"role": "user", "content": "hello"}]},
    )

    assert response.status_code == 403
    assert "disabled" in response.json()["detail"]
