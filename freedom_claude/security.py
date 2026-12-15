from __future__ import annotations

import hmac
import os

from fastapi import Header, HTTPException


async def require_client_key(authorization: str | None = Header(default=None)) -> None:
    expected = os.getenv("FREEDOM_API_KEY", "").strip()
    if not expected:
        return
    scheme, _, supplied = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing gateway API key")
