"""The full training run: evaluate every horizon, then assemble the payload."""

from __future__ import annotations

import pandas as pd

from ..models import WorkbenchDataset
from ..schemas import WorkbenchConfig

from .assessment import build_comparison_points, build_comparison_summary
from .constants import DEFAULT_DISPLAY_MODEL
from .features import _feature_frame, _forward_fill_within_partitions, _prepare_frame
from .forecasts import build_forecasts
from .horizon_evaluation import HorizonEvaluation, evaluate_horizon
from .manifest import _build_feature_manifest
from .metrics import _aggregate_metrics
from .statistics import _feature_analysis, _raw_variable_analysis

DISCLAIMER = "Thông tin chỉ nhằm mục đích tham khảo, không phải tư vấn đầu tư."
PRICE_HISTORY_SESSIONS = 60


def _split_summary(
    config: WorkbenchConfig,
    comparison: HorizonEvaluation,
    ordered: list[HorizonEvaluation],
    holdout_rows: tuple[int, int],
    holdout_summary: list[dict],
    holdout_metrics: list[dict],
) -> dict:
    comparison_split = comparison.split
    comparison_rows = comparison.comparison_rows
    return {
        "split_kind": "chronological_train_validation_test",
        "split_before_scaling": True,
        "train_ratio": config.train_ratio,
        "validation_ratio": config.validation_ratio,
        "test_ratio": config.test_ratio,
        "train_rows": holdout_rows[0],
        "test_rows": holdout_rows[1],
        "train_only_rows": comparison_split.get("train_only_rows"),
        "validation_rows": comparison_split.get("validation_rows"),
        "train_partition_rows": comparison_split.get("train_partition_rows", holdout_rows[0]),
        "purged_rows": comparison_split.get("purged_rows", 0),
        "train_from": comparison_split.get("train_from"),
        "train_to": comparison_split.get("train_to"),
        "train_only_from": comparison_split.get("train_only_from"),
        "train_only_to": comparison_split.get("train_only_to"),
        "validation_from": comparison_split.get("validation_from"),
        "validation_to": comparison_split.get("validation_to"),
        "test_from": comparison_split.get("test_from"),
        "test_to": comparison_split.get("test_to"),
        # Hyper-parameters and the operating point are tuned on validation.
        # No model is ranked against another anywhere in the run.
        "tuning_partition": "validation",
        "reported_partition": "test",
        "target_field": f"{config.target}_close",
        "comparison_horizon": comparison.horizon,
        "metrics": holdout_summary,
        "per_horizon_metrics": holdout_metrics,
        "per_horizon_splits": [item.split for item in ordered],
        "comparison_rows": comparison_rows,
        "evidence_row_count": len(comparison_rows),
        "all_test_rows_evaluated": len(comparison_rows) == holdout_rows[1],
    }


def _recent_price_history(
    frame: pd.DataFrame, target: str, sessions: int = PRICE_HISTORY_SESSIONS
) -> list[dict]:
    recent = (
        frame[["date", f"{target}_close"]]
        .rename(columns={f"{target}_close": "price"})
        .tail(sessions)
    )
    return [
        {"date": pd.Timestamp(row.date).date().isoformat(), "price": float(row.price)}
        for row in recent.itertuples(index=False)
    ]


def _unscored_horizon_warnings(ordered: list[HorizonEvaluation], config: WorkbenchConfig) -> list[str]:
    return [
        f"T+{evaluation.horizon} không chấm được tập kiểm tra "
        f"{config.train_ratio:.0%}/{config.validation_ratio:.0%}/{config.test_ratio:.0%} "
        "vì phần train + xác thực chỉ có một lớp xu hướng"
        for evaluation in ordered
        if not evaluation.holdout_metrics
    ]


def train_dataset(
    dataset: WorkbenchDataset,
    mapping: dict[str, str],
    config: WorkbenchConfig,
) -> dict:
    frame, warnings, quality = _prepare_frame(dataset, mapping, config)
    frame = _forward_fill_within_partitions(frame, config)
    features, close = _feature_frame(frame, config, warnings)

    evaluations = {
        horizon: evaluate_horizon(frame, features, close, horizon, config)
        for horizon in config.horizons
    }
    ordered = [evaluations[horizon] for horizon in config.horizons]
    warnings.extend(_unscored_horizon_warnings(ordered, config))

    metrics = [record for item in ordered for record in item.validation_metrics]
    holdout_metrics = [record for item in ordered for record in item.holdout_metrics]
    model_summary = _aggregate_metrics(metrics)
    holdout_summary = _aggregate_metrics(holdout_metrics)
    holdout_rows = (ordered[0].train_rows, ordered[0].test_rows) if ordered else (0, 0)
    comparison = evaluations[min(config.horizons)]
    diagnostics = [item.diagnostics for item in ordered]

    # No model is ranked against another.  The three are reported side by side
    # and one of them is shown by default so the forecast card has something to
    # print; the reader can switch to either of the other two at any time.
    display_model = config.model_override or DEFAULT_DISPLAY_MODEL

    cutoff = frame["date"].iloc[-1]
    cutoff_price = float(close.iloc[-1])
    feature_columns = [str(column) for column in comparison.clean.columns]

    return {
        "dataset_id": dataset.id,
        "dataset_hash": dataset.content_hash,
        "cutoff": cutoff.date().isoformat(),
        "target": config.target,
        "origin_price": cutoff_price,
        "display_model": display_model,
        "display_model_is_default": config.model_override is None,
        "default_display_model": DEFAULT_DISPLAY_MODEL,
        "model_ranking": None,
        "comparison_summary": build_comparison_summary(holdout_summary or model_summary),
        # Short labelled points so the UI can lay them out as separate lines
        # instead of one wall of prose.
        "comparison_points": build_comparison_points(holdout_summary or model_summary),
        "metrics": metrics,
        "model_summary": model_summary,
        "train_test_split": _split_summary(
            config, comparison, ordered, holdout_rows, holdout_summary, holdout_metrics
        ),
        "feature_columns": feature_columns,
        "feature_manifest": _build_feature_manifest(
            dataset, mapping, config, feature_columns, diagnostics, quality, warnings
        ),
        "raw_variable_analysis": _raw_variable_analysis(frame, f"{config.target}_close"),
        "feature_analysis": _feature_analysis(comparison.features_before_capping),
        "diagnostics": {"horizons": diagnostics},
        "forecasts": build_forecasts(evaluations, config, display_model, cutoff, cutoff_price),
        "price_history": _recent_price_history(frame, config.target),
        "quality": quality,
        "warnings": warnings,
        "disclaimer": DISCLAIMER,
    }
