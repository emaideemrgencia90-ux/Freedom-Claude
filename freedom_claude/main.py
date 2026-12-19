from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field

from .config import load_config, set_provider_enabled
from .providers import ProviderError, chat_completion, list_models
from .security import require_client_key
from .titan import router as titan_router

app = FastAPI(
    title="TITAN AI · Freedom Claude",
    version="0.5.0",
    description="Mobile-first, local-first AI gateway for configured providers.",
)
app.include_router(titan_router)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
# Load local secrets/configuration before any route reads os.environ.
# Existing process environment variables take precedence over .env values.
load_dotenv(PROJECT_ROOT / ".env", override=False)

DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
app.mount("/assets", StaticFiles(directory=DASHBOARD_DIR), name="assets")

# Process-local round-robin state. This balances requests, not token quotas.
_routing_lock = threading.Lock()
_routing_index = 0


def _candidate_order(candidates: list[str]) -> list[str]:
    """Rotate the first-choice provider while preserving fallback order."""
    global _routing_index
    unique = list(dict.fromkeys(candidates))
    if len(unique) < 2:
        return unique
    with _routing_lock:
        start = _routing_index % len(unique)
        _routing_index += 1
    return unique[start:] + unique[:start]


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
    return {"status": "ok", "service": "freedom-claude", "version": "0.5.0"}


@app.get("/api/providers", dependencies=[Depends(require_client_key)])
async def provider_catalog() -> dict[str, Any]:
    config = load_config()
    return {
        "providers": [
            {
                "id": provider_id,
                "model": provider.model,
                "kind": provider.kind,
                "enabled": provider.enabled,
                "needs_key": bool(provider.api_key_env) and provider_id != "ollama",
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


@app.get("/api/providers/{provider_id}/models", dependencies=[Depends(require_client_key)])
async def discover_provider_models(
    provider_id: str,
    x_provider_key: str | None = Header(default=None),
) -> dict[str, Any]:
    config = load_config()
    provider = config.providers.get(provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Unknown provider ID")
    if not provider.enabled:
        raise HTTPException(status_code=403, detail="This provider is disabled in server configuration")
    try:
        models = await list_models(provider_id, provider, api_key_override=x_provider_key)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"provider": provider_id, "data": models}


def _diagnostic_failure(exc: ProviderError) -> dict[str, str]:
    """Return a safe, actionable status without exposing provider response bodies."""
    if "Missing API key" in str(exc):
        return {"status": "missing_key", "message": "Chave de API ausente. Informe a chave deste provedor no painel."}
    if exc.quota_exhausted:
        return {"status": "billing_limit", "message": "O provedor informou que a cota de cobrança/créditos está esgotada. Verifique a conta no site oficial."}
    if exc.status_code in {401, 403}:
        return {"status": "invalid_credentials", "message": "O provedor recusou a chave ou não autorizou o acesso. Confira a chave e as permissões."}
    if exc.status_code == 429:
        return {"status": "rate_limited", "message": "O provedor aplicou um limite temporário de requisições. Aguarde e tente novamente."}
    if exc.status_code == 404:
        return {"status": "catalog_unavailable", "message": "O endpoint de catálogo /models não foi encontrado. O chat ainda pode funcionar se você informar o ID exato do modelo."}
    if exc.status_code is None:
        return {"status": "network_error", "message": "Não foi possível alcançar o provedor. Verifique a conexão e o endereço configurado."}
    if exc.status_code >= 500:
        return {"status": "provider_unavailable", "message": "O serviço do provedor está indisponível ou apresentou erro interno. Tente novamente mais tarde."}
    return {"status": "provider_error", "message": "O provedor rejeitou a consulta de diagnóstico. Confira a configuração e a documentação oficial."}


@app.get("/api/providers/{provider_id}/diagnostics", dependencies=[Depends(require_client_key)])
async def diagnose_provider(
    provider_id: str,
    x_provider_key: str | None = Header(default=None),
) -> dict[str, Any]:
    """Check provider access using only its model-catalog endpoint (no chat prompt)."""
    config = load_config()
    provider = config.providers.get(provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Unknown provider ID")
    if not provider.enabled:
        raise HTTPException(status_code=403, detail="This provider is disabled in server configuration")

    try:
        discovered = await list_models(provider_id, provider, api_key_override=x_provider_key)
    except ProviderError as exc:
        return {
            "provider": provider_id,
            **_diagnostic_failure(exc),
            "model_count": 0,
            "models": [],
        }

    model_ids = list(dict.fromkeys(
        item["id"] for item in discovered
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    ))
    return {
        "provider": provider_id,
        "status": "ok",
        "message": "Conexão confirmada pelo catálogo de modelos. Nenhuma mensagem de chat foi enviada.",
        "model_count": len(model_ids),
        "models": model_ids[:5],
    }


@app.get("/v1/models", dependencies=[Depends(require_client_key)])
async def models() -> dict[str, Any]:
    """Expose discovered model IDs, namespaced by provider."""
    config = load_config()
    catalog: list[dict[str, str]] = []
    for provider_id, provider in config.providers.items():
        if not provider.enabled:
            continue
        try:
            discovered = await list_models(provider_id, provider)
            model_ids = [item["id"] for item in discovered if isinstance(item.get("id"), str)]
        except ProviderError:
            model_ids = []
        if provider.model not in model_ids:
            model_ids.insert(0, provider.model)
        for model_id in dict.fromkeys(model_ids):
            catalog.append({"id": provider_id + "/" + model_id, "object": "model", "owned_by": provider_id})
    return {"object": "list", "data": catalog}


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

    # Provider-prefixed model IDs from /v1/models select that provider and model.
    if not x_provider_id:
        requested = (x_model or payload.get("model") or "").strip()
        if "/" in requested:
            possible_provider, model_id = requested.split("/", 1)
            if possible_provider in config.providers and model_id:
                x_provider_id = possible_provider
                x_model = model_id
                payload["model"] = model_id

    # Explicit selection is honored exactly; it never silently switches providers.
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
    if not candidates:
        candidates = list(config.providers)
    last_error: str | None = None
    attempted = False
    requested_model = (x_model or payload.get("model") or "").strip()
    auto_model = not requested_model or requested_model.lower() == "auto"
    if auto_model:
        payload.pop("model", None)
    try:
        max_model_attempts = max(1, min(50, int(os.getenv("FREEDOM_MAX_MODEL_ATTEMPTS", "10"))))
    except ValueError:
        max_model_attempts = 10

    # Automatic mode tries each provider's configured model first. If the
    # failure is temporary/model-specific, discover that provider's real
    # catalog and try additional model IDs, bounded to avoid request storms.
    for provider_id in _candidate_order(candidates):
        provider = config.providers.get(provider_id)
        if provider is None or not provider.enabled:
            continue
        attempted = True
        first_model = None if auto_model else requested_model
        try:
            return await chat_completion(
                provider_id, provider, payload, model_override=first_model
            )
        except ProviderError as exc:
            last_error = str(exc)
            if exc.quota_exhausted:
                break
            if not exc.safe_to_fallback:
                break
            if not exc.safe_to_try_another_model:
                break

        try:
            discovered = await list_models(provider_id, provider)
        except ProviderError as exc:
            last_error = f"{last_error} Model discovery unavailable: {exc}"
            continue

        model_ids = [item["id"] for item in discovered if isinstance(item.get("id"), str)]
        preferred = provider.model if auto_model else requested_model
        ordered_models = [mid for mid in model_ids if mid != preferred]
        for model_id in ordered_models[:max_model_attempts]:
            if not model_id:
                continue
            try:
                return await chat_completion(
                    provider_id, provider, payload, model_override=model_id
                )
            except ProviderError as exc:
                last_error = str(exc)
                if exc.quota_exhausted:
                    raise HTTPException(status_code=503, detail=str(exc)) from exc
                if not exc.safe_to_fallback:
                    break


    detail = last_error or (
        "No enabled provider is configured." if not attempted
        else "All configured providers failed."
    )
    raise HTTPException(status_code=503, detail=detail)
