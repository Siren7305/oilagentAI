"""Server-authoritative facts handed to the assistant."""

from __future__ import annotations

import json

from ..schemas import ChatRequest
from ..services import OilService
from ..workbench import build_agent_context
from . import strategies


def _compact_workbench_context(
    service: OilService,
    run_id: str | None,
    target: str,
) -> dict | None:
    """Return model/feature facts without embedding raw backtest evidence rows."""
    try:
        context = build_agent_context(service.session, run_id, target, include_per_horizon=True)
    except (LookupError, ValueError):
        return {"status": "not_found", "run_id": run_id}
    if context.get("status") != "ready":
        return None
    run = context.get("run") or {}
    manifest = context.get("feature_manifest") or {}
    return {
        "status": "completed",
        "run_id": run.get("run_id"),
        "dataset_id": run.get("dataset_id"),
        "dataset_hash": run.get("dataset_hash"),
        "filename": run.get("filename"),
        "target": run.get("target"),
        "display_model": run.get("display_model") or run.get("selected_model"),
        "cutoff_date": run.get("cutoff"),
        "metrics": context.get("model_summary") or [],
        "holdout_metrics": context.get("holdout_summary") or [],
        # 3 mô hình × mỗi tầm dự báo: cơ sở để chấm ba kịch bản chiến lược.
        "holdout_by_horizon": strategies.compact_horizon_metrics(
            context.get("holdout_by_horizon") or []
        ),
        "train_test_split": context.get("train_test_split"),
        "forecasts": context.get("forecasts") or [],
        "price_history": context.get("price_history") or [],
        "quality": context.get("quality"),
        "feature_manifest_summary": {
            "version": manifest.get("version"),
            "target_field": manifest.get("target_field"),
            "source_mapping": manifest.get("source_mapping") or [
                {"canonical_field": canonical, "source_column": source}
                for canonical, source in (context.get("mapping") or {}).items()
            ],
            "selected_variables": manifest.get("selected_variables") or context.get("selected_variables") or [],
            "generated_feature_count": manifest.get("generated_feature_count", 0),
            "generated_feature_columns": manifest.get("generated_feature_columns") or context.get("generated_features") or [],
            "feature_groups": manifest.get("feature_groups") or [],
            "top_importances": manifest.get("top_importances") or context.get("feature_importance") or [],
        },
        "agent_context_tool": "/internal/v1/agent/context",
        "source": "Dữ liệu do người dùng tải lên workbench",
        # Pre-computed so the assistant reports leaders instead of picking one.
        "metric_leaders_holdout": context.get("metric_leaders_holdout") or {},
        "metric_leaders_validation": context.get("metric_leaders_validation") or {},
        "comparison_summary": context.get("comparison_summary"),
        "display_model_note": context.get("display_model_note"),
    }


def build_chat_context(body: ChatRequest, service: OilService) -> dict:
    """Build server-authoritative context for Gemini/n8n and local fallback."""
    dashboard = service.dashboard(body.mode, body.benchmark, body.from_date, body.to_date)
    latest = service.latest_forecast_tool(body.mode, body.benchmark)
    meta = dashboard.get("meta") or {}
    kpis = dashboard.get("kpis") or {}
    return {
        "mode": body.mode,
        "benchmark": body.benchmark,
        "benchmark_label": meta.get("benchmark_label"),
        "source": meta.get("source") or "U.S. Energy Information Administration (EIA)",
        "as_of": meta.get("as_of_date"),
        "updated_at": meta.get("updated_at"),
        "data_freshness": meta.get("data_freshness"),
        "latest_actual": kpis.get("latest_actual"),
        "forecast_summary": dashboard.get("forecast_summary"),
        "timeline": (dashboard.get("timeline") or [])[-5:],
        "metrics": (dashboard.get("metrics") or [])[:20],
        "latest_forecast_status": latest.get("status"),
        "workbench": _compact_workbench_context(service, body.workbench_run_id, body.benchmark),
        "assistant_policy": {
            "role": "explain_results_and_propose_allowlisted_model_action",
            "may": [
                "read_backend_computed_values",
                "explain_features_and_lineage",
                "compare_logistic_regression_xgboost_lightgbm",
                "propose_model_action_requiring_user_confirmation",
            ],
            "must_not": [
                "train_models",
                "recalculate_metrics",
                "change_backend_ranking",
                "invent_missing_values",
                "confirm_or_publish_action",
                "change_dataset_mapping_or_hyperparameters",
            ],
        },
    }


def _render_metric_leaders(workbench: dict | None) -> str:
    """Spell the per-metric leaders out in text.

    The JSON dump below is truncated, so anything the model must not miss is
    written before it rather than left to survive the cut.
    """

    leaders = (workbench or {}).get("metric_leaders_holdout") or {}
    if not leaders:
        return ""
    lines = ["BẢNG DẪN ĐẦU THEO TỪNG CHỈ TIÊU (tập kiểm tra độc lập):"]
    for key, item in leaders.items():
        values = ", ".join(
            f"{name} {value:.4f}" for name, value in (item.get("all_models") or {}).items()
        )
        lines.append(f"- {key} ({item.get('meaning')}): dẫn đầu {item.get('leader')} — {values}")
    return "\n".join(lines) + "\n\n"


DIRECT_ASSISTANT_RULES = """Bạn là trợ lý phân tích của Oil Agent. Trả lời bằng tiếng Việt.

QUY TẮC BẮT BUỘC:
1. Chỉ dùng số liệu có trong dữ liệu bên dưới. Không bịa, không tự tính lại metric, không tự huấn luyện. Thiếu dữ liệu thì nói rõ là chưa có.
2. Hệ thống KHÔNG xếp hạng ba mô hình. Không có mô hình nào là "tốt nhất", "dẫn đầu" hay "champion"; cấm dùng các từ đó. display_model chỉ là mô hình đang được hiển thị mặc định, không phải bằng chứng nó tốt hơn. Không được viết "đề xuất X vì X đang được áp dụng" hay "vì X có hiệu năng tổng thể tốt hơn". Chỉ nhắc display_model khi người dùng hỏi thẳng mô hình nào đang hiển thị.
3. Mọi câu trả lời về việc chọn mô hình phải trình bày ĐỦ BẢY chỉ tiêu kèm số của cả ba mô hình: directional_accuracy, balanced_accuracy, f1_score, roc_auc, precision, recall, specificity. Không rút gọn còn hai ba chỉ tiêu rồi kết luận.
4. Phải nêu đánh đổi recall – specificity kèm số: mô hình dẫn recall bắt được nhiều phiên tăng hơn nhưng báo động giả nhiều hơn; mô hình dẫn specificity và precision thì ít tín hiệu sai hơn nhưng bỏ sót nhiều hơn.
5. Chủ động cảnh báo khi: mô hình dẫn một chỉ tiêu trên tập xác thực lại không dẫn chỉ tiêu đó trên tập kiểm tra; roc_auc dưới 0,5; recall gần 1,0 hoặc specificity rất thấp; chênh lệch nhỏ so với số quan sát nên có thể nằm trong khoảng nhiễu. Nếu không mô hình nào vượt trội rõ ràng, phải nói thẳng.
6. Không đưa khuyến nghị mua bán. Luôn giữ cảnh báo kết quả chỉ để tham khảo, không phải tư vấn đầu tư.

CÁCH TRẢ LỜI CÂU HỎI ĐỀ XUẤT MÔ HÌNH — bám theo ba kịch bản (hồ sơ rủi ro) ở phần dưới:
7. Người dùng CÓ nêu mục đích (phòng vệ / theo đà / cân bằng — nhận diện qua từ khoá như "phòng vệ", "quản trị rủi ro", "báo động giả"; "chủ động", "không bỏ lỡ nhịp tăng", "bắt sóng"; "khách quan", "báo cáo", "tổng quan"): chốt MỘT mô hình theo đúng ô mà backend đã chấm sẵn cho hồ sơ đó. Nếu người dùng nêu tầm dự báo (T+1…T+5, "4 phiên tới", "tuần tới") thì lấy ô của đúng tầm đó; nếu không nêu thì lấy ô tốt nhất toàn ma trận và nói rõ điểm rơi là T+mấy.
8. Cấu trúc bắt buộc của một đề xuất theo kịch bản, viết thành văn xuôi có số:
   a) Đề xuất áp dụng: tên mô hình + tầm dự báo.
   b) Lập luận định lượng: nêu chỉ tiêu chính của hồ sơ kèm số của mô hình được chọn VÀ số của hai mô hình còn lại ở cùng tầm dự báo để thấy khoảng cách; thêm chỉ tiêu phụ.
   c) Đặc điểm và đánh đổi: nêu chỉ tiêu chi phí kèm số và hệ quả thực tế với người dùng.
9. Người dùng CHƯA nêu mục đích (ví dụ chỉ hỏi "Đề xuất mô hình để áp dụng"): KHÔNG tự chọn một mô hình. Trình bày lần lượt cả ba kịch bản theo đúng cấu trúc ở quy tắc 8, mỗi kịch bản một mục có tiêu đề, rồi hỏi lại người dùng đang theo hồ sơ nào và cần tầm dự báo mấy phiên.
10. Cấm đổi cặp (mô hình, tầm dự báo) so với bảng "ĐỀ XUẤT ĐÃ ĐƯỢC BACKEND CHẤM SẴN". Nếu ô được chấm có ROC-AUC dưới 0,5, hoặc chỉ tiêu chính của hai mô hình chênh nhau không đáng kể, hoặc số quan sát nhỏ, vẫn giữ nguyên đề xuất nhưng phải nói rõ mức độ tin cậy hạn chế.
11. Khi người dùng hỏi so sánh chung mà không đề xuất, quy tắc 3 vẫn áp dụng: đủ bảy chỉ tiêu cho cả ba mô hình.

"""


def _slim_for_prompt(context: dict) -> dict:
    """Keep the facts an answer needs and drop the bulk.

    Providers enforce a tokens-per-minute budget, so the payload is selected
    explicitly rather than truncated: cutting a JSON string mid-way would hand
    the model malformed data.
    """

    workbench = context.get("workbench") or {}
    manifest = workbench.get("feature_manifest_summary") or {}
    split = workbench.get("train_test_split") or {}
    return {
        "mode": context.get("mode"),
        "benchmark": context.get("benchmark"),
        "benchmark_label": context.get("benchmark_label"),
        "as_of": context.get("as_of"),
        "source": context.get("source"),
        "latest_actual": context.get("latest_actual"),
        "workbench": {
            "status": workbench.get("status"),
            "run_id": workbench.get("run_id"),
            "filename": workbench.get("filename"),
            "cutoff_date": workbench.get("cutoff_date"),
            "applied_model": workbench.get("display_model"),
            "display_model_note": workbench.get("display_model_note"),
            "comparison_summary": workbench.get("comparison_summary"),
            "validation_metrics": workbench.get("metrics") or [],
            "holdout_metrics": workbench.get("holdout_metrics") or [],
            # metric_leaders_holdout is omitted on purpose: _render_metric_leaders
            # already spells the same leaders and values out above, and the
            # horizon matrix has since been added to a prompt that must still fit
            # a constrained tokens-per-minute tier.
            "metric_leaders_validation": workbench.get("metric_leaders_validation") or {},
            "split": {
                key: split.get(key)
                for key in ("train_only_rows", "validation_rows", "test_rows", "purged_rows",
                            "train_only_from", "validation_from", "test_from", "test_to")
            },
            "selected_variables": manifest.get("selected_variables") or [],
            "top_importances": (manifest.get("top_importances") or [])[:8],
        },
        "assistant_policy": context.get("assistant_policy"),
    }


def direct_system_prompt(context: dict) -> str:
    """Ground the model in server-computed facts, same policy as the workflows."""

    workbench = context.get("workbench") or {}
    return (
        DIRECT_ASSISTANT_RULES
        + _render_metric_leaders(workbench)
        + strategies.render_playbook(workbench.get("holdout_by_horizon") or [])
        + "DỮ LIỆU:\n"
        + json.dumps(_slim_for_prompt(context), ensure_ascii=False, default=str)
    )
