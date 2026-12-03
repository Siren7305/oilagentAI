from __future__ import annotations

import pandas as pd
from pandas.tseries.offsets import BDay

from app.features import build_features
from app.forecasting import (
    aggregate_settled_metrics,
    train_and_forecast,
    train_and_forecast_horizon,
)


def test_future_observation_cannot_change_features(price_frame):
    as_of = price_frame.iloc[-21].trade_date.date()
    baseline = build_features(price_frame, as_of)
    changed = price_frame.copy()
    changed.loc[changed.index[-20:], "close"] = 99999.0
    after_future_change = build_features(changed, as_of)
    pd.testing.assert_frame_equal(baseline.training_x, after_future_change.training_x)
    pd.testing.assert_series_equal(baseline.training_y, after_future_change.training_y)
    pd.testing.assert_frame_equal(baseline.origin_x, after_future_change.origin_x)
    assert baseline.training_dates.max().date() <= as_of


def test_forecast_is_deterministic(price_frame):
    # A shorter frame keeps the unit test fast while retaining expanding time splits.
    frame = price_frame.iloc[:180]
    features = build_features(frame, frame.iloc[-1].trade_date.date())
    first = train_and_forecast(features)
    second = train_and_forecast(features)
    assert first.predictions == second.predictions
    assert first.validation_metrics == second.validation_metrics
    assert first.residual_quantiles == second.residual_quantiles
    assert set(first.predictions) == {"ridge", "hist_gradient_boosting", "mlp", "ensemble", "naive"}
    assert all(0.0 <= metric["f1_score"] <= 1.0 for metric in first.validation_metrics.values())
    assert all(
        metric["roc_auc"] is None or 0.0 <= metric["roc_auc"] <= 1.0
        for metric in first.validation_metrics.values()
    )


def test_direction_metrics_do_not_invent_auc_for_a_single_actual_class():
    metrics = aggregate_settled_metrics(
        [
            {
                "model_name": "ridge",
                "origin_price": 70.0,
                "actual": 71.0,
                "predicted": 70.5,
                "predicted_return": 0.01,
            },
            {
                "model_name": "ridge",
                "origin_price": 71.0,
                "actual": 72.0,
                "predicted": 70.8,
                "predicted_return": -0.002,
            },
        ]
    )["ridge"]

    assert metrics["f1_score"] == 2 / 3
    assert metrics["roc_auc"] is None


def test_five_session_recursive_forecast_is_deterministic(price_frame):
    frame = price_frame.iloc[:180].copy()
    as_of = frame.iloc[-1].trade_date.date()
    target_dates = [
        timestamp.date()
        for timestamp in pd.date_range(pd.Timestamp(as_of) + BDay(1), periods=5, freq="B")
    ]

    first = train_and_forecast_horizon(frame, as_of, target_dates)
    second = train_and_forecast_horizon(frame, as_of, target_dates)

    assert len(first) == 5
    assert [output.predictions for output in first] == [output.predictions for output in second]
    assert all(output.predictions["ensemble"]["predicted_price"] > 0 for output in first)
    first_width = first[0].predictions["ensemble"]["upper_80"] - first[0].predictions["ensemble"]["lower_80"]
    fifth_width = first[-1].predictions["ensemble"]["upper_80"] - first[-1].predictions["ensemble"]["lower_80"]
    assert fifth_width > first_width
