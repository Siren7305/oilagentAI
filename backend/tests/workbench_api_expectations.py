"""What the HTTP surface must say about a completed run.

Reading it back, exporting it, handing it to the agent, and the proposal
lifecycle that publishes another model.
"""

from __future__ import annotations

import re

from workbench_client import INTERNAL_TOKEN
from workbench_payload_expectations import MODEL_NAMES

INTERNAL_HEADERS = {"Authorization": f"Bearer {INTERNAL_TOKEN}"}


def expect_schema_contract(client) -> None:
    schema = client.get("/api/v1/workbench/schema")
    assert schema.status_code == 200
    body = schema.json()
    assert body["security"] == {"remote_urls_accepted": False}
    assert body["model_ranking"] is None
    assert body["default_display_model"] == "logistic_regression"
    assert body["config_defaults"]["train_ratio"] == 0.7
    assert body["config_defaults"]["validation_ratio"] == 0.15
    assert body["config_defaults"]["test_ratio"] == 0.15


def expect_run_is_readable(client, result: dict, preview_body: dict) -> None:
    """The run, the listing, the active pointer and the dataset all agree."""

    run_id = result["run_id"]
    detail = client.get(f"/api/v1/workbench/runs/{run_id}")
    assert detail.status_code == 200
    assert detail.json()["forecasts"] == result["forecasts"]
    listing = client.get("/api/v1/workbench/runs")
    assert listing.status_code == 200
    assert listing.json()["runs"][0]["run_id"] == run_id
    active = client.get("/api/v1/workbench/active?target=brent")
    assert active.status_code == 200
    assert active.json()["run_id"] == run_id
    assert active.json()["dataset_summary"]["dataset_id"] == preview_body["dataset_id"]
    assert active.json()["dataset_summary"]["columns"] == preview_body["columns"]
    assert active.json()["dataset_summary"]["suggested_mapping"] == preview_body["suggested_mapping"]
    assert active.json()["mapping"] == preview_body["suggested_mapping"]
    assert active.json()["config"]["train_ratio"] == 0.7
    dataset_summary = client.get(f"/api/v1/workbench/datasets/{preview_body['dataset_id']}")
    assert dataset_summary.status_code == 200
    assert dataset_summary.json()["dataset_hash"] == preview_body["dataset_hash"]
    assert dataset_summary.json()["preview"] == preview_body["preview"]
    assert client.get("/api/v1/workbench/active?target=wti").json() == {
        "status": "empty",
        "target": "wti",
    }


def expect_exports(client, run_id: str, split: dict) -> None:
    json_export = client.get(f"/api/v1/workbench/runs/{run_id}/export?format=json")
    assert json_export.status_code == 200
    assert json_export.json()["run_id"] == run_id
    csv_export = client.get(f"/api/v1/workbench/runs/{run_id}/export?format=csv")
    assert csv_export.status_code == 200
    assert "probability_logistic_regression" in csv_export.text
    assert "predicted_price_lightgbm" in csv_export.text
    html_export = client.get(f"/api/v1/workbench/runs/{run_id}/export?format=html")
    assert html_export.status_code == 200
    assert "Báo cáo dự báo xu hướng giá dầu" in html_export.text
    assert "Tóm tắt điều hành" in html_export.text
    assert "Dấu vết dữ liệu" in html_export.text
    assert "Biến được trích và đặc trưng được tạo" in html_export.text
    assert "<svg" in html_export.text
    expect_printable_report(html_export.text, split)


def expect_printable_report(report_html: str, split: dict) -> None:
    """Báo cáo in phải mang đủ các mục của trang Huấn luyện & backtest, kể cả
    phần vẽ: các biểu đồ ECharts được dựng lại thành SVG tĩnh để in ra PDF."""

    assert "a. Thống kê mô tả và phân phối của dữ liệu gốc" in report_html
    assert "a.3. Kiểm định phân phối chuẩn của biến gốc" in report_html
    assert "b. Thống kê mô tả và phân phối của biến đặc trưng" in report_html
    assert "Ma trận tương quan các biến đặc trưng" in report_html
    assert "VIF (Variance Inflation Factor)" in report_html
    assert "c. Kết quả mô hình theo từng phiên dự báo" in report_html
    assert "Kết quả hồi quy logistic" in report_html
    assert "Điều chỉnh tham số tối ưu" in report_html
    assert "Mức đóng góp" in report_html
    assert "So sánh đường ROC của ba mô hình" in report_html
    assert "Bằng chứng backtest từng dòng của tập kiểm tra" in report_html
    # Mỗi dòng test phải có mặt đúng như bảng đối chiếu trên giao diện.
    evidence_rows = split["comparison_rows"]
    assert f"Toàn bộ {len(evidence_rows)} dòng test" in report_html
    assert evidence_rows[0]["origin_date"] in report_html
    assert evidence_rows[-1]["target_date"] in report_html
    # Không còn chỗ nào format lỗi để lọt chuỗi thô của Python vào HTML.
    assert "{" not in report_html.split("<style>")[1].split("</style>")[1]
    # Toạ độ hỏng vẽ ra hình trắng chứ không báo lỗi, nên phải chặn ở đây.
    assert not re.search(r"\b(nan|inf)\b", report_html, re.IGNORECASE)
    assert report_html.count('<svg class="fig"') >= 10


def expect_agent_context(client, result: dict, preview_body: dict, split: dict) -> None:
    run_id = result["run_id"]
    context = client.get(
        f"/internal/v1/agent/context?workbench_run_id={run_id}", headers=INTERNAL_HEADERS
    )
    assert context.status_code == 200, context.text
    agent_context = context.json()
    assert agent_context["run"]["run_id"] == run_id
    assert agent_context["feature_manifest"]["generated_feature_count"] > 0
    assert agent_context["mapping"] == preview_body["suggested_mapping"]
    assert agent_context["selected_variables"] == result["feature_manifest"]["selected_variables"]
    assert agent_context["generated_features"] == result["feature_columns"]
    assert "comparison_rows" not in agent_context["train_test_split"]
    assert agent_context["train_test_split"]["comparison_rows_omitted"] == split["test_rows"]
    # Ma trận theo từng tầm dự báo chỉ dành cho prompt gọi thẳng; payload mà
    # n8n đang đọc phải giữ nguyên như cũ.
    assert "holdout_by_horizon" not in agent_context
    assert "per_horizon_metrics" not in agent_context["train_test_split"]
    assert agent_context["numeric_contract"]["predicted_return"].startswith("fraction")

    compact_context = client.get(
        f"/internal/v1/agent/context?workbench_run_id={run_id}&context_request=dashboard",
        headers=INTERNAL_HEADERS,
    )
    assert compact_context.status_code == 200
    compact_body = compact_context.json()
    assert compact_body["run_id"] == run_id
    assert compact_body["model_summary"] == agent_context["model_summary"]
    assert compact_body["train_test_split"] == agent_context["train_test_split"]
    assert compact_body["generated_features"] == result["feature_columns"]
    assert compact_body["feature_importance"] == agent_context["feature_importance"]
    assert len(compact_body["forecasts"]) == len(result["forecasts"])
    assert set(compact_body["forecasts"][0]["model_prices"]) == MODEL_NAMES
    assert "model_probabilities" not in compact_body["forecasts"][0]
    assert "feature_manifest" not in compact_body
    assert len(compact_context.content) < len(context.content)

    blank_id_context = client.get(
        "/internal/v1/agent/context?workbench_run_id=&target=brent", headers=INTERNAL_HEADERS
    )
    assert blank_id_context.status_code == 200
    assert blank_id_context.json()["run_id"] == run_id


def expect_backtest_paging(client, run_id: str, split: dict) -> None:
    first_page = client.get(
        f"/internal/v1/agent/backtest?workbench_run_id={run_id}&offset=0&limit=7",
        headers=INTERNAL_HEADERS,
    )
    second_page = client.get(
        f"/internal/v1/agent/backtest?workbench_run_id={run_id}&offset=7&limit=7",
        headers=INTERNAL_HEADERS,
    )
    assert first_page.status_code == second_page.status_code == 200
    assert first_page.json()["total"] == split["test_rows"]
    assert len(first_page.json()["items"]) == 7
    assert first_page.json()["items"][-1]["row_number"] + 1 == second_page.json()["items"][0]["row_number"]


def propose_and_confirm_agent_action(client, run_id: str) -> str:
    """The proposal lifecycle: idempotent replay, conflict, stale, confirm.

    Returns the confirmed action id, which the printed report must cite.
    """

    proposal_payload = {
        "source_run_id": run_id,
        "model_name": "xgboost",
        "reason": "XGBoost có kết quả phù hợp và cần người dùng xác nhận.",
        "idempotency_key": "agent-test-action-001",
        "source": "n8n_gemini",
    }
    proposal = client.post("/internal/v1/agent/actions", headers=INTERNAL_HEADERS, json=proposal_payload)
    assert proposal.status_code == 200, proposal.text
    action = proposal.json()
    assert action["status"] == "proposed"
    assert action["confirmation_required"] is True

    repeated_proposal = client.post(
        "/internal/v1/agent/actions", headers=INTERNAL_HEADERS, json=proposal_payload
    )
    assert repeated_proposal.status_code == 200
    assert repeated_proposal.json()["action_id"] == action["action_id"]
    mismatch = client.post(
        "/internal/v1/agent/actions",
        headers=INTERNAL_HEADERS,
        json={**proposal_payload, "model_name": "lightgbm"},
    )
    assert mismatch.status_code == 409
    arbitrary_agent_input = client.post(
        "/internal/v1/agent/actions",
        headers=INTERNAL_HEADERS,
        json={**proposal_payload, "hyperparameters": {"max_depth": 99}},
    )
    assert arbitrary_agent_input.status_code == 422

    stale_candidate = client.post(
        "/internal/v1/agent/actions",
        headers=INTERNAL_HEADERS,
        json={
            **proposal_payload,
            "model_name": "lightgbm",
            "idempotency_key": "agent-test-action-002",
            "reason": "LightGBM là đề xuất dự phòng chờ người dùng xác nhận.",
        },
    )
    assert stale_candidate.status_code == 200

    confirmed = client.post(f"/api/v1/agent/actions/{action['action_id']}/confirm", json={})
    assert confirmed.status_code == 200, confirmed.text
    confirmed_body = confirmed.json()
    assert confirmed_body["status"] == "completed"
    assert confirmed_body["result"]["selected_model"] == "xgboost"
    published_run_id = confirmed_body["result"]["run_id"]
    repeated_confirm = client.post(f"/api/v1/agent/actions/{action['action_id']}/confirm", json={})
    assert repeated_confirm.status_code == 200
    assert repeated_confirm.json()["result"]["run_id"] == published_run_id
    stale_confirm = client.post(
        f"/api/v1/agent/actions/{stale_candidate.json()['action_id']}/confirm", json={}
    )
    assert stale_confirm.status_code == 409

    published = client.get("/api/v1/workbench/active?target=brent").json()
    assert published["run_id"] == published_run_id
    assert published["display_model"] == "xgboost"
    assert published["publication"]["status"] == "active"
    return action["action_id"]


def expect_manual_activation_republishes(client, run_id: str, action_id: str) -> None:
    """Publishing another model by hand wins, and the report follows it."""

    activate_original = client.post(
        f"/api/v1/workbench/runs/{run_id}/activate", json={"model_name": "lightgbm"}
    )
    assert activate_original.status_code == 200, activate_original.text
    assert activate_original.json()["display_model"] == "lightgbm"
    active_original = client.get("/api/v1/workbench/active?target=brent").json()
    assert active_original["run_id"] == run_id
    assert active_original["display_model"] == "lightgbm"
    assert all(item["model_name"] == "lightgbm" for item in active_original["forecasts"])
    published_report = client.get(f"/api/v1/workbench/runs/{run_id}/export?format=html")
    assert published_report.status_code == 200
    assert "Mô hình đang hiển thị<strong>lightgbm</strong>" in published_report.text
    assert action_id in published_report.text


def expect_feature_chat_reads_manifest(client, result: dict) -> None:
    feature_chat = client.post(
        "/api/v1/chat",
        json={"question": "Đã trích biến gì và tạo đặc trưng nào?", "workbench_run_id": result["run_id"]},
    )
    assert feature_chat.status_code == 200
    assert "feature manifest" in feature_chat.json()["answer"]
    assert "dxy_close" in feature_chat.json()["answer"]
    assert feature_chat.json()["as_of"] == result["cutoff"]
