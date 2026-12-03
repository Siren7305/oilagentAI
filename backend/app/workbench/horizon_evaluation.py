"""Fit, score and diagnose all three models for one forecast horizon.

The order of the steps here is the guarantee against leakage: label, winsorize
on train bounds only, tune on validation, then score the untouched test
partition. :mod:`training` runs this once per horizon and assembles the result.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..schemas import WorkbenchConfig

from .constants import MIN_TRAINING_ROWS, MODEL_NAMES
from .diagnostics import _dataset_diagnostics
from .estimators import _model, _three_way_boundaries, _tune_model, optimal_threshold, selected_hyperparameters
from .features import _winsorize_bounds
from .holdout import _chronological_holdout
from .metrics import _metric_record
from .pricing import _training_oof_price_calibration


@dataclass(frozen=True)
class Partitions:
    """The train and validation slices every step of one horizon shares."""

    selection_x: pd.DataFrame
    selection_y: pd.Series
    validation_x: pd.DataFrame
    validation_y: pd.Series


@dataclass
class HorizonEvaluation:
    """Everything one forecast horizon contributes to the run result."""

    horizon: int
    clean: pd.DataFrame
    labels: pd.Series
    origin: pd.DataFrame
    features_before_capping: pd.DataFrame
    validation_metrics: list[dict]
    holdout_metrics: list[dict]
    diagnostics: dict
    comparison_rows: list[dict]
    split: dict
    price_calibrations: dict[str, dict]
    model_params: dict[str, dict]
    thresholds: dict[str, dict]
    train_rows: int
    test_rows: int


def _label_horizon(
    features: pd.DataFrame,
    close: pd.Series,
    horizon: int,
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Attach Y_t = 1 when r(t,k) = (P(t+k) - P(t)) / P(t) > 0 and drop gaps."""

    future_return = close.shift(-horizon) / close - 1.0
    joined = features.copy()
    joined["__label"] = (future_return > 0.0).astype(float).where(future_return.notna())
    clean = joined.dropna()
    if len(clean) < MIN_TRAINING_ROWS:
        raise ValueError(
            f"T+{horizon} chỉ còn {len(clean)} dòng sau tạo đặc trưng; cần ít nhất {MIN_TRAINING_ROWS}"
        )
    labels = clean.pop("__label").astype(int)
    if labels.nunique() < 2:
        raise ValueError(f"T+{horizon} chỉ có một lớp xu hướng; không thể huấn luyện classifier")
    return clean, labels, future_return


def _evidence_frame(
    frame: pd.DataFrame,
    close: pd.Series,
    future_return: pd.Series,
    index: pd.Index,
    horizon: int,
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "origin_date": frame.loc[index, "date"],
            "target_date": frame["date"].shift(-horizon).loc[index],
            "origin_price": close.loc[index],
            "actual_price": close.shift(-horizon).loc[index],
            "actual_return": future_return.loc[index],
        },
        index=index,
    )


def _winsorized(clean: pd.DataFrame, origin: pd.DataFrame, train_end: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Winsorize 1%/99% trước bước chuẩn hóa.

    Ngưỡng đọc từ phần train để phân phối của tập xác thực và kiểm tra không rò
    vào mô hình.
    """

    lower, upper = _winsorize_bounds(clean.iloc[:train_end])
    return clean.clip(lower=lower, upper=upper, axis=1), origin.clip(lower=lower, upper=upper, axis=1)


def _require_two_classes(labels: pd.Series, horizon: int, complaint: str) -> None:
    if labels.empty or labels.nunique() < 2:
        raise ValueError(f"T+{horizon}: {complaint}")


def _tuned_parameters(partitions: Partitions) -> tuple[dict, dict[str, dict]]:
    """Score the grid on validation and freeze the winning point per model.

    Every later fit for this horizon reuses it, so the validation score, the
    test score and the published forecast all come from one configuration.
    """

    tuning = {
        model_name: _tune_model(
            model_name,
            partitions.selection_x,
            partitions.selection_y,
            partitions.validation_x,
            partitions.validation_y,
        )
        for model_name in MODEL_NAMES
    }
    model_params = selected_hyperparameters(tuning)
    for model_name, result in tuning.items():
        result["applied"] = model_params.get(model_name)
    return tuning, model_params


def _score_on_validation(
    clean: pd.DataFrame,
    labels: pd.Series,
    future_return: pd.Series,
    horizon: int,
    config: WorkbenchConfig,
    model_params: dict[str, dict],
    partitions: Partitions,
) -> tuple[list[dict], dict[str, dict], dict[str, dict]]:
    """Validation metrics, operating point and price calibration per model."""

    validation_metrics: list[dict] = []
    price_calibrations: dict[str, dict] = {}
    thresholds: dict[str, dict] = {}
    validation_y = partitions.validation_y
    for model_name in MODEL_NAMES:
        model = _model(model_name, **model_params.get(model_name, {}))
        # The scaler lives inside the pipeline, so it is fitted on the
        # training partition alone and never sees validation or test rows.
        model.fit(partitions.selection_x, partitions.selection_y.to_numpy())
        probabilities = np.asarray(model.predict_proba(partitions.validation_x)[:, 1])
        # The operating point is searched here and reused everywhere after, so
        # validation, test and the published forecast share one cut.
        thresholds[model_name] = optimal_threshold(
            validation_y.to_numpy(), probabilities, config.probability_threshold
        )
        validation_metrics.append(
            _metric_record(
                model_name,
                horizon,
                validation_y.to_numpy(),
                probabilities,
                thresholds[model_name]["threshold"],
            )
        )
        price_calibrations[model_name] = _training_oof_price_calibration(
            clean, labels, future_return, horizon, config, model_name, model_params.get(model_name)
        )
    return validation_metrics, price_calibrations, thresholds


def evaluate_horizon(
    frame: pd.DataFrame,
    features: pd.DataFrame,
    close: pd.Series,
    horizon: int,
    config: WorkbenchConfig,
) -> HorizonEvaluation:
    clean, labels, future_return = _label_horizon(features, close, horizon)
    complete_origins = features.dropna()
    if complete_origins.empty:
        raise ValueError("Không tạo được đặc trưng đầy đủ tại ngày cutoff")
    # Describe the features as built, before any capping or scaling.
    features_before_capping = clean.copy()

    bounds = _three_way_boundaries(len(clean), config, horizon)
    clean, origin = _winsorized(clean, complete_origins.tail(1), bounds["train_end"])
    evidence = _evidence_frame(frame, close, future_return, clean.index, horizon)

    # Champion selection reads the validation partition only. The test
    # partition stays untouched here so the score reported on it later is
    # not the score that picked the model.
    partitions = Partitions(
        selection_x=clean.iloc[: bounds["train_end"]],
        selection_y=labels.iloc[: bounds["train_end"]],
        validation_x=clean.iloc[bounds["validation_start"] : bounds["validation_end"]],
        validation_y=labels.iloc[bounds["validation_start"] : bounds["validation_end"]],
    )
    _require_two_classes(
        partitions.selection_y,
        horizon,
        "tập huấn luyện chỉ có một lớp; hãy tăng tỷ lệ train hoặc thêm dữ liệu",
    )
    _require_two_classes(
        partitions.validation_y,
        horizon,
        "tập xác thực không đủ hai lớp; hãy tăng tỷ lệ tập xác thực",
    )

    tuning, model_params = _tuned_parameters(partitions)
    validation_metrics, price_calibrations, thresholds = _score_on_validation(
        clean, labels, future_return, horizon, config, model_params, partitions
    )

    holdout = _chronological_holdout(
        clean, labels, evidence, horizon, config, price_calibrations, model_params, thresholds
    )
    holdout.split["metrics"] = holdout.metrics

    return HorizonEvaluation(
        horizon=horizon,
        clean=clean,
        labels=labels,
        origin=origin,
        features_before_capping=features_before_capping,
        validation_metrics=validation_metrics,
        holdout_metrics=holdout.metrics,
        diagnostics=_dataset_diagnostics(
            clean, labels, horizon, holdout.diagnostics, tuning, thresholds
        ),
        comparison_rows=holdout.comparison_rows,
        split=holdout.split,
        price_calibrations=price_calibrations,
        model_params=model_params,
        thresholds=thresholds,
        train_rows=holdout.train_rows,
        test_rows=holdout.test_rows,
    )
