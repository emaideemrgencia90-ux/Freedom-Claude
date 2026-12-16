from __future__ import annotations

import os
import re
from typing import Any

import httpx

from .config import ProviderConfig


class ProviderError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        retry_after: str | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.retry_after = retry_after

    @property
    def quota_exhausted(self) -> bool:
        return self.error_code in {
            "insufficient_quota",
            "credit_balance_exhausted",
            "project_spend_limit_exceeded",
            "organization_spend_limit_exceeded",
            "billing_hard_limit_reached",
            "quota_exceeded",
            "payment_required",
            "billing_not_active",
            "account_deactivated",
        } or self.status_code == 402

    @property
    def safe_to_try_another_model(self) -> bool:
        """Do not switch models on a generic 429; it may be account-wide."""
        if self.quota_exhausted:
            return False
        if self.status_code == 429:
            return self.error_code in {
                "model_rate_limit_exceeded",
                "rate_limit_exceeded_per_model",
                "model_capacity_exceeded",
            }
        return self.status_code in {404, 408, 500, 502, 503, 504} or self.status_code is None

    @property
    def safe_to_fallback(self) -> bool:
        """Only transient/model-specific failures may trigger another model."""
        if self.quota_exhausted:
            return False
        if "Missing API key" in str(self) or "Unsupported provider protocol" in str(self):
            return False
        if self.status_code == 429:
            return self.safe_to_try_another_model
        return self.status_code in {408, 404, 500, 502, 503, 504} or self.status_code is None


def resolve_base_url(provider: ProviderConfig) -> str:
    """Expand environment placeholders in provider URLs without exposing secrets."""
    base_url = os.path.expandvars(provider.base_url)
    if re.search(r"\$\{?[A-Za-z_][A-Za-z0-9_]*\}?", base_url):
        raise ProviderError("A required environment variable in the provider URL is missing")
    return base_url.rstrip("/")


def _error_details(response: httpx.Response) -> tuple[str | None, str | None]:
    try:
        body = response.json()
    except ValueError:
        return None, None
    if not isinstance(body, dict):
        return None, None
    error = body.get("error", body)
    if not isinstance(error, dict):
        return None, None
    code = error.get("code") or error.get("type")
    message = error.get("message")
    return (str(code) if code is not None else None,
            str(message) if message is not None else None)


def _raise_http_error(provider_id: str, response: httpx.Response, action: str) -> None:
    code, _ = _error_details(response)
    raise ProviderError(
        f"{provider_id} returned HTTP {response.status_code} during {action}.",
        status_code=response.status_code,
        error_code=code,
        retry_after=response.headers.get("Retry-After"),
    )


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
            if response.is_error:
                _raise_http_error(provider_id, response, "chat completion")
            data = response.json()
    except ProviderError:
        raise
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError(
            f"{provider_id} request failed: {exc.__class__.__name__}"
        ) from exc

    if not isinstance(data, dict) or "choices" not in data:
        raise ProviderError(f"{provider_id} returned an unexpected response")
    return data


async def list_models(
    provider_id: str,
    provider: ProviderConfig,
    api_key_override: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch all model IDs exposed by an OpenAI-compatible provider."""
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
            if response.is_error:
                _raise_http_error(provider_id, response, "model discovery")
            data = response.json()
    except ProviderError:
        raise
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
