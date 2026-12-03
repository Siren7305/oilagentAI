from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import GeminiIntegrationState


def make_client(tmp_path):
    return TestClient(
        create_app(
            Settings(
                database_url=f"sqlite:///{tmp_path / 'ai-integrations.db'}",
                internal_api_token="test-internal-token",
                n8n_api_url="https://n8n.example.test/api/v1",
                n8n_api_key="server-only-n8n-api-key",
                gemini_credential_id="REPLACE_GEMINI_CREDENTIAL",
                openai_credential_id="REPLACE_OPENAI_CREDENTIAL",
                groq_credential_id="REPLACE_GROQ_CREDENTIAL",
            )
        )
    )


class SuccessfulProviderAndN8nClient:
    calls: list[dict] = []

    def __init__(self, *args, **kwargs):
        assert kwargs.get("follow_redirects") is False

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def get(self, url, **kwargs):
        self.calls.append({"method": "GET", "url": url, **kwargs})
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"data": [{"id": "gpt-4.1-mini"}, {"id": "openai/gpt-oss-120b"}]},
        )

    async def patch(self, url, **kwargs):
        self.calls.append({"method": "PATCH", "url": url, **kwargs})
        return httpx.Response(200, request=httpx.Request("PATCH", url), json={"id": "updated"})

    async def post(self, url, **kwargs):
        self.calls.append({"method": "POST", "url": url, **kwargs})
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"status": "OK", "message": "Connection successful!"},
        )


@pytest.mark.parametrize(
    ("provider", "credential_id", "model", "api_host"),
    [
        ("openai", "REPLACE_OPENAI_CREDENTIAL", "gpt-4.1-mini", "api.openai.com"),
        ("groq", "REPLACE_GROQ_CREDENTIAL", "openai/gpt-oss-120b", "api.groq.com"),
    ],
)
def test_provider_key_is_validated_installed_in_n8n_and_masked(
    tmp_path,
    monkeypatch,
    provider,
    credential_id,
    model,
    api_host,
):
    raw_key = f"test-{provider}-customer-key-1234567890"
    SuccessfulProviderAndN8nClient.calls = []
    monkeypatch.setattr("app.integrations.providers.httpx.AsyncClient", SuccessfulProviderAndN8nClient)

    with make_client(tmp_path) as client:
        listing = client.get("/api/v1/integrations/ai")
        assert listing.status_code == 200
        assert [item["provider"] for item in listing.json()["providers"]] == [
            "google_gemini",
            "openai",
            "groq",
        ]

        updated = client.put(
            f"/api/v1/integrations/ai/{provider}",
            json={"api_key": raw_key},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["status"] == "verified"
        assert updated.json()["model"] == model
        assert updated.json()["api_key_hint"].endswith("7890")
        assert raw_key not in updated.text

        calls = SuccessfulProviderAndN8nClient.calls
        assert [item["method"] for item in calls] == ["GET", "PATCH", "POST"]
        assert api_host in calls[0]["url"]
        assert calls[0]["headers"] == {"Authorization": f"Bearer {raw_key}"}
        assert calls[1]["url"].endswith(f"/credentials/{credential_id}")
        assert calls[1]["json"] == {"data": {"apiKey": raw_key}, "isPartialData": True}
        assert calls[2]["url"].endswith(f"/credentials/{credential_id}/test")

        with client.app.state.session_factory() as session:
            state = session.get(GeminiIntegrationState, provider)
            assert state is not None
            assert raw_key not in repr(vars(state))

        retest = client.post(f"/api/v1/integrations/ai/{provider}/test")
        assert retest.status_code == 200
        assert retest.json()["status"] == "verified"


def test_unknown_provider_is_rejected_before_any_secret_is_read(tmp_path):
    with make_client(tmp_path) as client:
        response = client.put(
            "/api/v1/integrations/ai/unknown-provider",
            json={"api_key": "test-unknown-provider-key-1234567890"},
        )
        assert response.status_code == 422
