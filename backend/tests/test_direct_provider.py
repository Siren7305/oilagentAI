from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_client(tmp_path, **overrides):
    values = {
        "database_url": f"sqlite:///{tmp_path / 'direct.db'}",
        "internal_api_token": "test-internal-token",
    }
    values.update(overrides)
    return TestClient(create_app(Settings(**values)))


def openai_reply(text: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": text}}]})


@pytest.fixture
def capture(monkeypatch):
    """Record every outbound call the backend makes to the provider."""
    seen: list[dict] = []

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            seen.append({"url": url, "headers": headers or {}, "json": json or {}})
            return openai_reply("Giá Brent đang đi ngang.")

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    return seen


def test_direct_endpoint_is_configured_verified_and_used_without_n8n(tmp_path, capture):
    with make_client(tmp_path) as client:
        assert client.get("/api/v1/integrations/direct").json()["status"] == "not_configured"

        saved = client.put("/api/v1/integrations/direct", json={
            "base_url": "https://api.groq.com/openai/v1",
            "model": "openai/gpt-oss-120b",
            "api_key": "gsk_secret_value_1234",
        })
        assert saved.status_code == 200, saved.text
        body = saved.json()
        assert body["status"] == "verified"
        assert body["base_url"] == "https://api.groq.com/openai/v1"
        # The raw key must never leave the server; only a masked hint may.
        assert body["api_key_hint"] == "••••••••1234"
        assert "api_key" not in body
        assert "gsk_secret_value_1234" not in saved.text

        # The probe call went straight to the provider, not to any n8n webhook.
        assert capture[0]["url"] == "https://api.groq.com/openai/v1/chat/completions"
        assert capture[0]["headers"]["Authorization"] == "Bearer gsk_secret_value_1234"

        answered = client.post("/api/v1/chat", json={"question": "Brent thế nào?", "provider": "direct"})
        assert answered.status_code == 200, answered.text
        chat = answered.json()
        assert chat["answer"] == "Giá Brent đang đi ngang."
        assert chat["runtime"]["route"] == "oil_agent_direct_to_provider"
        assert chat["runtime"]["provider"] == "direct"
        assert chat["runtime"]["model"] == "openai/gpt-oss-120b"
        assert chat["runtime"]["verified"] is True
        # Server-computed facts are handed to the model as a system message.
        assert capture[-1]["json"]["messages"][0]["role"] == "system"
        assert "DỮ LIỆU" in capture[-1]["json"]["messages"][0]["content"]
        assert capture[-1]["json"]["messages"][-1]["content"] == "Brent thế nào?"


def seed_completed_run(app, matrix: list[dict]) -> str:
    """Một run đã hoàn tất, đủ để build_agent_context đọc được ma trận."""

    from sqlalchemy.orm import Session

    from app.models import WorkbenchDataset, WorkbenchRun

    with Session(app.state.engine) as session:
        dataset = WorkbenchDataset(
            id="d0000000-0000-4000-8000-000000000001",
            filename="market.csv",
            content_hash="hash",
            row_count=400,
            columns_json=["Date", "Brent"],
            records_json=[],
            suggested_mapping_json={"date": "Date", "brent_close": "Brent"},
            quality_json={},
        )
        run = WorkbenchRun(
            id="r0000000-0000-4000-8000-000000000001",
            dataset_id=dataset.id,
            status="completed",
            target="brent",
            champion_model="lightgbm",
            mapping_json=dataset.suggested_mapping_json,
            result_json={
                "display_model": "lightgbm",
                "forecasts": [],
                "model_summary": [],
                "train_test_split": {"metrics": [], "per_horizon_metrics": matrix},
            },
        )
        session.add_all([dataset, run])
        session.commit()
        return run.id


def test_direct_call_ships_the_strategy_playbook_to_the_provider(tmp_path, capture):
    """Luồng gọi thẳng phải gửi đi ma trận theo tầm dự báo và ô đã chấm sẵn."""

    matrix = [
        {"model_name": "logistic_regression", "horizon": 4, "directional_accuracy": 0.5723,
         "balanced_accuracy": 0.5477, "f1_score": 0.3007, "roc_auc": 0.5361,
         "precision": 0.6809, "recall": 0.1928, "specificity": 0.9026, "observations": 166},
        {"model_name": "xgboost", "horizon": 4, "directional_accuracy": 0.5361,
         "balanced_accuracy": 0.5392, "f1_score": 0.5664, "roc_auc": 0.5288,
         "precision": 0.5551, "recall": 0.5783, "specificity": 0.5000, "observations": 166},
        {"model_name": "lightgbm", "horizon": 4, "directional_accuracy": 0.5301,
         "balanced_accuracy": 0.5316, "f1_score": 0.5325, "roc_auc": 0.5194,
         "precision": 0.5416, "recall": 0.5241, "specificity": 0.5390, "observations": 166},
    ]
    with make_client(tmp_path) as client:
        run_id = seed_completed_run(client.app, matrix)
        client.put("/api/v1/integrations/direct", json={
            "base_url": "https://api.groq.com/openai/v1",
            "model": "openai/gpt-oss-120b",
            "api_key": "gsk_secret_value_1234",
        })
        answered = client.post("/api/v1/chat", json={
            "question": "Tôi cần chiến lược phòng vệ rủi ro cho 4 phiên tới (T+4). Đề xuất mô hình nào?",
            "provider": "direct",
            "workbench_run_id": run_id,
        })
        assert answered.status_code == 200, answered.text
        assert answered.json()["runtime"]["route"] == "oil_agent_direct_to_provider"

    system_prompt = capture[-1]["json"]["messages"][0]["content"]
    assert capture[-1]["url"] == "https://api.groq.com/openai/v1/chat/completions"
    # Ba hồ sơ rủi ro và chỉ tiêu quyết định của từng hồ sơ.
    assert "BA KỊCH BẢN CHIẾN LƯỢC" in system_prompt
    assert "Chỉ tiêu chính: specificity" in system_prompt
    assert "Chỉ tiêu chính: recall" in system_prompt
    assert "Chỉ tiêu chính: roc_auc" in system_prompt
    # Số liệu từng tầm dự báo, thứ mà prompt cũ không hề có.
    assert "T+4 logistic_regression" in system_prompt
    assert "Specificity 90,26%" in system_prompt and "Recall 57,83%" in system_prompt
    # Ô thắng đã được backend chấm, để mô hình không tự chọn.
    assert "logistic_regression tại T+4" in system_prompt
    assert "xgboost tại T+4" in system_prompt


def test_direct_chat_falls_back_when_not_configured(tmp_path):
    with make_client(tmp_path) as client:
        answered = client.post("/api/v1/chat", json={"question": "Brent thế nào?", "provider": "direct"})
        assert answered.status_code == 200
        runtime = answered.json()["runtime"]
        assert runtime["route"] == "local_fallback"
        assert runtime["verified"] is False
        # Never configured is reported as such, not as a failure.
        assert client.get("/api/v1/integrations/direct").json()["status"] == "not_configured"


def test_direct_configure_rejects_a_bad_key(tmp_path, monkeypatch):
    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            return httpx.Response(401, json={"error": "invalid api key"})

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    with make_client(tmp_path) as client:
        rejected = client.put("/api/v1/integrations/direct", json={
            "base_url": "https://api.groq.com/openai/v1",
            "model": "openai/gpt-oss-120b",
            "api_key": "gsk_wrong_key_value",
        })
        assert rejected.status_code == 422
        # Nothing is stored when the endpoint refuses the key.
        assert client.get("/api/v1/integrations/direct").json()["status"] == "not_configured"


def test_base_url_accepts_a_full_endpoint_path(tmp_path, capture):
    with make_client(tmp_path) as client:
        client.put("/api/v1/integrations/direct", json={
            "base_url": "http://host.docker.internal:11434/v1/chat/completions",
            "model": "llama3",
            "api_key": "ollama-placeholder",
        })
        # Pasting the full path must not produce a doubled suffix.
        assert capture[0]["url"] == "http://host.docker.internal:11434/v1/chat/completions"
