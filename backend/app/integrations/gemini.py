"""The Gemini credential flow: Google verifies the key, n8n stores it.

Gemini keeps its own module because Google's Models API and the ``googlePalmApi``
credential both differ from the OpenAI-compatible providers in
:mod:`providers`; the verification state it writes is the shared one.
"""

from __future__ import annotations

import httpx

from ..config import Settings
from sqlalchemy.orm import Session

from .shared import (
    GEMINI_API_HOST,
    GEMINI_PROVIDER,
    GeminiIntegrationError,
    _credential_url,
    _mask_key,
    _n8n_api_key,
    _n8n_configuration_ready,
)
from .state import record_ai_error, record_ai_verified


async def validate_google_gemini_key(settings: Settings, api_key: str) -> str:
    """Validate the supplied key against Google's real Models API.

    The key is sent in the documented ``x-goog-api-key`` header, never in a
    URL, database row or exception message.
    """

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        f"{settings.gemini_model_name}"
    )
    try:
        async with httpx.AsyncClient(
            timeout=settings.http_timeout_seconds,
            follow_redirects=False,
        ) as client:
            response = await client.get(url, headers={"x-goog-api-key": api_key})
    except httpx.HTTPError as exc:
        raise GeminiIntegrationError("Không kết nối được Google Gemini API.", 502) from exc

    if response.status_code in {401, 403}:
        raise GeminiIntegrationError("Gemini API key không hợp lệ hoặc không có quyền.", 422)
    if response.status_code == 404:
        raise GeminiIntegrationError("Model Gemini cấu hình trên máy chủ không tồn tại.", 502)
    if response.status_code == 429:
        raise GeminiIntegrationError("Gemini API đang giới hạn hạn mức; vui lòng thử lại sau.", 429)
    if response.status_code >= 500:
        raise GeminiIntegrationError("Google Gemini API đang tạm thời không khả dụng.", 502)
    if response.status_code != 200:
        raise GeminiIntegrationError("Google Gemini từ chối yêu cầu xác minh API key.", 422)
    try:
        body = response.json()
    except ValueError as exc:
        raise GeminiIntegrationError("Google Gemini trả về dữ liệu xác minh không hợp lệ.", 502) from exc
    model = str(body.get("name") or "") if isinstance(body, dict) else ""
    if model != settings.gemini_model_name:
        raise GeminiIntegrationError("Google Gemini không xác nhận đúng model đã cấu hình.", 502)
    return model


async def update_n8n_gemini_credential(settings: Settings, api_key: str) -> None:
    headers = {
        "X-N8N-API-KEY": _n8n_api_key(settings),
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(
            timeout=settings.http_timeout_seconds,
            follow_redirects=False,
        ) as client:
            response = await client.patch(
                _credential_url(settings),
                headers=headers,
                # n8n 2.27 validates all required credential properties before
                # applying an `isPartialData` merge.  googlePalmApi therefore
                # requires the canonical host together with the rotated key.
                json={
                    "data": {"host": GEMINI_API_HOST, "apiKey": api_key},
                    "isPartialData": True,
                },
            )
    except httpx.HTTPError as exc:
        raise GeminiIntegrationError("Không kết nối được n8n Credential Store.", 502) from exc
    if response.status_code in {401, 403}:
        raise GeminiIntegrationError("n8n Public API không cho phép cập nhật credential.", 503)
    if response.status_code == 404:
        raise GeminiIntegrationError("Không tìm thấy Gemini credential đã cấu hình trong n8n.", 503)
    if response.status_code not in {200, 204}:
        raise GeminiIntegrationError("n8n không thể cập nhật Gemini credential.", 502)


async def test_n8n_gemini_credential(settings: Settings) -> None:
    headers = {"X-N8N-API-KEY": _n8n_api_key(settings)}
    try:
        async with httpx.AsyncClient(
            timeout=settings.http_timeout_seconds,
            follow_redirects=False,
        ) as client:
            response = await client.post(
                _credential_url(settings, "/test"),
                headers=headers,
            )
    except httpx.HTTPError as exc:
        raise GeminiIntegrationError("Không kết nối được n8n để kiểm tra Gemini credential.", 502) from exc
    if response.status_code in {401, 403}:
        raise GeminiIntegrationError("n8n Public API không cho phép kiểm tra credential.", 503)
    if response.status_code == 404:
        raise GeminiIntegrationError("Không tìm thấy Gemini credential đã cấu hình trong n8n.", 503)
    if response.status_code != 200:
        raise GeminiIntegrationError("n8n không thể kiểm tra Gemini credential.", 502)
    try:
        body = response.json()
    except ValueError as exc:
        raise GeminiIntegrationError("n8n trả về kết quả kiểm tra credential không hợp lệ.", 502) from exc
    if not isinstance(body, dict) or str(body.get("status") or "").lower() not in {
        "ok",
        "success",
    }:
        raise GeminiIntegrationError("Gemini credential trong n8n chưa vượt qua kiểm tra kết nối.", 422)


async def configure_gemini(
    session: Session,
    settings: Settings,
    api_key: str,
) -> dict:
    if not _n8n_configuration_ready(settings):
        message = "Máy chủ chưa cấu hình n8n Public API để cập nhật Gemini credential."
        record_ai_error(session, settings, GEMINI_PROVIDER, message)
        raise GeminiIntegrationError(message, 503)
    try:
        await validate_google_gemini_key(settings, api_key)
        await update_n8n_gemini_credential(settings, api_key)
        await test_n8n_gemini_credential(settings)
    except GeminiIntegrationError as exc:
        record_ai_error(session, settings, GEMINI_PROVIDER, exc.message)
        raise
    return record_ai_verified(session, settings, GEMINI_PROVIDER, _mask_key(api_key))


async def test_configured_gemini(session: Session, settings: Settings) -> dict:
    try:
        await test_n8n_gemini_credential(settings)
    except GeminiIntegrationError as exc:
        record_ai_error(session, settings, GEMINI_PROVIDER, exc.message)
        raise
    return record_ai_verified(session, settings, GEMINI_PROVIDER)
