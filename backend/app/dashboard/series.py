"""The price and prediction chart series, one row per trading date."""

from __future__ import annotations

import math
from datetime import date

from ..market import trend_direction
from ..models import ForecastRun, MarketPrice

SERIES_KEYS = (
    "trade_date", "actual", "wti", "comparison", "ridge", "hist_gradient_boosting", "mlp",
    "ensemble", "lower_80", "upper_80", "forecast_change",
    "forecast_change_percent", "forecast_direction", "is_forecast",
)


def origin_price_of(predicted_price: float, predicted_return: float) -> float:
    """The price the prediction started from; only the log return is stored."""

    return predicted_price / math.exp(predicted_return)


def _add_prices(rows: dict[date, dict], prices: list[MarketPrice], benchmark: str) -> None:
    comparison_benchmark = "wti" if benchmark == "brent" else "brent"
    for price in prices:
        row = rows.setdefault(price.trade_date, {"trade_date": price.trade_date.isoformat()})
        if price.benchmark == benchmark:
            row["actual"] = price.close
        if price.benchmark == "wti":
            row["wti"] = price.close
        if price.benchmark == comparison_benchmark:
            row["comparison"] = price.close


def _add_predictions(rows: dict[date, dict], runs: list[ForecastRun]) -> None:
    for run in runs:
        row = rows.setdefault(run.target_date, {"trade_date": run.target_date.isoformat()})
        for prediction in run.predictions:
            row[prediction.model_name] = prediction.predicted_price
            if prediction.model_name != "ensemble":
                continue
            origin_price = origin_price_of(prediction.predicted_price, prediction.predicted_return)
            change = prediction.predicted_price - origin_price
            change_percent = change / origin_price * 100 if origin_price else None
            row["lower_80"] = prediction.lower_80
            row["upper_80"] = prediction.upper_80
            row["forecast_change"] = change
            row["forecast_change_percent"] = change_percent
            row["forecast_direction"] = trend_direction(change_percent)
            row["is_forecast"] = run.actual_price is None


def build_series(prices: list[MarketPrice], runs: list[ForecastRun], benchmark: str) -> list[dict]:
    rows: dict[date, dict] = {}
    _add_prices(rows, prices, benchmark)
    _add_predictions(rows, runs)
    return [
        {key: row.get(key) for key in SERIES_KEYS}
        for row in sorted(rows.values(), key=lambda item: item["trade_date"])
    ]
