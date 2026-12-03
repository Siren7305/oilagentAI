"""Provider integrations.

    shared     ids, the bounded error type, key masking
    catalogue  which providers exist and how to reach their n8n credential
    state      the stored verification state of each provider
    gemini     Google verifies the key, n8n stores it (its own API and type)
    providers  OpenAI and Groq, plus the entry point every provider shares
    direct     an OpenAI-compatible endpoint called straight from the backend
"""

from __future__ import annotations

from .catalogue import (
    AiIntegrationError,
    GROQ_INTEGRATION_ID,
    OPENAI_INTEGRATION_ID,
    SUPPORTED_AI_PROVIDERS,
    provider_runtime,
)
from .direct import (
    DIRECT_CONFIG_ID,
    DIRECT_PROVIDER,
    call_direct_provider,
    direct_status_payload,
    record_direct_error,
    verify_and_store_direct,
)
from .gemini import (
    configure_gemini,
    test_configured_gemini,
    test_n8n_gemini_credential,
    update_n8n_gemini_credential,
    validate_google_gemini_key,
)
from .providers import (
    configure_ai_provider,
    test_configured_ai_provider,
    test_n8n_ai_credential,
    update_n8n_ai_credential,
    validate_ai_key,
)
from .shared import (
    GEMINI_API_HOST,
    GEMINI_INTEGRATION_ID,
    GEMINI_PROVIDER,
    GEMINI_ROUTE,
    GeminiIntegrationError,
)
from .state import ai_status_payload, all_ai_statuses, gemini_status_payload, record_ai_error, record_ai_verified

__all__ = [
    "AiIntegrationError",
    "DIRECT_CONFIG_ID",
    "DIRECT_PROVIDER",
    "GEMINI_API_HOST",
    "GEMINI_INTEGRATION_ID",
    "GEMINI_PROVIDER",
    "GEMINI_ROUTE",
    "GROQ_INTEGRATION_ID",
    "GeminiIntegrationError",
    "OPENAI_INTEGRATION_ID",
    "SUPPORTED_AI_PROVIDERS",
    "ai_status_payload",
    "all_ai_statuses",
    "call_direct_provider",
    "configure_ai_provider",
    "configure_gemini",
    "direct_status_payload",
    "gemini_status_payload",
    "provider_runtime",
    "record_ai_error",
    "record_ai_verified",
    "record_direct_error",
    "test_configured_ai_provider",
    "test_configured_gemini",
    "test_n8n_ai_credential",
    "test_n8n_gemini_credential",
    "update_n8n_ai_credential",
    "update_n8n_gemini_credential",
    "validate_ai_key",
    "validate_google_gemini_key",
    "verify_and_store_direct",
]
