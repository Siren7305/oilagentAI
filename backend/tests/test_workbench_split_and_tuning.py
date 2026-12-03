"""The train/validation/test shares, the purge between them, and the tuned point."""

from __future__ import annotations

import pytest

from app.schemas import WorkbenchConfig
from app.workbench.constants import (
    TUNING_C,
    TUNING_LEARNING_RATE,
    TUNING_MAX_DEPTH,
    TUNING_N_ESTIMATORS,
    TUNING_NUM_LEAVES,
)
from app.workbench.estimators import _three_way_boundaries, selected_hyperparameters
from workbench_client import make_client, market_csv


def test_workbench_ratio_defaults_and_validation():
    # The test partition is always the remainder of train + validation.
    config = WorkbenchConfig(train_ratio=0.7)
    assert config.train_ratio == 0.7
    assert config.validation_ratio == 0.15
    assert config.test_ratio == 0.15

    custom = WorkbenchConfig(train_ratio=0.6, validation_ratio=0.2)
    assert custom.test_ratio == 0.2

    with pytest.raises(ValueError, match="must add up to 1"):
        WorkbenchConfig(train_ratio=0.7, validation_ratio=0.15, test_ratio=0.3)
    with pytest.raises(ValueError, match="at least 5%"):
        WorkbenchConfig(train_ratio=0.9, validation_ratio=0.4)


def test_three_way_split_is_chronological_and_purged():
    config = WorkbenchConfig(train_ratio=0.6, validation_ratio=0.2)
    bounds = _three_way_boundaries(1_000, config, horizon=5)
    # Strict time order with no overlap between the three partitions.
    assert bounds["train_end"] < bounds["validation_start"] < bounds["validation_end"]
    assert bounds["validation_end"] == bounds["test_start"]
    assert bounds["fit_end"] < bounds["test_start"]
    # Rows whose labels would read prices inside the next partition are purged.
    assert bounds["validation_start"] - bounds["train_end"] == 5
    assert bounds["test_start"] - bounds["fit_end"] == 5


def test_tuned_hyperparameters_are_applied_not_only_reported(tmp_path):
    """The winning grid point must reach the fitted model, not just the report."""

    content = market_csv()
    with make_client(tmp_path) as client:
        preview = client.post(
            "/api/v1/workbench/preview",
            files={"file": ("market.csv", content, "text/csv")},
        )
        assert preview.status_code == 200, preview.text
        dataset_id = preview.json()["dataset_id"]
        mapping = preview.json()["suggested_mapping"]

        run = client.post(
            "/api/v1/workbench/train",
            json={"dataset_id": dataset_id, "mapping": mapping, "config": {"horizons": [1]}},
        )
        assert run.status_code == 200, run.text
        horizons = run.json()["diagnostics"]["horizons"]
        assert horizons, "run produced no per-horizon diagnostics"

        for horizon in horizons:
            tuning = horizon["tuning"]
            assert set(tuning) == {"logistic_regression", "xgboost", "lightgbm"}
            for model_name, result in tuning.items():
                best = result["best"]
                if best is None:
                    assert result["applied"] is None
                    continue
                # The configuration reported as applied is the winner of the grid...
                assert result["applied"] == {
                    key: value for key, value in best.items() if key != "roc_auc"
                }
                # ...and it is a real grid point, not the hard-coded default.
                if model_name == "logistic_regression":
                    assert result["applied"]["C"] in TUNING_C
                else:
                    assert result["applied"]["n_estimators"] in TUNING_N_ESTIMATORS
                    assert result["applied"]["max_depth"] in TUNING_MAX_DEPTH
                    assert result["applied"]["learning_rate"] in TUNING_LEARNING_RATE
                if model_name == "lightgbm":
                    assert result["applied"]["num_leaves"] in TUNING_NUM_LEAVES
            assert selected_hyperparameters(tuning) == {
                name: result["applied"] for name, result in tuning.items() if result["applied"]
            }
