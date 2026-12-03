from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_client(tmp_path, **overrides):
    values = {
        "database_url": f"sqlite:///{tmp_path / 'api.db'}",
        "internal_api_token": "test-internal-token",
    }
    values.update(overrides)
    return TestClient(create_app(Settings(**values)))


def test_health_and_internal_bearer_auth(tmp_path):
    with make_client(tmp_path) as client:
        assert client.get("/health").status_code == 200
        denied = client.get("/internal/v1/tools/latest-forecast")
        assert denied.status_code == 401
        allowed = client.get(
            "/internal/v1/tools/latest-forecast",
            headers={"Authorization": "Bearer test-internal-token"},
        )
        assert allowed.status_code == 200
        assert allowed.json() == {"status": "no_data", "mode": "live", "benchmark": "brent"}


def test_tool_query_contracts_are_validated_and_preserved(tmp_path):
    with make_client(tmp_path) as client:
        headers = {"Authorization": "Bearer test-internal-token"}
        replay = client.get(
            "/internal/v1/tools/latest-forecast?mode=replay&benchmark=brent",
            headers=headers,
        )
        assert replay.status_code == 200
        assert replay.json() == {"status": "no_data", "mode": "replay", "benchmark": "brent"}

        wti_metrics = client.get(
            "/internal/v1/tools/model-metrics?mode=replay&benchmark=wti",
            headers=headers,
        )
        assert wti_metrics.status_code == 200
        assert wti_metrics.json() == {
            "status": "no_data",
            "mode": "replay",
            "benchmark": "wti",
            "metrics": [],
        }

        wti_features = client.get(
            "/internal/v1/tools/feature-summary?benchmark=wti&as_of=2026-06-26",
            headers=headers,
        )
        assert wti_features.status_code == 200
        assert wti_features.json()["status"] == "no_data"

        assert client.get(
            "/internal/v1/tools/news-context?limit=11",
            headers=headers,
        ).status_code == 422


def test_optional_public_basic_auth_and_empty_dashboard_contract(tmp_path):
    with make_client(tmp_path, basic_auth_user="viewer", basic_auth_password="secret") as client:
        assert client.get("/api/v1/dashboard?mode=live").status_code == 401
        response = client.get("/api/v1/dashboard?mode=live", auth=("viewer", "secret"))
        assert response.status_code == 200
        body = response.json()
        assert set(body) == {
            "meta", "kpis", "series", "timeline", "metrics", "forecast_summary", "latest_run"
        }
        assert body["series"] == []
        assert body["kpis"]["latest_actual"] is None
        assert body["forecast_summary"] is None


def test_internal_contract_validation_and_replay_proxy_guard(tmp_path):
    with make_client(tmp_path) as client:
        headers = {"Authorization": "Bearer test-internal-token"}
        forecast = client.post(
            "/internal/v1/forecast",
            headers=headers,
            json={"mode": "live", "as_of_date": "2026-06-26"},
        )
        assert forecast.status_code == 422
        invalid_horizon = client.post(
            "/internal/v1/forecast",
            headers=headers,
            json={"mode": "live", "as_of_date": "2026-06-26", "horizon": 6},
        )
        assert invalid_horizon.status_code == 422
        replay = client.post("/api/v1/replay", json={})
        assert replay.status_code == 503


def test_ingest_accepts_n8n_single_benchmark_aliases(tmp_path, monkeypatch):
    with make_client(tmp_path) as client:
        monkeypatch.setattr(
            "app.eia.EIAClient.fetch",
            lambda self, benchmark, start, end: [
                {
                    "benchmark": benchmark,
                    "trade_date": start,
                    "close": 70.0,
                    "source": "EIA test adapter",
                }
            ],
        )
        response = client.post(
            "/internal/v1/ingest",
            headers={"Authorization": "Bearer test-internal-token"},
            json={"benchmark": "brent", "start_date": "2026-06-26", "end_date": "2026-06-26"},
        )
        assert response.status_code == 200
        assert response.json()["benchmarks"] == ["brent"]
        assert response.json()["new_rows"] == 1
        assert response.json()["new_rows_by_benchmark"] == {"brent": 1}
        assert response.json()["latest_dates"] == {"brent": "2026-06-26"}


def test_ingest_latest_date_prefers_brent_when_wti_is_ahead(tmp_path):
    with make_client(tmp_path) as client:
        payload = {
            "rows": {
                "brent": [
                    {
                        "trade_date": "2026-06-26",
                        "close": 71.0,
                        "source": "EIA test adapter",
                    }
                ],
                "wti": [
                    {
                        "trade_date": "2026-06-29",
                        "close": 68.0,
                        "source": "EIA test adapter",
                    }
                ],
            }
        }
        headers = {"Authorization": "Bearer test-internal-token"}
        response = client.post("/internal/v1/ingest", headers=headers, json=payload)
        assert response.status_code == 200
        body = response.json()
        assert body["latest_date"] == "2026-06-26"
        assert body["latest_dates"] == {
            "brent": "2026-06-26",
            "wti": "2026-06-29",
        }
        assert body["new_rows_by_benchmark"] == {"brent": 1, "wti": 1}

        repeated = client.post("/internal/v1/ingest", headers=headers, json=payload)
        assert repeated.status_code == 200
        assert repeated.json()["status"] == "no_new_data"
        assert repeated.json()["new_rows_by_benchmark"] == {"brent": 0, "wti": 0}


def test_chat_uses_backend_as_of_and_filters_agent_citations(tmp_path, monkeypatch):
    forwarded = {}

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def post(self, url, **kwargs):
            forwarded.update(kwargs["json"])
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={
                    "contract_version": "oil-agent-agent-v1",
                    "answer": "Chưa đủ bằng chứng để kết luận nguyên nhân biến động.",
                    "as_of": "2099-01-01",
                    "benchmark": "wti",
                    "citations": [
                        {"title": "Nguồn hợp lệ", "url": "https://example.com/oil"},
                        {"title": "URL không hợp lệ", "url": "javascript:alert(1)"},
                    ],
                    "report_sections": [
                        {"title": "Tóm tắt", "content": "Số liệu được đọc từ backend."},
                        {"title": "", "content": "Không có tiêu đề nên bị loại."},
                    ],
                    "action": {"action_id": "00000000-0000-0000-0000-000000000000"},
                    "error": {"unsafe": "object is converted to bounded text"},
                    "trace_id": "oil-agent:test-001",
                    "runtime": {
                        "route": "n8n_gemini",
                        "provider": "google_gemini",
                        "model": "models/gemini-3.6-flash",
                        "execution_id": "32101",
                        "workflow_id": "OilAgentGeminiV1",
                    },
                },
            )

    monkeypatch.setattr("app.n8n.httpx.AsyncClient", FakeAsyncClient)
    with make_client(
        tmp_path,
        n8n_chat_webhook_url="https://n8n.example.test/webhook/oil-agent-gemini",
        n8n_webhook_token="test-webhook-token",
    ) as client:
        client.post(
            "/internal/v1/ingest",
            headers={"Authorization": "Bearer test-internal-token"},
            json={
                "rows": {
                    "brent": [
                        {
                            "trade_date": "2026-06-26",
                            "close": 71.59,
                            "source": "EIA test adapter",
                        }
                    ]
                }
            },
        )
        response = client.post(
            "/api/v1/chat",
            json={
                "question": "Ngày dữ liệu đó là ngày nào?",
                "mode": "live",
                "benchmark": "brent",
                "session_id": "oilchat_test_123",
                "history": [
                    {"role": "user", "content": "Vì sao Brent biến động?"},
                    {"role": "assistant", "content": "Giá đã giảm trong cửa sổ dữ liệu."},
                ],
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["as_of"] == "2026-06-26"
        assert body["benchmark"] == "brent"
        assert body["citations"] == [{"title": "Nguồn hợp lệ", "url": "https://example.com/oil"}]
        assert body["report_sections"] == [
            {"title": "Tóm tắt", "content": "Số liệu được đọc từ backend."}
        ]
        assert body["action"] is None
        assert body["error"]["code"] == "agent_error"
        assert len(body["error"]["message"]) <= 500
        assert body["trace_id"] == "oil-agent:test-001"
        assert body["runtime"] == {
            "route": "n8n_gemini",
            "provider": "google_gemini",
            "verified": True,
            "contract_version": "oil-agent-agent-v1",
            "model": "models/gemini-3.6-flash",
            "execution_id": "32101",
            "workflow_id": "OilAgentGeminiV1",
        }
        assert body["disclaimer"] == "Thông tin chỉ nhằm mục đích tham khảo, không phải tư vấn đầu tư."
        assert forwarded["session_id"] == "oilchat_test_123"
        assert forwarded["history"] == [
            {"role": "user", "content": "Vì sao Brent biến động?"},
            {"role": "assistant", "content": "Giá đã giảm trong cửa sổ dữ liệu."},
        ]
        assert forwarded["data_context"]["latest_actual"] == 71.59
        assert forwarded["data_context"]["as_of"] == "2026-06-26"


def test_chat_rejects_unversioned_legacy_agent_response(tmp_path, monkeypatch):
    class FakeLegacyAsyncClient:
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
                    "answer": "Run có weekday và return_mean_20.",
                    "trace_id": "legacy-unverified",
                },
            )

    monkeypatch.setattr("app.n8n.httpx.AsyncClient", FakeLegacyAsyncClient)
    with make_client(
        tmp_path,
        n8n_chat_webhook_url="https://n8n.example.test/webhook/legacy-oil-agent",
        n8n_webhook_token="test-webhook-token",
    ) as client:
        response = client.post(
            "/api/v1/chat",
            json={
                "question": "Run đã trích biến gì và tạo đặc trưng nào?",
                "mode": "live",
                "benchmark": "brent",
                "session_id": "legacy_contract_test",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert "weekday" not in body["answer"]
    assert "Chưa có feature manifest" in body["answer"]
    assert body["trace_id"] is None
    assert body["runtime"] == {
        "route": "local_fallback",
        "provider": "local_deterministic",
        "verified": False,
        "contract_version": None,
        "model": None,
        "execution_id": None,
        "workflow_id": None,
    }
    assert "câu trả lời dự phòng tại API" in body["source"]


def test_market_refresh_is_bounded_and_builds_five_session_forecast(tmp_path, monkeypatch):
    captured = {}

    def fake_fetch(self, benchmark, start, end):
        captured[benchmark] = (start, end)
        return [{
            "benchmark": benchmark,
            "trade_date": end,
            "close": 81.25,
            "source": "EIA test adapter",
        }]

    monkeypatch.setattr("app.eia.EIAClient.fetch", fake_fetch)
    monkeypatch.setattr(
        "app.services.OilService.forecast",
        lambda self, mode, as_of_date, target_date=None, batch_id=None, horizon=1, benchmark="brent": {
            "status": "forecasted",
            "horizon": horizon,
            "target_dates": [as_of_date.isoformat()],
        },
    )
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/v1/market/refresh",
            json={"benchmarks": ["brent"], "lookback_days": 3, "run_forecast": True},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["lookback_days"] == 3
        assert body["forecasts"][0]["horizon"] == 5
        assert (captured["brent"][1] - captured["brent"][0]).days == 3


def test_chat_falls_back_to_database_context_without_n8n(tmp_path):
    with make_client(tmp_path) as client:
        response = client.post(
            "/internal/v1/ingest",
            headers={"Authorization": "Bearer test-internal-token"},
            json={
                "rows": {
                    "brent": [
                        {
                            "trade_date": "2026-06-26",
                            "close": 73.4,
                            "source": "EIA test adapter",
                        }
                    ]
                }
            },
        )
        assert response.status_code == 200
        chat = client.post("/api/v1/chat", json={"question": "Giá gần nhất là bao nhiêu?"})
        assert chat.status_code == 200
        body = chat.json()
        assert "73.40" in body["answer"]
        assert "câu trả lời dự phòng" in body["source"]
        assert body["runtime"]["route"] == "local_fallback"
        assert body["runtime"]["verified"] is False
