from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import math
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import Ridge
from sklearn.metrics import f1_score, mean_absolute_error, mean_squared_error, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import FeatureSet, build_features


MODEL_VERSION = "ml-v2-recursive-5d"
MODEL_NAMES = ("ridge", "hist_gradient_boosting", "mlp")


@dataclass(frozen=True)
class ForecastOutput:
    predictions: dict[str, dict[str, float | None]]
    validation_metrics: dict[str, dict[str, float | int | None]]
    residual_quantiles: tuple[float, float]


def _models() -> dict[str, object]:
    return {
        "ridge": Pipeline([("scale", StandardScaler()), ("model", Ridge(alpha=10.0))]),
        "hist_gradient_boosting": HistGradientBoostingRegressor(
            learning_rate=0.05,
            max_iter=200,
            max_leaf_nodes=15,
            l2_regularization=1.0,
            random_state=42,
        ),
        "mlp": Pipeline(
            [
                ("scale", StandardScaler()),
                (
                    "model",
                    MLPRegressor(
                        hidden_layer_sizes=(64, 32),
                        activation="relu",
                        early_stopping=True,
                        max_iter=500,
                        random_state=42,
                        validation_fraction=0.15,
                        n_iter_no_change=20,
                    ),
                ),
            ]
        ),
    }


def _splitter(n_samples: int) -> TimeSeriesSplit:
    if n_samples >= 365:
        return TimeSeriesSplit(n_splits=5, test_size=60)
    # Unit/small deployments still preserve time order; production history uses 5x60.
    splits = min(5, max(2, n_samples // 60))
    test_size = max(10, min(60, n_samples // (splits + 1)))
    return TimeSeriesSplit(n_splits=splits, test_size=test_size)


def _directional_accuracy(actual_returns: np.ndarray, predicted_returns: np.ndarray) -> float:
    return float(np.mean(np.sign(actual_returns) == np.sign(predicted_returns)))


def _direction_classification_metrics(
    actual_returns: np.ndarray, predicted_returns: np.ndarray
) -> tuple[float, float | None]:
    """Evaluate the auxiliary up/down task without changing the regression target."""
    actual_up = np.asarray(actual_returns, dtype=float) > 0.0
    predicted_up = np.asarray(predicted_returns, dtype=float) > 0.0
    f1 = float(f1_score(actual_up, predicted_up, zero_division=0))
    auc = (
        float(roc_auc_score(actual_up, np.asarray(predicted_returns, dtype=float)))
        if np.unique(actual_up).size == 2
        else None
    )
    return f1, auc


def _fit_models(
    features: FeatureSet,
) -> tuple[dict[str, object], dict[str, dict[str, float | int | None]], tuple[float, float]]:
    x = features.training_x.to_numpy(dtype=float)
    y = features.training_y.to_numpy(dtype=float)
    origin_prices = features.training_origin_prices.to_numpy(dtype=float)
    splitter = _splitter(len(x))
    validation_returns: dict[str, np.ndarray] = {}
    validation_actual: np.ndarray | None = None
    validation_origin_prices: np.ndarray | None = None

    for model_name in MODEL_NAMES:
        fold_predictions: list[np.ndarray] = []
        fold_actual: list[np.ndarray] = []
        for train_index, test_index in splitter.split(x):
            model = _models()[model_name]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ConvergenceWarning)
                model.fit(x[train_index], y[train_index])
            fold_predictions.append(np.asarray(model.predict(x[test_index]), dtype=float))
            fold_actual.append(y[test_index])
        validation_returns[model_name] = np.concatenate(fold_predictions)
        if validation_actual is None:
            validation_actual = np.concatenate(fold_actual)
            validation_origin_prices = np.concatenate(
                [origin_prices[test_index] for _, test_index in splitter.split(x)]
            )

    assert validation_actual is not None
    assert validation_origin_prices is not None
    validation_returns["naive"] = np.zeros_like(validation_actual)
    validation_returns["ensemble"] = np.median(
        np.vstack([validation_returns[name] for name in MODEL_NAMES]), axis=0
    )

    # Convert each validation return using that observation's own origin price.
    actual_price_delta = validation_origin_prices * np.expm1(validation_actual)
    naive_mae = float(mean_absolute_error(actual_price_delta, np.zeros_like(actual_price_delta)))
    metrics: dict[str, dict[str, float | int | None]] = {}
    for name, predicted_return in validation_returns.items():
        predicted_price_delta = validation_origin_prices * np.expm1(predicted_return)
        mae = float(mean_absolute_error(actual_price_delta, predicted_price_delta))
        rmse = float(math.sqrt(mean_squared_error(actual_price_delta, predicted_price_delta)))
        f1, roc_auc = _direction_classification_metrics(validation_actual, predicted_return)
        metrics[name] = {
            "mae": mae,
            "rmse": rmse,
            "directional_accuracy": _directional_accuracy(validation_actual, predicted_return),
            "f1_score": f1,
            "roc_auc": roc_auc,
            "skill_vs_naive": None if naive_mae == 0 else 1.0 - mae / naive_mae,
            "observations": len(validation_actual),
        }

    ensemble_price_error = actual_price_delta - validation_origin_prices * np.expm1(
        validation_returns["ensemble"]
    )
    q10, q90 = (float(value) for value in np.quantile(ensemble_price_error, [0.10, 0.90]))

    fitted_models: dict[str, object] = {}
    for name in MODEL_NAMES:
        model = _models()[name]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            model.fit(x, y)
        fitted_models[name] = model

    return fitted_models, metrics, (q10, q90)


def _predict_origin(
    fitted_models: dict[str, object],
    origin_x: pd.DataFrame,
    origin_price: float,
    residual_quantiles: tuple[float, float],
    horizon_step: int = 1,
) -> dict[str, dict[str, float | None]]:
    forecasts: dict[str, dict[str, float | None]] = {}
    fitted_returns: list[float] = []
    origin_values = origin_x.to_numpy(dtype=float)
    for name in MODEL_NAMES:
        model = fitted_models[name]
        predicted_return = float(model.predict(origin_values)[0])
        fitted_returns.append(predicted_return)
        forecasts[name] = {
            "predicted_return": predicted_return,
            "predicted_price": origin_price * math.exp(predicted_return),
            "lower_80": None,
            "upper_80": None,
        }
    ensemble_return = float(np.median(fitted_returns))
    ensemble_price = origin_price * math.exp(ensemble_return)
    q10, q90 = residual_quantiles
    interval_scale = math.sqrt(max(1, horizon_step))
    forecasts["ensemble"] = {
        "predicted_return": ensemble_return,
        "predicted_price": ensemble_price,
        "lower_80": max(0.0, ensemble_price + q10 * interval_scale),
        "upper_80": max(0.0, ensemble_price + q90 * interval_scale),
    }
    forecasts["naive"] = {
        "predicted_return": 0.0,
        "predicted_price": origin_price,
        "lower_80": None,
        "upper_80": None,
    }
    return forecasts


def train_and_forecast(features: FeatureSet) -> ForecastOutput:
    fitted_models, metrics, residual_quantiles = _fit_models(features)
    forecasts = _predict_origin(
        fitted_models,
        features.origin_x,
        features.origin_price,
        residual_quantiles,
    )
    return ForecastOutput(forecasts, metrics, residual_quantiles)


def train_and_forecast_horizon(
    prices: pd.DataFrame,
    as_of_date: date,
    target_dates: list[date],
) -> list[ForecastOutput]:
    """Create a deterministic recursive path without fitting on generated prices.

    All models are fitted exactly once on observations available at ``as_of_date``.
    Later feature origins use the preceding ensemble prediction as the synthetic
    close, but those generated rows are never added to the training target.
    """
    if not target_dates:
        raise ValueError("target_dates must not be empty")
    if target_dates != sorted(set(target_dates)):
        raise ValueError("target_dates must be unique and sorted")
    if target_dates[0] <= as_of_date:
        raise ValueError("all target_dates must be after as_of_date")

    initial_features = build_features(prices, as_of_date)
    fitted_models, metrics, residual_quantiles = _fit_models(initial_features)
    working = prices.loc[:, ["trade_date", "close"]].copy()
    working["trade_date"] = pd.to_datetime(working["trade_date"], errors="raise")
    working = working[working["trade_date"].dt.date <= as_of_date]
    outputs: list[ForecastOutput] = []
    origin_features = initial_features

    for step, target_date in enumerate(target_dates, start=1):
        predictions = _predict_origin(
            fitted_models,
            origin_features.origin_x,
            origin_features.origin_price,
            residual_quantiles,
            horizon_step=step,
        )
        outputs.append(ForecastOutput(predictions, metrics, residual_quantiles))
        ensemble_price = float(predictions["ensemble"]["predicted_price"])
        working = pd.concat(
            [
                working,
                pd.DataFrame([{"trade_date": pd.Timestamp(target_date), "close": ensemble_price}]),
            ],
            ignore_index=True,
        )
        origin_features = build_features(working, target_date)

    return outputs


def aggregate_settled_metrics(rows: list[dict]) -> dict[str, dict[str, float | int | None]]:
    """Compute exact price metrics from settled forecast rows."""
    if not rows:
        return {}
    frame = pd.DataFrame(rows)
    naive = frame[frame["model_name"] == "naive"]
    naive_mae = float(np.abs(naive["actual"] - naive["predicted"]).mean()) if not naive.empty else 0.0
    result = {}
    for name, group in frame.groupby("model_name"):
        errors = group["actual"] - group["predicted"]
        actual_return = np.log(group["actual"] / group["origin_price"])
        predicted_return = (
            group["predicted_return"]
            if "predicted_return" in group
            else np.log(group["predicted"] / group["origin_price"])
        )
        actual_direction = np.sign(actual_return)
        predicted_direction = np.sign(predicted_return)
        f1, roc_auc = _direction_classification_metrics(
            actual_return.to_numpy(dtype=float), predicted_return.to_numpy(dtype=float)
        )
        mae = float(np.abs(errors).mean())
        result[str(name)] = {
            "mae": mae,
            "rmse": float(np.sqrt(np.mean(np.square(errors)))),
            "directional_accuracy": float(np.mean(actual_direction == predicted_direction)),
            "f1_score": f1,
            "roc_auc": roc_auc,
            "skill_vs_naive": None if naive_mae == 0 else 1.0 - mae / naive_mae,
            "observations": int(len(group)),
        }
    return result
