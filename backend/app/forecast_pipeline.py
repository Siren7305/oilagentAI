"""Producing and reading back a horizon of forecasts.

A forecast call resolves its batch, reuses runs that already exist for the same
(batch, benchmark, as_of, target, model version), and only trains when at least
one session of the horizon is missing.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .dashboard import run_detail
from .features import FEATURE_VERSION, build_features
from .forecasting import MODEL_VERSION, ForecastOutput, train_and_forecast_horizon
from .market import BENCHMARK_LABELS, dataset_hash, next_weekday, next_weekdays
from .models import ForecastBatch, ForecastRun, MarketPrice, ModelMetric, ModelPrediction

MAX_HORIZON = 5


def create_batch(session: Session, mode: str, metadata: dict | None = None) -> ForecastBatch:
    batch = ForecastBatch(mode=mode, metadata_json=metadata or {})
    session.add(batch)
    session.commit()
    return batch


def _resolve_batch(
    session: Session, mode: str, batch_id: str | None, horizon: int, benchmark: str
) -> ForecastBatch:
    batch = session.get(ForecastBatch, batch_id) if batch_id else None
    if batch is None:
        if batch_id:
            raise LookupError("batch_id was not found")
        return create_batch(session, mode, {"forecast_horizon": horizon, "benchmark": benchmark})
    if batch.mode != mode:
        raise ValueError("batch mode does not match forecast mode")
    batch_benchmark = batch.metadata_json.get("benchmark")
    if batch_benchmark and batch_benchmark != benchmark:
        raise ValueError("batch benchmark does not match forecast benchmark")
    if not batch_benchmark:
        batch.metadata_json = {**batch.metadata_json, "benchmark": benchmark}
    return batch


def _existing_runs(
    session: Session, batch: ForecastBatch, benchmark: str, as_of_date: date, target_dates: list[date]
) -> list[ForecastRun]:
    return list(
        session.scalars(
            select(ForecastRun)
            .options(selectinload(ForecastRun.predictions))
            .where(
                ForecastRun.batch_id == batch.id,
                ForecastRun.benchmark == benchmark,
                ForecastRun.as_of_date == as_of_date,
                ForecastRun.target_date.in_(target_dates),
                ForecastRun.model_version == MODEL_VERSION,
            )
            .order_by(ForecastRun.target_date)
        )
    )


def _price_history(session: Session, benchmark: str, as_of_date: date) -> list[MarketPrice]:
    rows = list(
        session.scalars(
            select(MarketPrice)
            .where(MarketPrice.benchmark == benchmark, MarketPrice.trade_date <= as_of_date)
            .order_by(MarketPrice.trade_date)
        )
    )
    if not rows:
        raise ValueError(
            f"No {BENCHMARK_LABELS[benchmark]} observations exist at or before as_of_date"
        )
    return rows


def price_frame(rows: list[MarketPrice]) -> pd.DataFrame:
    return pd.DataFrame([{"trade_date": row.trade_date, "close": row.close} for row in rows])


def _persist_run(
    session: Session,
    batch: ForecastBatch,
    mode: str,
    benchmark: str,
    as_of_date: date,
    target_date: date,
    content_hash: str,
    output: ForecastOutput,
) -> ForecastRun:
    run = ForecastRun(
        batch_id=batch.id,
        mode=mode,
        benchmark=benchmark,
        as_of_date=as_of_date,
        target_date=target_date,
        dataset_hash=content_hash,
        feature_version=FEATURE_VERSION,
        model_version=MODEL_VERSION,
        status="forecasted",
    )
    session.add(run)
    session.flush()
    for model_name, prediction in output.predictions.items():
        session.add(
            ModelPrediction(
                run_id=run.id,
                model_name=model_name,
                predicted_return=float(prediction["predicted_return"]),
                predicted_price=float(prediction["predicted_price"]),
                lower_80=prediction["lower_80"],
                upper_80=prediction["upper_80"],
            )
        )
    for model_name, metric in output.validation_metrics.items():
        session.add(
            ModelMetric(
                batch_id=batch.id,
                run_id=run.id,
                model_name=model_name,
                window="validation",
                **metric,
            )
        )
    return run


def run_response(run: ForecastRun) -> dict:
    return {
        "status": run.status,
        "batch_id": run.batch_id,
        "run_id": run.id,
        "benchmark": run.benchmark,
        "as_of_date": run.as_of_date.isoformat(),
        "target_date": run.target_date.isoformat(),
        "predictions": [
            {
                "model_name": item.model_name,
                "predicted_price": item.predicted_price,
                "predicted_return": item.predicted_return,
                "lower_80": item.lower_80,
                "upper_80": item.upper_80,
            }
            for item in sorted(run.predictions, key=lambda row: row.model_name)
        ],
    }


def horizon_response(runs: list[ForecastRun]) -> dict:
    ordered = sorted(runs, key=lambda run: run.target_date)
    return {
        **run_response(ordered[0]),
        "horizon": len(ordered),
        "target_dates": [run.target_date.isoformat() for run in ordered],
        "runs": [run_response(run) for run in ordered],
    }


def create_forecast(
    session: Session,
    mode: str,
    as_of_date: date,
    target_date: date | None = None,
    batch_id: str | None = None,
    horizon: int = 1,
    benchmark: str = "brent",
) -> dict:
    benchmark = benchmark.lower()
    if benchmark not in BENCHMARK_LABELS:
        raise ValueError(f"Unsupported benchmark: {benchmark}")
    if not 1 <= horizon <= MAX_HORIZON:
        raise ValueError(f"horizon must be between 1 and {MAX_HORIZON} trading sessions")

    batch = _resolve_batch(session, mode, batch_id, horizon, benchmark)
    first_target = target_date or next_weekday(as_of_date)
    target_dates = [first_target, *next_weekdays(first_target, horizon - 1)]
    existing_runs = _existing_runs(session, batch, benchmark, as_of_date, target_dates)
    if len(existing_runs) == horizon:
        return horizon_response(existing_runs)

    price_rows = _price_history(session, benchmark, as_of_date)
    frame = price_frame(price_rows)
    features = build_features(frame, as_of_date)
    if features.origin_date != as_of_date:
        raise ValueError(
            f"as_of_date {as_of_date} has no observation; latest available is {features.origin_date}"
        )
    outputs = train_and_forecast_horizon(frame, as_of_date, target_dates)
    existing_by_target = {run.target_date: run for run in existing_runs}
    content_hash = dataset_hash(price_rows)
    result_runs = [
        existing_by_target.get(current_target)
        or _persist_run(
            session, batch, mode, benchmark, as_of_date, current_target, content_hash, output
        )
        for current_target, output in zip(target_dates, outputs, strict=True)
    ]
    session.commit()
    for run in result_runs:
        session.refresh(run)
    return horizon_response(result_runs)


def batch_detail(session: Session, batch_id: str) -> dict:
    batch = session.scalar(
        select(ForecastBatch).options(selectinload(ForecastBatch.runs)).where(ForecastBatch.id == batch_id)
    )
    if batch is None:
        raise LookupError("batch was not found")
    return {
        "id": batch.id,
        "mode": batch.mode,
        "status": batch.status,
        "started_at": batch.started_at.isoformat(),
        "completed_at": batch.completed_at.isoformat() if batch.completed_at else None,
        "runs": [run_detail(run) for run in sorted(batch.runs, key=lambda item: item.target_date)],
    }

