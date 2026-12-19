import asyncio

import httpx

from freedom_claude import main
from freedom_claude import titan
from freedom_claude.config import AppConfig, ProviderConfig, RoutingConfig


def sample_config():
    return AppConfig(
        providers={
            "local": ProviderConfig(
                enabled=True,
                base_url="http://127.0.0.1:11434/v1",
                api_key_env="",
                model="test-model",
            )
        },
        routing=RoutingConfig(fallback=["local"]),
    )


def request(method: str, path: str, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)
    return asyncio.run(send())


def test_titan_requires_gateway_key(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "secret")
    response = request("POST", "/api/titan/chat", json={"task": "Explain gravity"})
    assert response.status_code == 401


def test_titan_standard_runs_plan_and_execution(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "secret")
    monkeypatch.setattr(titan, "load_config", sample_config)
    calls = []

    async def fake_chat(provider_id, provider, payload, **kwargs):
        calls.append(payload)
        content = "Plan: explain the concept." if len(calls) == 1 else "Gravity attracts masses."
        return {"choices": [{"message": {"content": content}}]}

    monkeypatch.setattr(titan, "chat_completion", fake_chat)
    response = request(
        "POST",
        "/api/titan/chat",
        headers={"Authorization": "Bearer secret"},
        json={"task": "Explain gravity", "depth": "standard"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["assistant"] == "TITAN AI"
    assert body["engine"] == "Freedom-Claude"
    assert body["plan"].startswith("Plan:")
    assert body["answer"] == "Gravity attracts masses."
    assert len(calls) == 2


def test_titan_deep_adds_review_stage(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "secret")
    monkeypatch.setattr(titan, "load_config", sample_config)
    calls = []

    async def fake_chat(provider_id, provider, payload, **kwargs):
        calls.append(payload)
        return {"choices": [{"message": {"content": f"stage-{len(calls)}"}}]}

    monkeypatch.setattr(titan, "chat_completion", fake_chat)
    response = request(
        "POST",
        "/api/titan/chat",
        headers={"Authorization": "Bearer secret"},
        json={"task": "Create a study plan", "depth": "deep"},
    )
    assert response.status_code == 200
    assert response.json()["reviewed"] is True
    assert response.json()["answer"] == "stage-3"
    assert len(calls) == 3


def test_titan_rejects_blank_task(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "secret")
    response = request(
        "POST",
        "/api/titan/chat",
        headers={"Authorization": "Bearer secret"},
        json={"task": "   "},
    )
    assert response.status_code == 422



def test_titan_quick_uses_one_model_call(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "secret")
    monkeypatch.setattr(titan, "load_config", sample_config)
    calls = []

    async def fake_chat(provider_id, provider, payload, **kwargs):
        calls.append(payload)
        return {"choices": [{"message": {"content": "Quick answer"}}]}

    monkeypatch.setattr(titan, "chat_completion", fake_chat)
    response = request(
        "POST",
        "/api/titan/chat",
        headers={"Authorization": "Bearer secret"},
        json={"task": "Define gravity", "depth": "quick"},
    )
    assert response.status_code == 200
    assert response.json()["answer"] == "Quick answer"
    assert response.json()["plan"] is None
    assert len(calls) == 1


def test_titan_memory_is_opt_in_and_can_be_cleared(monkeypatch, tmp_path):
    monkeypatch.setenv("FREEDOM_API_KEY", "secret")
    monkeypatch.setenv("TITAN_MEMORY_DB", str(tmp_path / "memory.sqlite3"))
    monkeypatch.setattr(titan, "load_config", sample_config)

    async def fake_chat(provider_id, provider, payload, **kwargs):
        return {"choices": [{"message": {"content": "Remembered answer"}}]}

    monkeypatch.setattr(titan, "chat_completion", fake_chat)
    response = request(
        "POST",
        "/api/titan/chat",
        headers={"Authorization": "Bearer secret"},
        json={
            "task": "My project is TITAN",
            "depth": "quick",
            "session_id": "session_1234",
            "remember": True,
        },
    )
    assert response.status_code == 200
    stored = request(
        "GET",
        "/api/titan/memory/session_1234",
        headers={"Authorization": "Bearer secret"},
    )
    assert stored.status_code == 200
    assert stored.json()["count"] == 2
    deleted = request(
        "DELETE",
        "/api/titan/memory/session_1234",
        headers={"Authorization": "Bearer secret"},
    )
    assert deleted.status_code == 200
    assert deleted.json()["deleted_messages"] == 2


def test_titan_memory_requires_explicit_session(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "secret")
    response = request(
        "POST",
        "/api/titan/chat",
        headers={"Authorization": "Bearer secret"},
        json={"task": "Remember this", "remember": True},
    )
    assert response.status_code == 422


def test_titan_calculator_is_safe_and_authenticated(monkeypatch):
    monkeypatch.setenv("FREEDOM_API_KEY", "secret")
    unauthorized = request(
        "POST", "/api/titan/tools/calculate",
        json={"expression": "2 * (3 + 4)"},
    )
    assert unauthorized.status_code == 401
    response = request(
        "POST", "/api/titan/tools/calculate",
        headers={"Authorization": "Bearer secret"},
        json={"expression": "2 * (3 + 4)"},
    )
    assert response.status_code == 200
    assert response.json()["result"] == 14


def test_titan_calculator_rejects_code_execution(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    response = request(
        "POST", "/api/titan/tools/calculate",
        json={"expression": "__import__('os').system('echo unsafe')"},
    )
    assert response.status_code == 422


def test_titan_text_stats(monkeypatch):
    monkeypatch.delenv("FREEDOM_API_KEY", raising=False)
    response = request(
        "POST", "/api/titan/tools/text-stats",
        json={"text": "Hello world. Another line!"},
    )
    assert response.status_code == 200
    assert response.json()["result"]["words"] == 4
    assert response.json()["result"]["sentences"] == 2
