from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_client(tmp_path):
    return TestClient(
        create_app(
            Settings(
                database_url=f"sqlite:///{tmp_path / 'ai-chat.db'}",
                internal_api_token="test-internal-token",
                n8n_gemini_chat_webhook_url="https://n8n.test/webhook/oil-agent-gemini",
                n8n_openai_chat_webhook_url="https://n8n.test/webhook/oil-agent-openai",
                n8n_groq_chat_webhook_url="https://n8n.test/webhook/oil-agent-groq",
                n8n_webhook_token="test-webhook-token",
            )
        )
    )


@pytest.mark.parametrize(
    ("provider", "route", "model", "execution_id"),
    [
        ("google_gemini", "n8n_gemini", "models/gemini-3.6-flash", "41001"),
        ("openai", "n8n_openai", "gpt-4.1-mini", "41002"),
        ("groq", "n8n_groq", "openai/gpt-oss-120b", "41003"),
    ],
)
def test_chat_routes_to_selected_provider_and_requires_execution_proof(
    tmp_path,
    monkeypatch,
    provider,
    route,
    model,
    execution_id,
):
    captured = {}

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def post(self, url, **kwargs):
            captured["url"] = url
            captured["payload"] = kwargs["json"]
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={
                    "contract_version": "oil-agent-agent-v1",
                    "answer": f"Phản hồi thật từ {provider}",
                    "runtime": {
                        "route": route,
                        "provider": provider,
                        "model": model,
                        "execution_id": execution_id,
                        "workflow_id": f"workflow-{provider}",
                    },
                },
            )

    monkeypatch.setattr("app.n8n.httpx.AsyncClient", FakeAsyncClient)
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/v1/chat",
            json={"question": "Đọc kết quả ba mô hình", "provider": provider},
        )
    assert response.status_code == 200
    body = response.json()
    assert captured["url"].endswith(f"oil-agent-{provider.replace('google_gemini', 'gemini')}")
    assert captured["payload"]["provider"] == provider
    assert body["runtime"] == {
        "route": route,
        "provider": provider,
        "verified": True,
        "contract_version": "oil-agent-agent-v1",
        "model": model,
        "execution_id": execution_id,
        "workflow_id": f"workflow-{provider}",
    }


def test_chat_fails_closed_when_workflow_claims_wrong_provider(tmp_path, monkeypatch):
    class SpoofedAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def post(self, url, **kwargs):
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={
                    "contract_version": "oil-agent-agent-v1",
                    "answer": "This answer must not be trusted",
                    "runtime": {
                        "route": "n8n_gemini",
                        "provider": "google_gemini",
                        "execution_id": "99999",
                    },
                },
            )

    monkeypatch.setattr("app.n8n.httpx.AsyncClient", SpoofedAsyncClient)
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/v1/chat",
            json={"question": "Giá gần nhất là bao nhiêu?", "provider": "openai"},
        )
    assert response.status_code == 200
    assert response.json()["runtime"]["route"] == "local_fallback"
    assert "must not be trusted" not in response.json()["answer"]
