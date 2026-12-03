"""Scoring stored forecasts once the actual price arrives.

Settlement is the only place a prediction row gains an ``actual``; the metric
refresh that follows recomputes the published error figures for that batch.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .forecasting import aggregate_settled_metrics
from .models import ForecastBatch, ForecastRun, MarketPrice, ModelMetric


def refresh_settled_metrics(session: Session, batch_id: str) -> list[dict]:
    runs = list(
        session.scalars(
            select(ForecastRun)
            .options(selectinload(ForecastRun.predictions))
            .where(ForecastRun.batch_id == batch_id, ForecastRun.actual_price.is_not(None))
        )
    )
    rows = []
    for run in runs:
        origin = session.scalar(
            select(MarketPrice.close).where(
                MarketPrice.benchmark == run.benchmark, MarketPrice.trade_date == run.as_of_date
            )
        )
        if origin is None:
            continue
        for prediction in run.predictions:
            rows.append(
                {
                    "model_name": prediction.model_name,
                    "origin_price": origin,
                    "actual": run.actual_price,
                    "predicted": prediction.predicted_price,
                    "predicted_return": prediction.predicted_return,
                }
            )
    aggregate = aggregate_settled_metrics(rows)
    batch = session.get(ForecastBatch, batch_id)
    window = "replay_5" if batch and batch.mode == "replay" else "live_settled"
    payload = []
    for name, metric in aggregate.items():
        existing = session.scalar(
            select(ModelMetric).where(
                ModelMetric.batch_id == batch_id,
                ModelMetric.run_id.is_(None),
                ModelMetric.model_name == name,
                ModelMetric.window == window,
            )
        )
        if existing is None:
            existing = ModelMetric(
                batch_id=batch_id, run_id=None, model_name=name, window=window, **metric
            )
            session.add(existing)
        else:
            for key, value in metric.items():
                setattr(existing, key, value)
            existing.calculated_at = datetime.now(timezone.utc)
        payload.append({"model_name": name, "window": window, **metric})
    return payload


def settle_forecasts(
    session: Session,
    target_date: date,
    benchmark: str = "brent",
    batch_id: str | None = None,
) -> dict:
    actual = session.scalar(
        select(MarketPrice).where(
            MarketPrice.benchmark == benchmark, MarketPrice.trade_date == target_date
        )
    )
    if actual is None:
        return {
            "status": "no_actual",
            "target_date": target_date.isoformat(),
            "settled_runs": 0,
            "metrics": [],
        }
    query = select(ForecastRun).where(
        ForecastRun.target_date == target_date,
        ForecastRun.benchmark == benchmark,
    )
    if batch_id:
        query = query.where(ForecastRun.batch_id == batch_id)
    runs = list(session.scalars(query))
    touched_batches = set()
    for run in runs:
        run.actual_price = actual.close
        run.status = "settled"
        run.settled_at = datetime.now(timezone.utc)
        touched_batches.add(run.batch_id)
    session.commit()
    metrics_payload = []
    for touched_batch in touched_batches:
        metrics_payload.extend(refresh_settled_metrics(session, touched_batch))
        batch = session.get(ForecastBatch, touched_batch)
        unsettled_runs = session.scalar(
            select(func.count())
            .select_from(ForecastRun)
            .where(ForecastRun.batch_id == touched_batch, ForecastRun.actual_price.is_(None))
        )
        if batch is not None and unsettled_runs == 0:
            batch.status = "completed"
            batch.completed_at = datetime.now(timezone.utc)
    session.commit()
    return {
        "status": "settled" if runs else "no_matching_forecast",
        "target_date": target_date.isoformat(),
        "settled_runs": len(runs),
        "metrics": metrics_payload,
    }
