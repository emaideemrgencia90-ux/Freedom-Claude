import asyncio

import httpx

from freedom_claude import main
from freedom_claude.main import app, _candidate_order


def request(method, path, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_mobile_dashboard_is_served():
    response = request("GET", "/")
    assert response.status_code == 200
    assert "Freedom Claude" in response.text
    assert "Adicionar provedor" in response.text
    assert "gatewayKey" in response.text
    assert "Authorization:'Bearer '+key" in response.text
    assert "Buscar modelos disponíveis" in response.text


def test_health_endpoint():
    response = request("GET", "/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_provider_catalog_lists_configured_providers():
    response = request("GET", "/api/providers")
    assert response.status_code == 200
    ids = {item["id"] for item in response.json()["providers"]}
    assert {"ollama", "groq", "openrouter"} <= ids
    assert all("base_url" not in item for item in response.json()["providers"])


def test_gateway_key_is_required_when_configured(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")
    unauthorized = request("GET", "/api/providers")
    assert unauthorized.status_code == 401

    authorized = request(
        "GET", "/api/providers",
        headers={"Authorization": "Bearer test-secret"},
    )
    assert authorized.status_code == 200


def test_dashboard_script_has_no_escaped_newline_tokens():
    response = request("GET", "/")
    assert chr(92) + "nconst gatewayStoreKey" not in response.text
    assert chr(92) + "nfunction gatewayHeaders" not in response.text


def test_disabled_provider_cannot_be_selected(monkeypatch):
    from freedom_claude.config import load_config

    monkeypatch.setattr(main, "load_config", load_config)
    response = request(
        "POST", "/v1/chat/completions",
        headers={"X-Provider-ID": "groq", "X-Provider-Key": "not-a-real-key"},
        json={"messages": [{"role": "user", "content": "hello"}]},
    )
    assert response.status_code == 403
    assert "disabled" in response.json()["detail"].lower()


def test_provider_enabled_can_be_changed_from_api(tmp_path, monkeypatch):
    config_path = tmp_path / "providers.yaml"
    config_path.write_text(
        "providers:\n  demo:\n    enabled: false\n    kind: openai_compatible\n"
        "    base_url: https://example.invalid/v1\n    api_key_env: DEMO_KEY\n"
        "    model: demo-model\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("FREEDOM_CONFIG", str(config_path))
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")

    response = request(
        "POST", "/api/providers/demo/enabled",
        headers={"Authorization": "Bearer test-secret"},
        json={"enabled": True},
    )
    assert response.status_code == 200
    assert response.json() == {"id": "demo", "enabled": True}
    assert "enabled: true" in config_path.read_text(encoding="utf-8")


def test_provider_toggle_rejects_unknown_id(tmp_path, monkeypatch):
    config_path = tmp_path / "providers.yaml"
    config_path.write_text("providers: {}\n", encoding="utf-8")
    monkeypatch.setenv("FREEDOM_CONFIG", str(config_path))
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")

    response = request(
        "POST", "/api/providers/not-configured/enabled",
        headers={"Authorization": "Bearer test-secret"},
        json={"enabled": True},
    )
    assert response.status_code == 404


def test_provider_toggle_requires_gateway_key_when_configured(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")
    unauthorized = request(
        "POST", "/api/providers/groq/enabled",
        json={"enabled": True},
    )
    assert unauthorized.status_code == 401


def test_provider_toggle_requires_gateway_secret_to_be_configured(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    response = request(
        "POST", "/api/providers/groq/enabled",
        json={"enabled": True},
    )
    assert response.status_code == 403
    assert "FREEDOM_API_KEY" in response.json()["detail"]


def test_candidate_order_rotates_and_deduplicates(monkeypatch):
    monkeypatch.setattr(main, "_routing_index", 0)
    first = _candidate_order(["groq", "openrouter", "groq"])
    second = _candidate_order(["groq", "openrouter", "groq"])
    assert first == ["groq", "openrouter"]
    assert second == ["openrouter", "groq"]
