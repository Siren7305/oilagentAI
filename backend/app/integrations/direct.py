"""Calling an OpenAI-compatible endpoint straight from the backend, bypassing n8n."""

from __future__ import annotations

import httpx

from ..models import DirectAiConfig
from sqlalchemy.orm import Session

from .catalogue import AiIntegrationError
from .shared import _clean_message, _mask_key, _now

DIRECT_PROVIDER = "direct"
DIRECT_CONFIG_ID = "default"


def _direct_chat_url(base_url: str) -> str:
    base = base_url.strip().rstrip("/")
    # Accept both the API root and a full endpoint so users can paste either.
    if base.endswith("/chat/completions"):
        return base
    return f"{base}/chat/completions"


def direct_status_payload(session: Session) -> dict:
    config = session.get(DirectAiConfig, DIRECT_CONFIG_ID)
    if config is None:
        return {
            "provider": DIRECT_PROVIDER,
            "label": "Gọi thẳng API (không qua n8n)",
            "route": "oil_agent_direct_to_provider",
            "configured": False,
            "status": "not_configured",
            "base_url": None,
            "model": None,
            "api_key_hint": None,
            "verified_at": None,
            "last_error": None,
        }
    return {
        "provider": DIRECT_PROVIDER,
        "label": "Gọi thẳng API (không qua n8n)",
        "route": "oil_agent_direct_to_provider",
        "configured": config.status == "verified",
        "status": config.status,
        "base_url": config.base_url,
        "model": config.model,
        "api_key_hint": _mask_key(config.api_key),
        "verified_at": config.verified_at.isoformat() if config.verified_at else None,
        "last_error": config.last_error,
    }


async def call_direct_provider(
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict],
    timeout: float,
) -> str:
    """POST to an OpenAI-compatible /chat/completions and return the reply."""

    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            response = await client.post(
                _direct_chat_url(base_url),
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": 0.2},
            )
    except httpx.HTTPError as exc:
        raise AiIntegrationError(f"Không kết nối được endpoint: {exc}", 502) from exc
    if response.status_code in {401, 403}:
        raise AiIntegrationError("API key bị từ chối bởi nhà cung cấp.", 422)
    if response.status_code == 404:
        raise AiIntegrationError("Endpoint không tồn tại; kiểm tra lại base URL.", 422)
    if response.status_code == 429:
        raise AiIntegrationError("Nhà cung cấp đang giới hạn hạn mức; thử lại sau.", 429)
    if response.status_code >= 500:
        raise AiIntegrationError("Nhà cung cấp tạm thời không khả dụng.", 502)
    if response.status_code != 200:
        detail = response.text[:200]
        raise AiIntegrationError(f"Nhà cung cấp trả về {response.status_code}: {detail}", 422)
    try:
        body = response.json()
        content = body["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise AiIntegrationError("Phản hồi không đúng chuẩn OpenAI chat completions.", 502) from exc
    if not isinstance(content, str) or not content.strip():
        raise AiIntegrationError("Nhà cung cấp trả về nội dung rỗng.", 502)
    return content


async def verify_and_store_direct(
    session: Session,
    base_url: str,
    api_key: str,
    model: str,
    timeout: float,
) -> dict:
    """Send a probe message, then persist the endpoint only if it answers."""

    await call_direct_provider(
        base_url,
        api_key,
        model,
        [{"role": "user", "content": "ping"}],
        timeout,
    )
    config = session.get(DirectAiConfig, DIRECT_CONFIG_ID)
    if config is None:
        config = DirectAiConfig(id=DIRECT_CONFIG_ID, base_url=base_url, model=model, api_key=api_key)
        session.add(config)
    config.base_url = base_url.strip()
    config.model = model.strip()
    config.api_key = api_key
    config.status = "verified"
    config.verified_at = _now()
    config.last_error = None
    config.updated_at = _now()
    session.commit()
    return direct_status_payload(session)


def record_direct_error(session: Session, message: str) -> dict:
    config = session.get(DirectAiConfig, DIRECT_CONFIG_ID)
    if config is not None:
        config.status = "error"
        config.last_error = _clean_message(message)
        config.updated_at = _now()
        session.commit()
    return direct_status_payload(session)
