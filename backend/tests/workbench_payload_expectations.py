"""What the trained run payload must contain: split, metrics, forecasts, features.

The end-to-end scenario in ``test_workbench.py`` trains once and then checks the
payload from every angle. Each check is one function here, named after the part
of the contract it defends, so the scenario itself reads as a checklist and a
failure points straight at the section that broke.
"""

from __future__ import annotations

import numpy as np
import pytest

MODEL_NAMES = {"logistic_regression", "xgboost", "lightgbm"}


def expect_preview(preview_body: dict) -> None:
    assert preview_body["row_count"] == 260
    assert preview_body["suggested_mapping"] == {
        "date": "Date",
        "brent_close": "Brent Price",
        "wti_close": "WTI",
        "dxy_close": "DXY",
    }
    assert preview_body["date_range"] == {"from": "2024-01-02", "to": "2024-12-30"}
    assert len(preview_body["preview"]) == 20


def expect_run_configuration(result: dict, preview_body: dict) -> None:
    assert result["status"] == "completed"
    assert result["dataset_hash"] == preview_body["dataset_hash"]
    assert result["cutoff"] == "2024-12-30"
    # No ranking is computed: the run shows the fixed neutral default and says so.
    assert result["display_model"] == "logistic_regression"
    assert result["display_model_is_default"] is True
    assert result["default_display_model"] == "logistic_regression"
    assert result["model_ranking"] is None
    assert "champion_model" not in result
    assert "automatic_champion_model" not in result
    assert "selection_order" not in result
    assert result["config"]["evaluation_window"] == 20
    assert result["config"]["probability_threshold"] == 0.6
    assert result["config"]["train_ratio"] == 0.7
    assert result["config"]["validation_ratio"] == 0.15
    assert result["config"]["test_ratio"] == 0.15


def expect_chronological_split(split: dict) -> None:
    assert split["train_ratio"] == 0.7
    assert split["validation_ratio"] == 0.15
    assert split["test_ratio"] == 0.15
    assert split["split_kind"] == "chronological_train_validation_test"
    assert split["split_before_scaling"] is True
    assert split["tuning_partition"] == "validation"
    assert split["reported_partition"] == "test"
    # The three partitions follow each other in time and none is empty.
    assert split["train_only_rows"] > 0
    assert split["validation_rows"] > 0
    assert split["train_only_to"] <= split["validation_from"]
    assert split["validation_to"] <= split["test_from"]
    assert split["train_rows"] > split["test_rows"] > 0
    assert split["target_field"] == "brent_close"
    assert split["comparison_horizon"] == 1
    assert split["purged_rows"] == 1
    assert split["train_partition_rows"] == split["train_rows"] + split["purged_rows"]
    assert split["evidence_row_count"] == split["test_rows"]
    assert split["all_test_rows_evaluated"] is True
    assert len(split["comparison_rows"]) == split["test_rows"]
    assert [item["purged_rows"] for item in split["per_horizon_splits"]] == [1, 2]
    assert all(item["train_to"] < item["test_from"] for item in split["per_horizon_splits"])
    assert len(split["metrics"]) == 3
    assert all(item["observations"] == split["test_rows"] for item in split["per_horizon_metrics"])


def expect_metrics(result: dict) -> None:
    assert len(result["metrics"]) == 6
    assert len(result["model_summary"]) == 3
    # Selection metrics are now scored on the validation partition, so every
    # model is judged on exactly the same rows.
    assert len({item["observations"] for item in result["model_summary"]}) == 1
    assert all(item["observations"] > 0 for item in result["model_summary"])


def expect_forecasts(result: dict) -> None:
    assert [item["horizon"] for item in result["forecasts"]] == [1, 2]
    assert [item["target_date"] for item in result["forecasts"]] == ["2024-12-31", "2025-01-02"]
    assert all(0 <= item["probability_up"] <= 1 for item in result["forecasts"])
    assert all(set(item["model_probabilities"]) == MODEL_NAMES for item in result["forecasts"])
    assert result["origin_price"] == pytest.approx(result["price_history"][-1]["price"])
    assert result["price_history"][-1]["date"] == result["cutoff"]
    assert len(result["price_history"]) == 60
    for forecast in result["forecasts"]:
        assert forecast["origin_price"] == pytest.approx(result["origin_price"])
        assert set(forecast["model_prices"]) == MODEL_NAMES
        selected = forecast["model_prices"][forecast["model_name"]]
        assert forecast["predicted_price"] == pytest.approx(selected["predicted_price"])
        assert forecast["predicted_return"] == pytest.approx(selected["predicted_return"])
        for projection in forecast["model_prices"].values():
            assert all(
                np.isfinite(projection[field])
                for field in ("predicted_return", "predicted_price", "lower_80", "upper_80")
            )
            assert projection["lower_80"] <= projection["predicted_price"] <= projection["upper_80"]
            assert projection["method"].endswith("train_oof_residual_p80")
            calibration = projection["calibration"]
            assert calibration["oof_observations"] > 0
            assert calibration["max_oof_row"] < calibration["calibration_train_rows"]
            assert calibration["calibration_train_rows"] < calibration["holdout_start_row"]


def expect_feature_set(result: dict) -> None:
    """Fixed research feature set: log-return lags, trend, volatility, RSI/MACD
    plus the selected cross-market factor."""

    columns = set(result["feature_columns"])
    assert "ret" in columns
    assert {"ret_lag1", "ret_lag20"} <= columns
    assert {"p_over_ma5", "p_over_ma20", "ma5_over_ma20"} <= columns
    assert {"mom5", "mom20", "mom60"} <= columns
    assert {"vol5", "vol20", "vol60"} <= columns
    assert {"rsi14", "macd", "macd_hist"} <= columns
    assert "DTWEXBGS_lret" in columns
    assert "spread" in columns
    # Variables dropped by the new specification must not come back.
    assert not any(column.startswith("wti_close") for column in columns)
    assert not any("bollinger" in column or column.startswith("atr_") for column in columns)


def expect_manifest(result: dict) -> None:
    manifest = result["feature_manifest"]
    assert manifest["version"] == "feature-manifest-v1"
    assert manifest["dataset_hash"] == result["dataset_hash"]
    assert manifest["target_field"] == "brent_close"
    assert manifest["selection_mode"] == "explicit_user_selection"
    # The target column plus the selected cross-market factors.
    assert manifest["selected_variables"] == ["brent_close", "dxy_close", "brent_wti_spread"]
    assert manifest["generated_feature_columns"] == result["feature_columns"]
    assert manifest["generated_feature_count"] == len(result["feature_columns"])
    assert len(manifest["feature_definitions"]) == len(result["feature_columns"])
    assert {item["model_name"] for item in manifest["top_importances"]} == MODEL_NAMES

def expect_evidence_rows(result: dict, split: dict) -> None:
    """Every test row is scored at the operating point searched on validation."""

    cuts = {
        name: item["threshold"]
        for name, item in result["diagnostics"]["horizons"][0]["thresholds"].items()
    }
    assert set(cuts) == MODEL_NAMES
    for row in split["comparison_rows"]:
        assert set(row["models"]) == MODEL_NAMES
        assert row["actual_direction"] == ("up" if row["actual_price"] > row["origin_price"] else "down")
        for model_name, prediction in row["models"].items():
            predicted = "up" if prediction["probability_up"] >= cuts[model_name] else "down"
            assert prediction["predicted_direction"] == predicted
            assert prediction["correct"] is (predicted == row["actual_direction"])
