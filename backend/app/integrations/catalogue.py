"""Which providers exist, and what each one needs to reach its n8n workflow."""

from __future__ import annotations

from ..config import Settings

from .shared import GEMINI_PROVIDER, GEMINI_ROUTE, GeminiIntegrationError

OPENAI_INTEGRATION_ID = "openai"
GROQ_INTEGRATION_ID = "groq"
SUPPORTED_AI_PROVIDERS = (GEMINI_PROVIDER, OPENAI_INTEGRATION_ID, GROQ_INTEGRATION_ID)

AiIntegrationError = GeminiIntegrationError


def provider_definition(settings: Settings, provider: str) -> dict:
    definitions = {
        GEMINI_PROVIDER: {
            "provider": GEMINI_PROVIDER,
            "label": "Google Gemini",
            "route": GEMINI_ROUTE,
            "runtime_route": "n8n_gemini",
            "model": settings.gemini_model_name,
            "credential_id": settings.gemini_credential_id,
            "credential_type": "googlePalmApi",
            "webhook_url": settings.n8n_gemini_chat_webhook_url or settings.n8n_chat_webhook_url,
        },
        OPENAI_INTEGRATION_ID: {
            "provider": OPENAI_INTEGRATION_ID,
            "label": "OpenAI",
            "route": "oil_agent_to_n8n_to_openai",
            "runtime_route": "n8n_openai",
            "model": settings.openai_model_name,
            "credential_id": settings.openai_credential_id,
            "credential_type": "openAiApi",
            "webhook_url": settings.n8n_openai_chat_webhook_url,
        },
        GROQ_INTEGRATION_ID: {
            "provider": GROQ_INTEGRATION_ID,
            "label": "Groq",
            "route": "oil_agent_to_n8n_to_groq",
            "runtime_route": "n8n_groq",
            "model": settings.groq_model_name,
            "credential_id": settings.groq_credential_id,
            "credential_type": "groqApi",
            "webhook_url": settings.n8n_groq_chat_webhook_url,
        },
    }
    try:
        return definitions[provider]
    except KeyError as exc:
        raise AiIntegrationError("Nhà cung cấp AI không được hỗ trợ.", 404) from exc


def provider_runtime(settings: Settings, provider: str) -> dict:
    definition = provider_definition(settings, provider)
    return {
        "provider": definition["provider"],
        "route": definition["runtime_route"],
        "model": definition["model"],
        "webhook_url": definition["webhook_url"],
    }


def n8n_credentials_ready(settings: Settings, provider: str) -> bool:
    definition = provider_definition(settings, provider)
    return bool(settings.n8n_api_url and settings.n8n_api_key and definition["credential_id"])


def n8n_headers(settings: Settings, provider: str, *, json_body: bool = False) -> dict[str, str]:
    if not n8n_credentials_ready(settings, provider):
        label = provider_definition(settings, provider)["label"]
        raise AiIntegrationError(
            f"Máy chủ chưa cấu hình n8n Public API để cập nhật credential {label}.",
            503,
        )
    assert settings.n8n_api_key is not None
    headers = {"X-N8N-API-KEY": settings.n8n_api_key.get_secret_value()}
    if json_body:
        headers["Content-Type"] = "application/json"
    return headers


def credential_url(settings: Settings, provider: str, suffix: str = "") -> str:
    definition = provider_definition(settings, provider)
    assert settings.n8n_api_url is not None
    assert definition["credential_id"] is not None
    return f"{settings.n8n_api_url.rstrip('/')}/credentials/{definition['credential_id']}{suffix}"
