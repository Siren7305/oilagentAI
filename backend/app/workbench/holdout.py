"""Scoring on the retained test partition.

Champion selection happens on the validation partition (see ``training``);
everything here reads the test rows exactly once so the reported score is not
the score that picked the model.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..schemas import WorkbenchConfig

from .constants import MODEL_NAMES
from .diagnostics import _diagnostic_model_record
from .estimators import _model, _three_way_boundaries
from .metrics import _metric_record
from .pricing import _price_projection


@dataclass
class HoldoutScores:
    """What the test partition says about every model, plus how it was cut."""

    train_rows: int
    test_rows: int
    split: dict
    metrics: list[dict] = field(default_factory=list)
    diagnostics: list[dict] = field(default_factory=list)
    comparison_rows: list[dict] = field(default_factory=list)


def _first_date(series: pd.Series) -> str | None:
    return pd.Timestamp(series.iloc[0]).date().isoformat() if not series.empty else None


def _last_date(series: pd.Series) -> str | None:
    return pd.Timestamp(series.iloc[-1]).date().isoformat() if not series.empty else None


def _evidence_rows(evidence_test: pd.DataFrame, y_test: pd.Series, horizon: int) -> list[dict]:
    """One row per test observation, before any model has scored it."""

    rows = []
    for position, (index, item) in enumerate(evidence_test.iterrows(), start=1):
        actual_direction = int(y_test.loc[index])
        rows.append(
            {
                "row_number": position,
                "horizon": horizon,
                "origin_date": pd.Timestamp(item["origin_date"]).date().isoformat(),
                "target_date": pd.Timestamp(item["target_date"]).date().isoformat(),
                "origin_price": float(item["origin_price"]),
                "actual_price": float(item["actual_price"]),
                "actual_change_pct": float(item["actual_return"] * 100.0),
                "actual_direction": "up" if actual_direction == 1 else "down",
                "models": {},
            }
        )
    return rows


def _split_details(evidence: pd.DataFrame, bounds: dict, horizon: int) -> dict:
    fit_end = bounds["fit_end"]
    test_start = bounds["test_start"]
    train_dates = evidence.iloc[:fit_end]["origin_date"]
    train_only_dates = evidence.iloc[: bounds["train_end"]]["origin_date"]
    validation_slice = evidence.iloc[bounds["validation_start"] : bounds["validation_end"]]
    test_dates = evidence.iloc[test_start:]["origin_date"]
    return {
        "horizon": horizon,
        "train_partition_rows": test_start,
        # ``train_rows`` stays the fitting partition used for the test score
        # (train + validation) so existing consumers keep their meaning.
        "train_rows": fit_end,
        "purged_rows": test_start - fit_end,
        "test_rows": len(evidence) - test_start,
        "train_only_rows": bounds["train_end"],
        "validation_rows": int(len(validation_slice)),
        "train_from": _first_date(train_dates),
        "train_to": _last_date(train_dates),
        "train_only_from": _first_date(train_only_dates),
        "train_only_to": _last_date(train_only_dates),
        "validation_from": _first_date(validation_slice["origin_date"]),
        "validation_to": _last_date(validation_slice["origin_date"]),
        "test_from": _first_date(test_dates),
        "test_to": _last_date(test_dates),
    }


def _record_predictions(
    comparison_rows: list[dict],
    model_name: str,
    probabilities: np.ndarray,
    actual: np.ndarray,
    cut: float,
    calibration: dict,
) -> None:
    for row, probability, actual_value in zip(comparison_rows, probabilities, actual):
        predicted_value = int(probability >= cut)
        projection = _price_projection(float(row["origin_price"]), float(probability), calibration)
        row["models"][model_name] = {
            "probability_up": float(probability),
            "predicted_direction": "up" if predicted_value == 1 else "down",
            "correct": bool(predicted_value == int(actual_value)),
            "predicted_return": projection["predicted_return"],
            "predicted_price": projection["predicted_price"],
            "lower_80": projection["lower_80"],
            "upper_80": projection["upper_80"],
        }


def _score_models(
    x_train: pd.DataFrame,
    y_train: pd.Series,
    x_test: pd.DataFrame,
    y_test: pd.Series,
    horizon: int,
    config: WorkbenchConfig,
    price_calibrations: dict[str, dict],
    model_params: dict[str, dict],
    thresholds: dict[str, dict],
    comparison_rows: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Refit on train + validation, then score the untouched test rows."""

    metrics: list[dict] = []
    diagnostics: list[dict] = []
    actual = y_test.to_numpy()
    feature_names = [str(column) for column in x_train.columns]
    for model_name in MODEL_NAMES:
        model = _model(model_name, **model_params.get(model_name, {}))
        cut = (thresholds.get(model_name) or {}).get("threshold", config.probability_threshold)
        model.fit(x_train, y_train.to_numpy())
        probabilities = np.asarray(model.predict_proba(x_test)[:, 1])
        _record_predictions(
            comparison_rows, model_name, probabilities, actual, cut, price_calibrations[model_name]
        )
        metrics.append(_metric_record(model_name, horizon, actual, probabilities, cut))
        diagnostics.append(
            _diagnostic_model_record(
                model_name,
                horizon,
                actual,
                probabilities,
                cut,
                model,
                feature_names,
                fit_features=x_train,
            )
        )
    return metrics, diagnostics


def _chronological_holdout(
    clean: pd.DataFrame,
    y: pd.Series,
    evidence: pd.DataFrame,
    horizon: int,
    config: WorkbenchConfig,
    price_calibrations: dict[str, dict],
    model_params: dict[str, dict] | None = None,
    thresholds: dict[str, dict] | None = None,
) -> HoldoutScores:
    """Evaluate every model on the final chronological test partition.

    The models are refitted on train + validation and scored on the retained
    test rows.  Champion selection already happened on the validation
    partition, so this score is an honest out-of-sample read: the test rows
    took part in neither fitting nor selection.
    """

    bounds = _three_way_boundaries(len(clean), config, horizon)
    test_start = bounds["test_start"]
    # Purge the last ``horizon`` origins of the fitting partition. Their
    # labels would otherwise use prices located inside the test period.
    fit_end = bounds["fit_end"]
    x_train, x_test = clean.iloc[:fit_end], clean.iloc[test_start:]
    y_train, y_test = y.iloc[:fit_end], y.iloc[test_start:]
    evidence_test = evidence.iloc[test_start:]

    scores = HoldoutScores(
        train_rows=len(x_train),
        test_rows=len(x_test),
        split=_split_details(evidence, bounds, horizon),
        comparison_rows=_evidence_rows(evidence_test, y_test, horizon),
    )
    # A classifier cannot be fit when the chronological train portion has only
    # one direction. The caller records this as a warning instead of
    # fabricating a score.
    if y_test.empty or y_train.nunique() < 2:
        return scores
    scores.metrics, scores.diagnostics = _score_models(
        x_train,
        y_train,
        x_test,
        y_test,
        horizon,
        config,
        price_calibrations,
        model_params or {},
        thresholds or {},
        scores.comparison_rows,
    )
    return scores
