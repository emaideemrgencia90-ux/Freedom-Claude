from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .config import load_config, set_provider_enabled
from .providers import ProviderError, chat_completion
from .security import require_client_key

app = FastAPI(
    title="Freedom Claude",
    version="0.2.0",
    description="Mobile-first, local-first AI gateway for configured providers.",
)

DASHBOARD_DIR = Path(__file__).resolve().parent.parent / "dashboard"
app.mount("/assets", StaticFiles(directory=DASHBOARD_DIR), name="assets")


class ProviderEnabledRequest(BaseModel):
    enabled: bool


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    model: str | None = None
    messages: list[dict[str, Any]] = Field(min_length=1)
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, gt=0, le=32768)
    stream: bool = False


@app.get("/")
async def dashboard() -> FileResponse:
    return FileResponse(DASHBOARD_DIR / "index.html")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "freedom-claude", "version": "0.2.0"}


@app.get("/api/providers", dependencies=[Depends(require_client_key)])
async def provider_catalog() -> dict[str, Any]:
    config = load_config()
    return {
        "providers": [
            {
                "id": provider_id,
                "model": provider.model,
                "kind": provider.kind,
                "base_url": provider.base_url,
                "enabled": provider.enabled,
                "needs_key": bool(provider.api_key_env),
            }
            for provider_id, provider in config.providers.items()
        ]
    }


@app.post("/api/providers/{provider_id}/enabled", dependencies=[Depends(require_client_key)])
async def update_provider_enabled(
    provider_id: str, request: ProviderEnabledRequest
) -> dict[str, Any]:
    if not os.getenv("FREEDOM_API_KEY", "").strip():
        raise HTTPException(
            status_code=403,
            detail="Set FREEDOM_API_KEY on the server before changing provider settings",
        )
    try:
        config = set_provider_enabled(provider_id, request.enabled)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Unknown provider ID") from exc
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail="Could not update provider configuration") from exc

    provider = config.providers[provider_id]
    return {"id": provider_id, "enabled": provider.enabled}


@app.get("/v1/models", dependencies=[Depends(require_client_key)])
async def models() -> dict[str, Any]:
    config = load_config()
    return {
        "object": "list",
        "data": [
            {"id": provider.model, "object": "model", "owned_by": provider_id}
            for provider_id, provider in config.providers.items()
            if provider.enabled
        ],
    }


@app.post("/v1/chat/completions", dependencies=[Depends(require_client_key)])
async def completions(
    request: ChatRequest,
    x_provider_id: str | None = Header(default=None),
    x_provider_key: str | None = Header(default=None),
    x_model: str | None = Header(default=None),
) -> dict[str, Any]:
    if request.stream:
        raise HTTPException(status_code=400, detail="Streaming is not supported yet; set stream=false")

    config = load_config()
    payload = request.model_dump(exclude_none=True)

    # A dashboard-selected provider is explicit and never silently falls back.
    if x_provider_id:
        provider = config.providers.get(x_provider_id)
        if provider is None:
            raise HTTPException(status_code=400, detail="Unknown provider ID")
        if not provider.enabled:
            raise HTTPException(status_code=403, detail="This provider is disabled in server configuration")
        try:
            return await chat_completion(
                x_provider_id, provider, payload,
                api_key_override=x_provider_key,
                model_override=x_model,
            )
        except ProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    requested_provider = os.getenv("DEFAULT_PROVIDER", "").strip()
    candidates = ([requested_provider] if requested_provider else []) + config.routing.fallback
    candidates = list(dict.fromkeys(candidates))
    if not candidates:
        candidates = list(config.providers)

    last_error: str | None = None
    for provider_id in candidates:
        provider = config.providers.get(provider_id)
        if provider is None or not provider.enabled:
            continue
        try:
            return await chat_completion(provider_id, provider, payload)
        except ProviderError as exc:
            last_error = str(exc)

    detail = last_error or "No enabled provider is configured. Check config/providers.yaml."
    raise HTTPException(status_code=503, detail=detail)
