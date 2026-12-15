from __future__ import annotations

import os
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .config import load_config
from .providers import ProviderError, chat_completion
from .security import require_client_key

app = FastAPI(
    title="Freedom Claude",
    version="0.1.0",
    description="Local-first gateway for configured OpenAI-compatible AI providers.",
)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    model: str | None = None
    messages: list[dict[str, Any]] = Field(min_length=1)
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, gt=0, le=32768)
    stream: bool = False


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "freedom-claude"}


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
async def completions(request: ChatRequest) -> dict[str, Any]:
    if request.stream:
        raise HTTPException(status_code=400, detail="Streaming is not supported yet; set stream=false")

    config = load_config()
    requested_provider = os.getenv("DEFAULT_PROVIDER", "").strip()
    candidates = ([requested_provider] if requested_provider else []) + config.routing.fallback
    # Preserve order while removing duplicates.
    candidates = list(dict.fromkeys(candidates))
    if not candidates:
        candidates = list(config.providers)

    payload = request.model_dump(exclude_none=True)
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
