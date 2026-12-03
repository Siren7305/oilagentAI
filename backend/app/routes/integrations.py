"""Provider credential status, configuration and connectivity tests."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import Settings
from ..dependencies import get_app_settings, get_session
from ..integrations import (
    AiIntegrationError,
    DIRECT_CONFIG_ID,
    call_direct_provider,
    GEMINI_PROVIDER,
    ai_status_payload,
    all_ai_statuses,
    configure_ai_provider,
    direct_status_payload,
    record_direct_error,
    test_configured_ai_provider,
    verify_and_store_direct,
)
from ..models import DirectAiConfig
from ..schemas import AiApiKeyUpdate, AiProvider, DirectAiConfigUpdate
from ..security import require_public

router = APIRouter()


@router.get("/api/v1/integrations/ai", dependencies=[Depends(require_public)])
def ai_integrations_status(session: Session = Depends(get_session), settings: Settings = Depends(get_app_settings)):
    return all_ai_statuses(session, settings)


@router.get("/api/v1/integrations/ai/{provider}", dependencies=[Depends(require_public)])
def ai_integration_status(provider: AiProvider, session: Session = Depends(get_session), settings: Settings = Depends(get_app_settings)):
    return ai_status_payload(session, settings, provider)


@router.put("/api/v1/integrations/ai/{provider}", dependencies=[Depends(require_public)])
async def ai_integration_update(
    provider: AiProvider,
    body: AiApiKeyUpdate,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
):
    try:
        return await configure_ai_provider(session, settings, provider, body.api_key.get_secret_value())
    except AiIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/api/v1/integrations/ai/{provider}/test", dependencies=[Depends(require_public)])
async def ai_integration_test(provider: AiProvider, session: Session = Depends(get_session), settings: Settings = Depends(get_app_settings)):
    try:
        return await test_configured_ai_provider(session, settings, provider)
    except AiIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


# customer installations upgraded in place.
@router.get("/api/v1/integrations/gemini", dependencies=[Depends(require_public)])
def gemini_integration_status(session: Session = Depends(get_session), settings: Settings = Depends(get_app_settings)):
    return ai_status_payload(session, settings, GEMINI_PROVIDER)


@router.put("/api/v1/integrations/gemini", dependencies=[Depends(require_public)])
async def gemini_integration_update(
    body: AiApiKeyUpdate,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
):
    try:
        return await configure_ai_provider(session, settings, GEMINI_PROVIDER, body.api_key.get_secret_value())
    except AiIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/api/v1/integrations/gemini/test", dependencies=[Depends(require_public)])
async def gemini_integration_test(session: Session = Depends(get_session), settings: Settings = Depends(get_app_settings)):
    try:
        return await test_configured_ai_provider(session, settings, GEMINI_PROVIDER)
    except AiIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/api/v1/integrations/direct", dependencies=[Depends(require_public)])
def direct_status(session: Session = Depends(get_session)):
    return direct_status_payload(session)


@router.put("/api/v1/integrations/direct", dependencies=[Depends(require_public)])
async def direct_configure(body: DirectAiConfigUpdate, session: Session = Depends(get_session), settings: Settings = Depends(get_app_settings)):
    try:
        return await verify_and_store_direct(
            session,
            body.base_url,
            body.api_key,
            body.model,
            settings.chat_timeout_seconds,
        )
    except AiIntegrationError as exc:
        record_direct_error(session, exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/api/v1/integrations/direct/test", dependencies=[Depends(require_public)])
async def direct_test(session: Session = Depends(get_session), settings: Settings = Depends(get_app_settings)):
    config = session.get(DirectAiConfig, DIRECT_CONFIG_ID)
    if config is None:
        raise HTTPException(status_code=404, detail="Chưa cấu hình endpoint gọi thẳng.")
    try:
        await call_direct_provider(
            config.base_url,
            config.api_key,
            config.model,
            [{"role": "user", "content": "ping"}],
            settings.chat_timeout_seconds,
        )
    except AiIntegrationError as exc:
        record_direct_error(session, exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    config.status = "verified"
    config.last_error = None
    session.commit()
    return direct_status_payload(session)
