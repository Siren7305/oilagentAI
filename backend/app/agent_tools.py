"""Read-only payloads behind /internal/v1/tools/*, consumed by the n8n agent.

Each one answers a single question with data that already exists; nothing here
trains, writes or decides. The shapes are part of the n8n contract, so they are
kept verbatim.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .dashboard import build_dashboard, run_detail
from .features import FEATURE_VERSION, build_features
from .forecast_pipeline import price_frame, run_response
from .models import ForecastBatch, ForecastRun, MarketPrice

SOURCE = "U.S. Energy Information Administration (EIA)"


def latest_forecast(session: Session, mode: str = "live", benchmark: str = "brent") -> dict:
    run = session.scalar(
        select(ForecastRun)
        .options(selectinload(ForecastRun.predictions))
        .where(ForecastRun.mode == mode, ForecastRun.benchmark == benchmark)
        .order_by(ForecastRun.created_at.desc())
        .limit(1)
    )
    if run is None:
        return {"status": "no_data", "mode": mode, "benchmark": benchmark}
    return {
        **run_detail(run),
        "benchmark": run.benchmark,
        "source": SOURCE,
        "predictions": run_response(run)["predictions"],
    }


def model_metrics(session: Session, mode: str = "live", benchmark: str = "brent") -> dict:
    batch = session.scalar(
        select(ForecastBatch)
        .join(ForecastRun, ForecastRun.batch_id == ForecastBatch.id)
        .where(ForecastBatch.mode == mode, ForecastRun.benchmark == benchmark)
        .order_by(ForecastBatch.started_at.desc())
        .limit(1)
    )
    if batch is None:
        return {"status": "no_data", "mode": mode, "benchmark": benchmark, "metrics": []}
    dashboard = build_dashboard(session, mode, benchmark, None, None)
    return {"status": "ok", "batch_id": batch.id, "metrics": dashboard["metrics"]}


def series_window(
    session: Session, start: date | None, end: date | None, mode: str = "live", benchmark: str = "brent"
) -> dict:
    dashboard = build_dashboard(session, mode, benchmark, start, end)
    return {"status": "ok" if dashboard["series"] else "no_data", "series": dashboard["series"]}


def _latest_as_of(session: Session, benchmark: str) -> date | None:
    latest = session.scalar(
        select(ForecastRun)
        .where(ForecastRun.benchmark == benchmark)
        .order_by(ForecastRun.as_of_date.desc(), ForecastRun.created_at.desc())
        .limit(1)
    )
    return latest.as_of_date if latest else None


def feature_summary(session: Session, benchmark: str = "brent", as_of: date | None = None) -> dict:
    """Feature values at a cutoff; without one, at the newest run of this benchmark."""

    if as_of is None:
        as_of = _latest_as_of(session, benchmark)
        if as_of is None:
            return {"status": "no_data", "benchmark": benchmark}
    rows = list(
        session.scalars(
            select(MarketPrice)
            .where(MarketPrice.benchmark == benchmark, MarketPrice.trade_date <= as_of)
            .order_by(MarketPrice.trade_date)
        )
    )
    if not rows:
        return {"status": "no_data", "benchmark": benchmark, "as_of_date": as_of.isoformat()}
    features = build_features(price_frame(rows), as_of)
    return {
        "status": "ok",
        "benchmark": benchmark,
        "as_of_date": as_of.isoformat(),
        "feature_version": FEATURE_VERSION,
        "values": {name: float(features.origin_x.iloc[0][name]) for name in features.feature_names},
    }
