"""Refit on the full sample and project the next trading sessions."""

from __future__ import annotations

import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
from pandas.tseries.offsets import CustomBusinessDay

from ..schemas import WorkbenchConfig

from .constants import MODEL_NAMES
from .estimators import _model, confidence_at, direction_at
from .horizon_evaluation import HorizonEvaluation
from .pricing import _price_projection


def _forecast_dates(cutoff: pd.Timestamp, periods: int) -> pd.DatetimeIndex:
    business_day = CustomBusinessDay(calendar=USFederalHolidayCalendar())
    return pd.date_range(start=cutoff + business_day, periods=periods, freq=business_day)


def _project_all_models(
    evaluation: HorizonEvaluation,
    config: WorkbenchConfig,
    cutoff_price: float,
) -> tuple[dict[str, float], dict[str, float], dict[str, dict]]:
    """Probability, operating point and price band of each model at the cutoff."""

    probabilities: dict[str, float] = {}
    model_thresholds: dict[str, float] = {}
    model_prices: dict[str, dict] = {}
    for model_name in MODEL_NAMES:
        model = _model(model_name, **evaluation.model_params.get(model_name, {}))
        model.fit(evaluation.clean, evaluation.labels.to_numpy())
        probabilities[model_name] = float(model.predict_proba(evaluation.origin)[0, 1])
        model_thresholds[model_name] = float(
            (evaluation.thresholds.get(model_name) or {}).get(
                "threshold", config.probability_threshold
            )
        )
        model_prices[model_name] = _price_projection(
            cutoff_price,
            probabilities[model_name],
            evaluation.price_calibrations[model_name],
        )
    return probabilities, model_thresholds, model_prices


def build_forecasts(
    evaluations: dict[int, HorizonEvaluation],
    config: WorkbenchConfig,
    display_model: str,
    cutoff: pd.Timestamp,
    cutoff_price: float,
) -> list[dict]:
    """One forecast row per horizon, carrying all three models.

    ``model_probabilities``, ``model_thresholds`` and ``model_prices`` always
    hold every model, and the top-level fields simply repeat whichever model is
    currently displayed.  That model is a fixed default the reader can change -
    it is not the winner of any comparison, because no comparison is run.

    The published direction is cut at the point tuned on validation, not at the
    configured starting threshold, so the forecast card and the confusion
    matrix below it are read off the same point.
    """

    business_dates = _forecast_dates(cutoff, max(config.horizons))
    forecasts: list[dict] = []
    for horizon in config.horizons:
        evaluation = evaluations[horizon]
        probabilities, model_thresholds, model_prices = _project_all_models(
            evaluation, config, cutoff_price
        )
        probability = probabilities[display_model]
        threshold = model_thresholds[display_model]
        selected_price = model_prices[display_model]
        forecasts.append(
            {
                "horizon": horizon,
                "target_date": business_dates[horizon - 1].date().isoformat(),
                "origin_price": cutoff_price,
                "direction": direction_at(probability, threshold),
                "probability_up": probability,
                "threshold": threshold,
                "confidence": confidence_at(probability, threshold),
                "model_name": display_model,
                "model_probabilities": probabilities,
                "model_thresholds": model_thresholds,
                "model_prices": model_prices,
                "predicted_return": selected_price["predicted_return"],
                "predicted_price": selected_price["predicted_price"],
                "lower_80": selected_price["lower_80"],
                "upper_80": selected_price["upper_80"],
                "price_projection_method": selected_price["method"],
            }
        )
    return forecasts
