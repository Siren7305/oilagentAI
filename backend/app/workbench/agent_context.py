"""Read-only evidence assembled for the assistant."""

from __future__ import annotations

from copy import deepcopy
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..models import AgentAction, WorkbenchRun

from .agent_actions import _action_payload
from .assessment import build_comparison_points, build_comparison_summary, metric_leaders
from .runs import (
    _active_record_for_run,
    _display_model_of,
    _payload_for_selected_model,
    get_latest_completed_run,
)

RECENT_ACTION_LIMIT = 5
PRICE_HISTORY_SESSIONS = 15

DISPLAY_MODEL_NOTE = (
    "display_model chỉ là mô hình đang được hiển thị mặc định, KHÔNG phải mô hình "
    "tốt nhất. Hệ thống không xếp hạng ba mô hình với nhau: chênh lệch giữa chúng "
    "nằm trong khoảng nhiễu của cỡ mẫu kiểm tra. Cấm gọi bất kỳ mô hình nào là "
    "'tốt nhất', 'dẫn đầu' hay 'vô địch', và cấm lấy display_model làm lý do đề xuất."
)

NUMERIC_CONTRACT = {
    "probability_up": "fraction_0_to_1",
    "predicted_return": "fraction; multiply by 100 for percent",
    "predicted_price": "USD_per_barrel",
    "lower_80": "USD_per_barrel",
    "upper_80": "USD_per_barrel",
}

AGENT_POLICY = {
    "may": ["read_results", "compare_allowlisted_models", "propose_model_action"],
    "must": [
        "report_leader_per_metric",
        "state_recall_specificity_tradeoff",
        "ask_user_purpose_before_recommending",
    ],
    "must_not": [
        "call_any_model_best_or_champion",
        "rank_the_three_models",
        "invent_values",
        "change_dataset",
        "change_mapping",
        "change_hyperparameters",
        "auto_confirm",
    ],
}


def _compact_split(result: dict) -> dict:
    split = deepcopy(result.get("train_test_split") or {})
    row_count = len(split.pop("comparison_rows", []) or [])
    # Per-horizon diagnostic arrays are available in the report/export APIs.
    # The Agent context keeps only the summary needed for reasoning so it can
    # run inside constrained provider token tiers (notably Groq on-demand).
    split.pop("per_horizon_metrics", None)
    split.pop("per_horizon_splits", None)
    split.pop("metrics", None)
    split["comparison_rows_omitted"] = row_count
    return split


def _compact_forecasts(result: dict) -> list[dict]:
    compact: list[dict] = []
    for forecast in (result.get("forecasts") or [])[:5]:
        if not isinstance(forecast, dict):
            continue
        item = {
            key: deepcopy(forecast.get(key))
            for key in (
                "horizon",
                "target_date",
                "origin_price",
                "direction",
                "probability_up",
                # The tuned operating point travels with the probability so the
                # assistant can explain why 0.53 was published as "down".
                "threshold",
                "model_thresholds",
                "confidence",
                "model_name",
                "model_probabilities",
                "predicted_return",
                "predicted_price",
                "lower_80",
                "upper_80",
                "price_projection_method",
            )
        }
        model_prices = forecast.get("model_prices") or {}
        if isinstance(model_prices, dict):
            item["model_prices"] = {
                model_name: {
                    key: deepcopy(values.get(key))
                    for key in ("predicted_price", "probability_up")
                }
                for model_name, values in model_prices.items()
                if isinstance(values, dict)
            }
        compact.append(item)
    return compact


def _compact_feature_manifest(feature_manifest: dict) -> dict:
    """Expose feature provenance without duplicating large SHAP payloads."""

    return {
        key: deepcopy(feature_manifest.get(key))
        for key in (
            "version",
            "dataset_id",
            "dataset_hash",
            "filename",
            "target_field",
            "selection_mode",
            "generated_feature_count",
            "feature_groups",
            "settings",
            "data_quality",
        )
    }


def _compact_feature_importance(feature_manifest: dict) -> list[dict]:
    """Keep one comparable horizon and the five strongest features/model."""

    rows = feature_manifest.get("top_importances") or []
    compact: list[dict] = []
    for item in rows:
        if not isinstance(item, dict) or item.get("horizon") != 1:
            continue
        compact.append(
            {
                "horizon": 1,
                "model_name": item.get("model_name"),
                "features": [
                    {
                        "feature": feature.get("feature"),
                        "importance": feature.get("importance"),
                        "share": feature.get("share"),
                    }
                    for feature in (item.get("features") or [])[:5]
                    if isinstance(feature, dict)
                ],
            }
        )
    return compact


def _requested_run(session: Session, workbench_run_id: str) -> tuple[WorkbenchRun, dict]:
    """One named run, read through the model that is published for it."""

    run = session.get(WorkbenchRun, workbench_run_id)
    if run is None:
        raise LookupError("Không tìm thấy run")
    if run.status != "completed":
        raise ValueError("Run chưa hoàn tất")
    active = _active_record_for_run(session, run)
    stored = {"status": run.status, **run.result_json}
    selected_model = active.selected_model if active is not None else _display_model_of(stored)
    payload = _payload_for_selected_model(stored, selected_model)
    return run, payload


def _newest_completed_run(session: Session, target: str) -> tuple[WorkbenchRun, dict] | None:
    payload = get_latest_completed_run(session, target)
    if payload is None:
        return None
    run = session.get(WorkbenchRun, payload["run_id"])
    if run is None:  # pragma: no cover - protected by foreign keys/application writes
        return None
    return run, payload


def build_agent_context(
    session: Session,
    workbench_run_id: str | None = None,
    target: str = "brent",
    *,
    include_per_horizon: bool = False,
) -> dict:
    """Assemble the evidence bundle.

    ``include_per_horizon`` adds the per-(model, horizon) test metrics. It is off
    by default so the payload the n8n workflows already consume stays byte for
    byte the same; the direct-to-provider chat path opts in because its strategy
    prompt reasons across the whole horizon matrix.
    """
    resolved = (
        _requested_run(session, workbench_run_id)
        if workbench_run_id
        else _newest_completed_run(session, target)
    )
    if resolved is None:
        return {"status": "empty", "target": target}
    run, result = resolved
    actions = session.scalars(
        select(AgentAction)
        .where(AgentAction.source_run_id == run.id)
        .order_by(AgentAction.created_at.desc())
        .limit(RECENT_ACTION_LIMIT)
    ).all()
    feature_manifest = result.get("feature_manifest") or {}
    compact_feature_manifest = _compact_feature_manifest(feature_manifest)
    # _metric_record already emits one flat row per (model, horizon), so this
    # needs no trimming of its own.
    per_horizon = (
        deepcopy((result.get("train_test_split") or {}).get("per_horizon_metrics") or [])
        if include_per_horizon
        else None
    )
    return {
        "status": "ready",
        "run_id": run.id,
        "workbench_run_id": run.id,
        "target": run.target,
        "dataset_hash": result.get("dataset_hash"),
        "cutoff": result.get("cutoff"),
        "selected_model": _display_model_of(result),
        "display_model": _display_model_of(result),
        "model_ranking": None,
        "run": {
            "run_id": run.id,
            "dataset_id": run.dataset_id,
            "dataset_hash": result.get("dataset_hash"),
            "filename": result.get("filename"),
            "target": run.target,
            "cutoff": result.get("cutoff"),
            "generated_at": result.get("generated_at"),
            "selected_model": _display_model_of(result),
            "display_model": _display_model_of(result),
            "publication": result.get("publication"),
        },
        "applied_model": _display_model_of(result),
        "display_model_note": DISPLAY_MODEL_NOTE,
        "model_summary": result.get("model_summary") or [],
        "holdout_summary": (result.get("train_test_split") or {}).get("metrics") or [],
        **({"holdout_by_horizon": per_horizon} if per_horizon is not None else {}),
        # Pre-computed so the assistant reports leaders instead of inventing one.
        "metric_leaders_holdout": metric_leaders(
            (result.get("train_test_split") or {}).get("metrics") or []
        ),
        "metric_leaders_validation": metric_leaders(result.get("model_summary") or []),
        "comparison_summary": result.get("comparison_summary")
        or result.get("selection_reason")
        or build_comparison_summary((result.get("train_test_split") or {}).get("metrics") or []),
        "comparison_points": result.get("comparison_points")
        or build_comparison_points((result.get("train_test_split") or {}).get("metrics") or []),
        "train_test_split": _compact_split(result),
        "forecasts": _compact_forecasts(result),
        "price_history": (result.get("price_history") or [])[-PRICE_HISTORY_SESSIONS:],
        "mapping": deepcopy(run.mapping_json or {}),
        "selected_variables": feature_manifest.get("selected_variables") or [],
        "generated_features": feature_manifest.get("generated_feature_columns") or [],
        "feature_importance": _compact_feature_importance(feature_manifest),
        "feature_manifest": compact_feature_manifest,
        "quality": result.get("quality") or {},
        "warnings": result.get("warnings") or [],
        "recent_actions": [_action_payload(item) for item in actions],
        "numeric_contract": NUMERIC_CONTRACT,
        "evidence_endpoint": {
            "path": "/internal/v1/agent/backtest",
            "query": {"workbench_run_id": run.id, "offset": 0, "limit": 50},
        },
        "policy": AGENT_POLICY,
    }


def compact_agent_context_for_tool(context: dict) -> dict:
    """Remove duplicated metadata before an LLM tool call.

    The detailed endpoint remains available for diagnostics.  The dashboard
    tool response keeps every model, forecast price, split, feature name and
    importance needed for analysis, while omitting fields duplicated elsewhere
    in the same payload.  This keeps Groq requests below common TPM limits.
    """
    compact = dict(context)
    for key in (
        "run",
        "feature_manifest",
        "recent_actions",
        "numeric_contract",
        "evidence_endpoint",
        "policy",
    ):
        compact.pop(key, None)
    compact["forecasts"] = []
    for item in context.get("forecasts") or []:
        forecast = dict(item)
        # model_prices already contains probability_up for all three models.
        forecast.pop("model_probabilities", None)
        compact["forecasts"].append(forecast)
    return compact
