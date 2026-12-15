from fastapi.testclient import TestClient

from freedom_claude.main import app

client = TestClient(app)


def test_mobile_dashboard_is_served():
    response = client.get("/")
    assert response.status_code == 200
    assert "Freedom Claude" in response.text
    assert "Adicionar provedor" in response.text
    assert "gatewayKey" in response.text
    assert "Authorization:'Bearer '+key" in response.text


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_provider_catalog_lists_configured_providers():
    response = client.get("/api/providers")
    assert response.status_code == 200
    ids = {item["id"] for item in response.json()["providers"]}
    assert {"ollama", "groq", "openrouter"} <= ids


def test_gateway_key_is_required_when_configured(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "test-secret")
    unauthorized = client.get("/api/providers")
    assert unauthorized.status_code == 401

    authorized = client.get(
        "/api/providers",
        headers={"Authorization": "Bearer test-secret"},
    )
    assert authorized.status_code == 200


def test_dashboard_script_has_no_escaped_newline_tokens():
    response = client.get("/")
    assert chr(92) + "nconst gatewayStoreKey" not in response.text
    assert chr(92) + "nfunction gatewayHeaders" not in response.text
