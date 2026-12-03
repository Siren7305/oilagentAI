from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import GeminiIntegrationState


def make_client(tmp_path, **overrides):
    values = {
        "database_url": f"sqlite:///{tmp_path / 'gemini.db'}",
        "internal_api_token": "test-internal-token",
        "n8n_api_url": "https://n8n.example.test/api/v1",
        "n8n_api_key": "server-only-n8n-api-key",
        "gemini_credential_id": "REPLACE_GEMINI_CREDENTIAL",
        "gemini_model_name": "models/gemini-3.6-flash",
    }
    values.update(overrides)
    return TestClient(create_app(Settings(**values)))


class SuccessfulGeminiAndN8nClient:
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
            json={"name": "models/gemini-3.6-flash"},
        )

    async def patch(self, url, **kwargs):
        self.calls.append({"method": "PATCH", "url": url, **kwargs})
        return httpx.Response(
            200,
            request=httpx.Request("PATCH", url),
            json={"id": "REPLACE_GEMINI_CREDENTIAL", "type": "googlePalmApi"},
        )

    async def post(self, url, **kwargs):
        self.calls.append({"method": "POST", "url": url, **kwargs})
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            # n8n 2.27.5 returns `OK`; accepting `success` remains compatible
            # with earlier public-API response variants.
            json={"status": "OK", "message": "Connection successful!"},
        )


def test_gemini_key_is_verified_rotated_and_never_persisted_raw(tmp_path, monkeypatch):
    raw_key = "test-customer-supplied-gemini-key-1234567890"
    SuccessfulGeminiAndN8nClient.calls = []
    monkeypatch.setattr(
        "app.integrations.gemini.httpx.AsyncClient",
        SuccessfulGeminiAndN8nClient,
    )

    with make_client(tmp_path) as client:
        initial = client.get("/api/v1/integrations/gemini")
        assert initial.status_code == 200
        assert initial.json() == {
            "provider": "google_gemini",
            "route": "oil_agent_to_n8n_to_google_gemini",
            "configured": False,
            "status": "not_configured",
            "api_key_hint": None,
            "model": "models/gemini-3.6-flash",
            "verified_at": None,
            "last_error": None,
            "can_configure": True,
        }

        updated = client.put(
            "/api/v1/integrations/gemini",
            json={"api_key": raw_key},
        )
        assert updated.status_code == 200, updated.text
        body = updated.json()
        assert body["configured"] is True
        assert body["status"] == "verified"
        assert body["api_key_hint"] == "••••••••7890"
        assert body["verified_at"]
        assert raw_key not in updated.text

        calls = SuccessfulGeminiAndN8nClient.calls
        assert [call["method"] for call in calls] == ["GET", "PATCH", "POST"]
        assert calls[0]["url"].endswith("/v1beta/models/gemini-3.6-flash")
        assert "key=" not in calls[0]["url"]
        assert calls[0]["headers"] == {"x-goog-api-key": raw_key}
        assert calls[1]["url"].endswith("/credentials/REPLACE_GEMINI_CREDENTIAL")
        assert calls[1]["headers"]["X-N8N-API-KEY"] == "server-only-n8n-api-key"
        assert calls[1]["json"] == {
            "data": {
                "host": "https://generativelanguage.googleapis.com",
                "apiKey": raw_key,
            },
            "isPartialData": True,
        }
        assert calls[2]["url"].endswith(
            "/credentials/REPLACE_GEMINI_CREDENTIAL/test"
        )

        with client.app.state.session_factory() as session:
            state = session.get(GeminiIntegrationState, "google_gemini")
            assert state is not None
            assert state.api_key_hint == "••••••••7890"
            assert raw_key not in repr(vars(state))

        persisted = client.get("/api/v1/integrations/gemini")
        assert persisted.json()["status"] == "verified"
        assert raw_key not in persisted.text

        retested = client.post("/api/v1/integrations/gemini/test")
        assert retested.status_code == 200
        assert retested.json()["status"] == "verified"
        assert SuccessfulGeminiAndN8nClient.calls[-1]["method"] == "POST"


def test_invalid_google_key_never_reaches_n8n_or_error_metadata(tmp_path, monkeypatch):
    raw_key = "test-invalid-customer-gemini-key-1234567890"

    class RejectedGoogleClient:
        calls: list[dict] = []

        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def get(self, url, **kwargs):
            self.calls.append({"method": "GET", "url": url, **kwargs})
            return httpx.Response(403, request=httpx.Request("GET", url), json={})

        async def patch(self, url, **kwargs):  # pragma: no cover - safety assertion
            raise AssertionError("invalid Google key must not be written to n8n")

        async def post(self, url, **kwargs):  # pragma: no cover - safety assertion
            raise AssertionError("invalid Google key must not be tested in n8n")

    monkeypatch.setattr("app.integrations.gemini.httpx.AsyncClient", RejectedGoogleClient)
    with make_client(tmp_path) as client:
        response = client.put(
            "/api/v1/integrations/gemini",
            json={"api_key": raw_key},
        )
        assert response.status_code == 422
        assert raw_key not in response.text

        status = client.get("/api/v1/integrations/gemini")
        body = status.json()
        assert body["configured"] is False
        assert body["status"] == "error"
        assert body["api_key_hint"] is None
        assert body["last_error"] == "Gemini API key không hợp lệ hoặc không có quyền."
        assert raw_key not in status.text
        assert [call["method"] for call in RejectedGoogleClient.calls] == ["GET"]


def test_gemini_configuration_requires_server_side_n8n_api_settings(tmp_path):
    raw_key = "test-customer-supplied-gemini-key-1234567890"
    with make_client(
        tmp_path,
        n8n_api_url=None,
        n8n_api_key=None,
        gemini_credential_id=None,
    ) as client:
        status = client.get("/api/v1/integrations/gemini")
        assert status.json()["can_configure"] is False
        response = client.put(
            "/api/v1/integrations/gemini",
            json={"api_key": raw_key},
        )
        assert response.status_code == 503
        assert raw_key not in response.text
        persisted = client.get("/api/v1/integrations/gemini").json()
        assert persisted["status"] == "error"
        assert raw_key not in str(persisted)
