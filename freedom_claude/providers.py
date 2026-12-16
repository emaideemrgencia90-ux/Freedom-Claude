from __future__ import annotations

import os
import re
from typing import Any

import httpx

from .config import ProviderConfig


class ProviderError(RuntimeError):
    pass


def resolve_base_url(provider: ProviderConfig) -> str:
    """Expand environment placeholders in provider URLs without exposing secrets."""
    base_url = os.path.expandvars(provider.base_url)
    if re.search(r"\$\{?[A-Za-z_][A-Za-z0-9_]*\}?", base_url):
        raise ProviderError("A required environment variable in the provider URL is missing")
    return base_url.rstrip("/")


async def chat_completion(
    provider_id: str,
    provider: ProviderConfig,
    payload: dict[str, Any],
    api_key_override: str | None = None,
    model_override: str | None = None,
) -> dict[str, Any]:
    if provider.kind != "openai_compatible":
        raise ProviderError(f"Unsupported provider protocol: {provider.kind}")

    api_key = (api_key_override or "").strip()
    if not api_key and provider.api_key_env:
        api_key = os.getenv(provider.api_key_env, "").strip()
    if provider.api_key_env and not api_key and provider_id != "ollama":
        raise ProviderError(f"Missing API key for {provider_id}. Add it in the mobile dashboard.")

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    request_body = dict(payload)
    request_body["model"] = model_override or payload.get("model") or provider.model
    url = resolve_base_url(provider) + "/chat/completions"

    try:
        async with httpx.AsyncClient(timeout=provider.timeout_seconds) as client:
            response = await client.post(url, headers=headers, json=request_body)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        raise ProviderError(f"{provider_id} returned HTTP {status}. Check the model, key and provider limits.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError(f"{provider_id} request failed: {exc.__class__.__name__}") from exc

    if not isinstance(data, dict) or "choices" not in data:
        raise ProviderError(f"{provider_id} returned an unexpected response")
    return data


async def list_models(
    provider_id: str,
    provider: ProviderConfig,
    api_key_override: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch the model catalog from an OpenAI-compatible provider."""
    if provider.kind != "openai_compatible":
        raise ProviderError(f"Unsupported provider protocol: {provider.kind}")

    api_key = (api_key_override or "").strip()
    if not api_key and provider.api_key_env:
        api_key = os.getenv(provider.api_key_env, "").strip()
    if provider.api_key_env and not api_key and provider_id != "ollama":
        raise ProviderError(f"Missing API key for {provider_id}. Add it in the mobile dashboard.")

    headers = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    url = resolve_base_url(provider) + "/models"
    try:
        async with httpx.AsyncClient(timeout=provider.timeout_seconds) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPStatusError as exc:
        raise ProviderError(
            f"{provider_id} returned HTTP {exc.response.status_code} while listing models."
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError(
            f"{provider_id} model listing failed: {exc.__class__.__name__}"
        ) from exc

    models = data.get("data") if isinstance(data, dict) else None
    if not isinstance(models, list):
        raise ProviderError(f"{provider_id} returned an unexpected model catalog")
    return [
        {"id": item["id"], "object": item.get("object", "model")}
        for item in models
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    ]
