from __future__ import annotations

import os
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
