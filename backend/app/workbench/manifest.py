"""The feature manifest published with every run.

It records what went in, what was generated, what was left out and why, so a
completed run can be audited without rerunning it.
"""

from __future__ import annotations

from collections import defaultdict

from ..models import WorkbenchDataset
from ..schemas import WorkbenchConfig

from .constants import (
    CANONICAL_DESCRIPTIONS,
    CROSS_MARKET_FACTORS,
    MACD_FAST,
    MACD_SIGNAL,
    MACD_SLOW,
    MOMENTUM_WINDOWS,
    RETURN_LAGS,
    RSI_PERIOD,
    VOLATILITY_WINDOWS,
)
from .feature_lineage import feature_lineage

MANIFEST_VERSION = "feature-manifest-v1"
TOP_IMPORTANCE_FEATURES = 10

SUPPORTED_EXTERNAL_FIELDS = {
    "brent_close",
    "wti_close",
    "dxy_close",
    "gold_close",
    "vix_close",
    "ovx_close",
    "sp500_close",
    "us10y_yield",
    "brent_wti_spread",
}

# Fixed by the research specification, not user configurable.
PIPELINE_SETTINGS = {
    "return_lags": list(RETURN_LAGS),
    "moving_averages": [5, 20],
    "momentum_windows": list(MOMENTUM_WINDOWS),
    "volatility_windows": list(VOLATILITY_WINDOWS),
    "rsi": {"period": RSI_PERIOD, "scale": "0-100"},
    "macd": {"fast": MACD_FAST, "slow": MACD_SLOW, "signal": MACD_SIGNAL},
    "cross_market_factors": [name for name, _ in CROSS_MARKET_FACTORS.values()],
    "preprocessing": {
        "forward_fill": "within_each_chronological_partition_after_split",
        "winsorization": {"lower_quantile": 0.01, "upper_quantile": 0.99, "fitted_on": "train"},
        "scaling": "standard_scaler_fitted_on_train_partition_only",
    },
    "label_rule": "Y_t = 1 nếu (P(t+k) - P(t)) / P(t) > 0, ngược lại 0",
}


def _mapped_external_fields(mapping: dict[str, str], target_field: str) -> list[str]:
    fields = [
        field for field in mapping if field in SUPPORTED_EXTERNAL_FIELDS and field != target_field
    ]
    if {"brent_close", "wti_close"}.issubset(mapping):
        fields.append("brent_wti_spread")
    return fields


def _selected_external_fields(
    mapped_external: list[str], config: WorkbenchConfig
) -> tuple[list[str], str]:
    """Without an explicit selection, every mapped supported variable is used."""

    if config.enabled_features is None:
        return list(dict.fromkeys(mapped_external)), "all_mapped_supported_variables"
    available = set(mapped_external)
    selected = list(dict.fromkeys(field for field in config.enabled_features if field in available))
    return selected, "explicit_user_selection"


def _excluded_variables(
    mapping: dict[str, str], mapped_external: list[str], selected_external: list[str]
) -> list[dict]:
    """Every candidate cross-market factor that did not become a feature.

    Written out with the reason so the run is auditable without reading the
    warning list.
    """

    selected = set(selected_external)
    mapped = set(mapped_external)
    excluded = []
    for canonical, (factor_name, _transform) in CROSS_MARKET_FACTORS.items():
        if canonical in selected:
            continue
        if canonical == "brent_wti_spread" and not {"brent_close", "wti_close"}.issubset(mapping):
            reason = "Cần cả hai cột giá Brent và WTI đã ánh xạ"
        elif canonical not in mapped:
            reason = "Chưa ánh xạ cột dữ liệu tương ứng"
        else:
            reason = "Đã ánh xạ nhưng người dùng không chọn"
        excluded.append(
            {
                "canonical_field": canonical,
                "feature_name": factor_name,
                "label": CANONICAL_DESCRIPTIONS.get(canonical, canonical),
                "reason": reason,
            }
        )
    return excluded


def _top_importances(diagnostics: list[dict]) -> list[dict]:
    return [
        {
            "horizon": horizon_record.get("horizon"),
            "model_name": model_record.get("model_name"),
            "features": (model_record.get("feature_importance") or [])[:TOP_IMPORTANCE_FEATURES],
        }
        for horizon_record in diagnostics
        for model_record in horizon_record.get("models", [])
    ]


def _source_mapping(
    mapping: dict[str, str], target_field: str, selected_external: list[str]
) -> list[dict]:
    rows = [
        {
            "canonical_field": canonical,
            "source_column": source,
            "role": "date" if canonical == "date" else "target" if canonical == target_field else "candidate_input",
            "description": CANONICAL_DESCRIPTIONS.get(canonical, "Biến đầu vào từ tệp người dùng."),
        }
        for canonical, source in mapping.items()
    ]
    if "brent_wti_spread" in selected_external:
        rows.append(
            {
                "canonical_field": "brent_wti_spread",
                "source_column": None,
                "role": "derived_input",
                "description": CANONICAL_DESCRIPTIONS["brent_wti_spread"],
            }
        )
    return rows


def _feature_groups(definitions: list[dict]) -> list[dict]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for item in definitions:
        grouped[item["group"]].append(item["name"])
    return [
        {"name": group, "count": len(names), "features": names}
        for group, names in grouped.items()
    ]


def _build_feature_manifest(
    dataset: WorkbenchDataset,
    mapping: dict[str, str],
    config: WorkbenchConfig,
    feature_columns: list[str],
    diagnostics: list[dict],
    quality: dict,
    warnings: list[str],
) -> dict:
    target_field = f"{config.target}_close"
    mapped_external = _mapped_external_fields(mapping, target_field)
    selected_external, selection_mode = _selected_external_fields(mapped_external, config)
    definitions = [feature_lineage(name, target_field) for name in feature_columns]
    return {
        "version": MANIFEST_VERSION,
        "dataset_id": dataset.id,
        "dataset_hash": dataset.content_hash,
        "filename": dataset.filename,
        "target_field": target_field,
        "source_mapping": _source_mapping(mapping, target_field, selected_external),
        "selection_mode": selection_mode,
        "selected_variables": [target_field, *selected_external],
        "selected_external_variables": selected_external,
        "generated_feature_count": len(feature_columns),
        "generated_feature_columns": feature_columns,
        "feature_groups": _feature_groups(definitions),
        "feature_definitions": definitions,
        "excluded_variables": _excluded_variables(mapping, mapped_external, selected_external),
        "settings": PIPELINE_SETTINGS,
        "top_importances": _top_importances(diagnostics),
        "data_quality": {
            **quality,
            "preview_quality": dataset.quality_json,
            "warnings": warnings,
        },
    }
