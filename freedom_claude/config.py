from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, ValidationError


class ProviderConfig(BaseModel):
    enabled: bool = False
    kind: str = "openai_compatible"
    base_url: str
    api_key_env: str = ""
    model: str
    timeout_seconds: float = Field(default=60, gt=0, le=300)


class RoutingConfig(BaseModel):
    fallback: list[str] = Field(default_factory=list)


class AppConfig(BaseModel):
    providers: dict[str, ProviderConfig]
    routing: RoutingConfig = Field(default_factory=RoutingConfig)


def load_config(path: str | Path | None = None) -> AppConfig:
    config_path = Path(path or os.getenv("FREEDOM_CONFIG", "config/providers.yaml"))
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    raw: dict[str, Any] = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    try:
        return AppConfig.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(f"Invalid provider configuration: {exc}") from exc



def set_provider_enabled(provider_id: str, enabled: bool) -> AppConfig:
    """Change only the enabled flag for an already configured provider."""
    config_path = Path(os.getenv("FREEDOM_CONFIG", "config/providers.yaml"))
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    raw: dict[str, Any] = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    providers = raw.get("providers")
    if not isinstance(providers, dict) or provider_id not in providers:
        raise KeyError(provider_id)
    if not isinstance(providers[provider_id], dict):
        raise ValueError(f"Invalid configuration for provider: {provider_id}")

    providers[provider_id]["enabled"] = enabled
    updated = yaml.safe_dump(raw, allow_unicode=True, sort_keys=False)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=config_path.name + ".", suffix=".tmp", dir=str(config_path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as temporary:
            temporary.write(updated)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_name, config_path)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise
    return load_config(config_path)
