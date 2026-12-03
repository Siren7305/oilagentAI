"""Helpers every provider integration needs: state rows, n8n credential URLs, masking."""

from __future__ import annotations

import re

from ..config import Settings
from ..models import GeminiIntegrationState
from datetime import datetime, timezone
from sqlalchemy.orm import Session


GEMINI_INTEGRATION_ID = "google_gemini"


GEMINI_PROVIDER = "google_gemini"


GEMINI_ROUTE = "oil_agent_to_n8n_to_google_gemini"


GEMINI_API_HOST = "https://generativelanguage.googleapis.com"


class GeminiIntegrationError(RuntimeError):
    """A bounded, user-safe integration failure with an HTTP status."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = _clean_message(message)
        self.status_code = status_code


def _clean_message(value: str) -> str:
    # Only controlled messages should reach this helper.  The extra cleanup
    # prevents multiline/provider payloads from becoming durable metadata.
    compact = re.sub(r"\s+", " ", str(value)).strip()
    return compact[:500] or "Không thể xác minh cấu hình Gemini."


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _n8n_configuration_ready(settings: Settings) -> bool:
    return bool(settings.n8n_api_url and settings.n8n_api_key and settings.gemini_credential_id)


def _n8n_api_key(settings: Settings) -> str:
    if not _n8n_configuration_ready(settings):
        raise GeminiIntegrationError(
            "Máy chủ chưa cấu hình n8n Public API để cập nhật Gemini credential.",
            503,
        )
    assert settings.n8n_api_key is not None
    return settings.n8n_api_key.get_secret_value()


def _credential_url(settings: Settings, suffix: str = "") -> str:
    assert settings.n8n_api_url is not None
    assert settings.gemini_credential_id is not None
    return (
        f"{settings.n8n_api_url.rstrip('/')}/credentials/"
        f"{settings.gemini_credential_id}{suffix}"
    )


def _mask_key(api_key: str) -> str:
    return f"••••••••{api_key[-4:]}"


def _state(session: Session, settings: Settings) -> GeminiIntegrationState | None:
    state = session.get(GeminiIntegrationState, GEMINI_INTEGRATION_ID)
    if state is not None and state.model != settings.gemini_model_name:
        state.model = settings.gemini_model_name
        session.commit()
    return state
