"""The stored verification state of every provider: reading it and writing it.

One row per provider holds the last verification result and a masked hint of
the key. Writing that row is identical for every provider; only the status
payload differs, because the original Gemini response shape shipped without the
``label`` field and customer installations still read it.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..config import Settings
from ..models import GeminiIntegrationState

from .catalogue import SUPPORTED_AI_PROVIDERS, provider_definition, n8n_credentials_ready
from .shared import GEMINI_PROVIDER, _clean_message, _now, _state


def gemini_status_payload(session: Session, settings: Settings) -> dict:
    """The original Gemini response shape, kept for installations upgraded in place."""

    state = _state(session, settings)
    return {
        "provider": GEMINI_PROVIDER,
        "route": provider_definition(settings, GEMINI_PROVIDER)["route"],
        "configured": bool(state is not None and state.status == "verified"),
        "status": state.status if state is not None else "not_configured",
        "api_key_hint": state.api_key_hint if state is not None else None,
        "model": settings.gemini_model_name,
        "verified_at": state.verified_at.isoformat() if state is not None and state.verified_at else None,
        "last_error": state.last_error if state is not None else None,
        "can_configure": n8n_credentials_ready(settings, GEMINI_PROVIDER),
    }


def ai_status_payload(session: Session, settings: Settings, provider: str) -> dict:
    if provider == GEMINI_PROVIDER:
        return gemini_status_payload(session, settings)
    definition = provider_definition(settings, provider)
    state = session.get(GeminiIntegrationState, provider)
    if state is not None and state.model != definition["model"]:
        state.model = definition["model"]
        session.commit()
    return {
        "provider": provider,
        "label": definition["label"],
        "route": definition["route"],
        "configured": bool(state is not None and state.status == "verified"),
        "status": state.status if state is not None else "not_configured",
        "api_key_hint": state.api_key_hint if state is not None else None,
        "model": definition["model"],
        "verified_at": state.verified_at.isoformat() if state is not None and state.verified_at else None,
        "last_error": state.last_error if state is not None else None,
        "can_configure": n8n_credentials_ready(settings, provider),
    }


def all_ai_statuses(session: Session, settings: Settings) -> dict:
    return {
        "providers": [ai_status_payload(session, settings, provider) for provider in SUPPORTED_AI_PROVIDERS]
    }


def _row_for(session: Session, settings: Settings, provider: str) -> GeminiIntegrationState:
    definition = provider_definition(settings, provider)
    state = session.get(GeminiIntegrationState, provider)
    if state is None:
        state = GeminiIntegrationState(id=provider, model=definition["model"])
        session.add(state)
    state.model = definition["model"]
    state.updated_at = _now()
    return state


def record_ai_verified(
    session: Session,
    settings: Settings,
    provider: str,
    api_key_hint: str | None = None,
) -> dict:
    state = _row_for(session, settings, provider)
    state.status = "verified"
    state.verified_at = state.updated_at
    state.last_error = None
    if api_key_hint is not None:
        state.api_key_hint = api_key_hint
    session.commit()
    return ai_status_payload(session, settings, provider)


def record_ai_error(session: Session, settings: Settings, provider: str, message: str) -> dict:
    state = _row_for(session, settings, provider)
    state.status = "error"
    state.last_error = _clean_message(message)
    session.commit()
    return ai_status_payload(session, settings, provider)
