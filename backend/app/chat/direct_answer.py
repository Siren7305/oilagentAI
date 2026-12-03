"""The direct path: the backend talks to the provider itself, no n8n involved."""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..config import Settings
from ..integrations import (
    AiIntegrationError,
    DIRECT_CONFIG_ID,
    DIRECT_PROVIDER,
    call_direct_provider,
    record_direct_error,
)
from ..models import DirectAiConfig
from ..schemas import ChatRequest
from .context import direct_system_prompt
from .fallback import local_chat_answer
from .responses import chat_response

DIRECT_ROUTE = "oil_agent_direct_to_provider"
FALLBACK_ROUTE = "local_fallback"


def _fallback(context: dict, question: str, error: str | None) -> dict:
    return chat_response(
        local_chat_answer(question, context),
        context,
        fallback=True,
        route=FALLBACK_ROUTE,
        provider=DIRECT_PROVIDER,
        model=None,
        error=error,
    )


def _messages(body: ChatRequest, context: dict) -> list[dict]:
    return [
        {"role": "system", "content": direct_system_prompt(context)},
        *[{"role": item.role, "content": item.content} for item in body.history],
        {"role": "user", "content": body.question},
    ]


async def answer_with_direct_provider(
    session: Session, settings: Settings, body: ChatRequest, context: dict
) -> dict:
    config = session.get(DirectAiConfig, DIRECT_CONFIG_ID)
    if config is None:
        record_direct_error(session, "Chưa cấu hình endpoint gọi thẳng.")
        return _fallback(context, body.question, None)
    try:
        answer = await call_direct_provider(
            config.base_url,
            config.api_key,
            config.model,
            _messages(body, context),
            settings.chat_timeout_seconds,
        )
    except AiIntegrationError as exc:
        record_direct_error(session, exc.message)
        return _fallback(context, body.question, exc.message)
    return chat_response(
        answer,
        context,
        fallback=False,
        route=DIRECT_ROUTE,
        provider=DIRECT_PROVIDER,
        model=config.model,
    )
