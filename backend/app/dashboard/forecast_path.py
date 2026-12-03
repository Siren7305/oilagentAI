"""The five-session forecast path: its summary card and its timeline rows."""

from __future__ import annotations

from dataclasses import dataclass

from ..market import FLAT_TREND_THRESHOLD_PERCENT, trend_direction
from ..models import ForecastRun, ModelPrediction
from .series import origin_price_of

PATH_SESSIONS = 5
DIRECTIONS = ("up", "down", "flat")


@dataclass(frozen=True)
class ForecastPoint:
    """One session of the path, with the change it implies from its origin."""

    run: ForecastRun
    prediction: ModelPrediction
    origin_price: float
    change: float
    change_percent: float | None
    direction: str | None


def _ensemble_of(run: ForecastRun) -> ModelPrediction | None:
    return next((item for item in run.predictions if item.model_name == "ensemble"), None)


def build_path(runs: list[ForecastRun], mode: str) -> list[ForecastPoint]:
    """Live reads forward from the newest batch; replay reads the last sessions."""

    scoped = runs[:PATH_SESSIONS] if mode == "live" else runs[-PATH_SESSIONS:]
    points: list[ForecastPoint] = []
    for run in scoped:
        prediction = _ensemble_of(run)
        if prediction is None:
            continue
        origin_price = origin_price_of(prediction.predicted_price, prediction.predicted_return)
        change = prediction.predicted_price - origin_price
        change_percent = change / origin_price * 100 if origin_price else None
        points.append(
            ForecastPoint(
                run=run,
                prediction=prediction,
                origin_price=origin_price,
                change=change,
                change_percent=change_percent,
                direction=trend_direction(change_percent),
            )
        )
    return points


def build_summary(points: list[ForecastPoint]) -> dict | None:
    if not points:
        return None
    start_price = points[0].origin_price
    end_price = points[-1].prediction.predicted_price
    total_change = end_price - start_price
    total_change_percent = total_change / start_price * 100 if start_price else None
    summary_direction = trend_direction(total_change_percent)
    direction_counts = {
        direction: sum(1 for point in points if point.direction == direction)
        for direction in DIRECTIONS
    }
    matching_sessions = direction_counts.get(summary_direction, 0) if summary_direction else 0
    return {
        "horizon": len(points),
        "start_date": points[0].run.target_date.isoformat(),
        "end_date": points[-1].run.target_date.isoformat(),
        "start_price": start_price,
        "end_price": end_price,
        "change": total_change,
        "change_percent": total_change_percent,
        "direction": summary_direction,
        "flat_threshold_percent": FLAT_TREND_THRESHOLD_PERCENT,
        "lower_80": points[-1].prediction.lower_80,
        "upper_80": points[-1].prediction.upper_80,
        "trend_suggestion": {
            "direction": summary_direction,
            "matching_sessions": matching_sessions,
            "up_sessions": direction_counts["up"],
            "down_sessions": direction_counts["down"],
            "flat_sessions": direction_counts["flat"],
            "agreement_percent": matching_sessions / len(points) * 100,
        },
    }


def build_timeline(points: list[ForecastPoint]) -> list[dict]:
    return [
        {
            "session": index,
            "target_date": point.run.target_date.isoformat(),
            "status": point.run.status,
            "actual": point.run.actual_price,
            "ensemble": point.prediction.predicted_price,
            "change": point.change,
            "change_percent": point.change_percent,
            "direction": point.direction,
            "error": (
                point.run.actual_price - point.prediction.predicted_price
                if point.run.actual_price is not None
                else None
            ),
        }
        for index, point in enumerate(points, start=1)
    ]
