"""OpenAI and Groq credentials, and the entry points every provider shares.

The two OpenAI-compatible providers verify a key against their own ``/models``
endpoint and then hand it to the n8n credential store. Gemini needs a different
API and a different credential type, so it keeps :mod:`gemini`; the two
``configure``/``test`` functions below are the single door in front of both.
"""

from __future__ import annotations

import httpx

from ..config import Settings
from sqlalchemy.orm import Session

from .catalogue import (
    AiIntegrationError,
    GROQ_INTEGRATION_ID,
    OPENAI_INTEGRATION_ID,
    credential_url,
    n8n_credentials_ready,
    n8n_headers,
    provider_definition,
)
from .gemini import (
    configure_gemini,
    test_configured_gemini,
    test_n8n_gemini_credential,
    update_n8n_gemini_credential,
    validate_google_gemini_key,
)
from .shared import GEMINI_PROVIDER, _mask_key
from .state import record_ai_error, record_ai_verified

OPENAI_COMPATIBLE_BASE_URLS = {
    OPENAI_INTEGRATION_ID: "https://api.openai.com/v1",
    GROQ_INTEGRATION_ID: "https://api.groq.com/openai/v1",
}


async def _validate_openai_compatible_key(settings: Settings, provider: str, api_key: str) -> str:
    definition = provider_definition(settings, provider)
    label = definition["label"]
    url = f"{OPENAI_COMPATIBLE_BASE_URLS[provider]}/models"
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds, follow_redirects=False) as client:
            response = await client.get(url, headers={"Authorization": f"Bearer {api_key}"})
    except httpx.HTTPError as exc:
        raise AiIntegrationError(f"Không kết nối được {label} API.", 502) from exc
    if response.status_code in {401, 403}:
        raise AiIntegrationError(f"{label} API key không hợp lệ hoặc không có quyền.", 422)
    if response.status_code == 429:
        raise AiIntegrationError(f"{label} API đang giới hạn hạn mức; vui lòng thử lại sau.", 429)
    if response.status_code >= 500:
        raise AiIntegrationError(f"{label} API đang tạm thời không khả dụng.", 502)
    if response.status_code != 200:
        raise AiIntegrationError(f"{label} từ chối yêu cầu xác minh API key.", 422)
    try:
        body = response.json()
    except ValueError as exc:
        raise AiIntegrationError(f"{label} trả về dữ liệu xác minh không hợp lệ.", 502) from exc
    models = body.get("data") if isinstance(body, dict) else None
    model_ids = {str(item.get("id")) for item in models or [] if isinstance(item, dict)}
    if definition["model"] not in model_ids:
        raise AiIntegrationError(f"API key hợp lệ nhưng không truy cập được model {definition['model']}.", 422)
    return definition["model"]


async def validate_ai_key(settings: Settings, provider: str, api_key: str) -> str:
    if provider == GEMINI_PROVIDER:
        return await validate_google_gemini_key(settings, api_key)
    return await _validate_openai_compatible_key(settings, provider, api_key)


async def update_n8n_ai_credential(settings: Settings, provider: str, api_key: str) -> None:
    if provider == GEMINI_PROVIDER:
        await update_n8n_gemini_credential(settings, api_key)
        return
    definition = provider_definition(settings, provider)
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds, follow_redirects=False) as client:
            response = await client.patch(
                credential_url(settings, provider),
                headers=n8n_headers(settings, provider, json_body=True),
                json={"data": {"apiKey": api_key}, "isPartialData": True},
            )
    except httpx.HTTPError as exc:
        raise AiIntegrationError("Không kết nối được n8n Credential Store.", 502) from exc
    if response.status_code in {401, 403}:
        raise AiIntegrationError("n8n Public API không cho phép cập nhật credential.", 503)
    if response.status_code == 404:
        raise AiIntegrationError(f"Không tìm thấy credential {definition['label']} trong n8n.", 503)
    if response.status_code not in {200, 204}:
        raise AiIntegrationError(f"n8n không thể cập nhật credential {definition['label']}.", 502)


async def test_n8n_ai_credential(settings: Settings, provider: str) -> None:
    if provider == GEMINI_PROVIDER:
        await test_n8n_gemini_credential(settings)
        return
    definition = provider_definition(settings, provider)
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds, follow_redirects=False) as client:
            response = await client.post(
                credential_url(settings, provider, "/test"),
                headers=n8n_headers(settings, provider),
            )
    except httpx.HTTPError as exc:
        raise AiIntegrationError(f"Không kết nối được n8n để kiểm tra {definition['label']} credential.", 502) from exc
    if response.status_code in {401, 403}:
        raise AiIntegrationError("n8n Public API không cho phép kiểm tra credential.", 503)
    if response.status_code == 404:
        raise AiIntegrationError(f"Không tìm thấy credential {definition['label']} trong n8n.", 503)
    if response.status_code != 200:
        raise AiIntegrationError(f"n8n không thể kiểm tra credential {definition['label']}.", 502)
    try:
        body = response.json()
    except ValueError as exc:
        raise AiIntegrationError("n8n trả về kết quả kiểm tra credential không hợp lệ.", 502) from exc
    if not isinstance(body, dict) or str(body.get("status") or "").lower() not in {"ok", "success"}:
        raise AiIntegrationError(f"Credential {definition['label']} chưa vượt qua kiểm tra kết nối n8n.", 422)


async def configure_ai_provider(session: Session, settings: Settings, provider: str, api_key: str) -> dict:
    """Verify a new key, install it in n8n and record the outcome."""

    if provider == GEMINI_PROVIDER:
        return await configure_gemini(session, settings, api_key)
    if not n8n_credentials_ready(settings, provider):
        label = provider_definition(settings, provider)["label"]
        message = f"Máy chủ chưa cấu hình n8n Public API để cập nhật credential {label}."
        record_ai_error(session, settings, provider, message)
        raise AiIntegrationError(message, 503)
    try:
        await validate_ai_key(settings, provider, api_key)
        await update_n8n_ai_credential(settings, provider, api_key)
        await test_n8n_ai_credential(settings, provider)
    except AiIntegrationError as exc:
        record_ai_error(session, settings, provider, exc.message)
        raise
    return record_ai_verified(session, settings, provider, _mask_key(api_key))


async def test_configured_ai_provider(session: Session, settings: Settings, provider: str) -> dict:
    """Re-test the key already stored in n8n, without asking for a new one."""

    if provider == GEMINI_PROVIDER:
        return await test_configured_gemini(session, settings)
    try:
        await test_n8n_ai_credential(settings, provider)
    except AiIntegrationError as exc:
        record_ai_error(session, settings, provider, exc.message)
        raise
    return record_ai_verified(session, settings, provider)
