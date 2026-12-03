"""Outbound calls to n8n webhooks.

Shared by the replay trigger and the assistant, so the bearer token travels as
an explicit argument rather than being read from module state.
"""

from __future__ import annotations

import httpx
from fastapi import HTTPException


async def proxy_to_n8n(url: str | None, payload: dict, timeout: float, webhook_token: str) -> dict:
    if not url or not webhook_token:
        raise HTTPException(status_code=503, detail="n8n webhook is not configured")
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {webhook_token}"},
            )
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="n8n webhook failed") from exc
