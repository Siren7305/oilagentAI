"""The assistant endpoint: build context, route to a provider, sanitise the reply."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..chat import answer_with_direct_provider, answer_with_n8n, build_chat_context
from ..config import Settings
from ..dependencies import get_app_settings, get_service
from ..integrations import DIRECT_PROVIDER
from ..schemas import ChatRequest
from ..security import require_public
from ..services import OilService

router = APIRouter()


@router.post("/api/v1/chat", dependencies=[Depends(require_public)])
async def chat(
    request: Request,
    body: ChatRequest,
    service: OilService = Depends(get_service),
    settings: Settings = Depends(get_app_settings),
):
    client_ip = request.client.host if request.client else "unknown"
    request.app.state.rate_limiter.check(client_ip, settings.chat_rate_limit_per_minute)
    context = build_chat_context(body, service)
    if body.provider == DIRECT_PROVIDER:
        return await answer_with_direct_provider(service.session, settings, body, context)

    payload = body.model_dump(mode="json", by_alias=True, exclude_none=True)
    # Client context is advisory only; use values read from the database
    # before forwarding anything to n8n.
    payload["data_context"] = context
    return await answer_with_n8n(service.session, settings, body, context, payload)
