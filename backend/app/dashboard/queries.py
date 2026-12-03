"""Every read the dashboard needs, in one place.

The dashboard is assembled from four independent queries; keeping them here
means the shaping modules take plain rows and stay free of the session.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..models import ForecastBatch, ForecastRun, MarketPrice, ModelMetric


def latest_batch(session: Session, mode: str, benchmark: str) -> ForecastBatch | None:
    return session.scalar(
        select(ForecastBatch)
        .join(ForecastRun, ForecastRun.batch_id == ForecastBatch.id)
        .where(ForecastBatch.mode == mode, ForecastRun.benchmark == benchmark)
        .order_by(ForecastBatch.started_at.desc())
        .limit(1)
    )


def newest_run_of_batch(session: Session, batch: ForecastBatch, benchmark: str) -> ForecastRun | None:
    return session.scalar(
        select(ForecastRun)
        .options(selectinload(ForecastRun.predictions))
        .where(ForecastRun.batch_id == batch.id, ForecastRun.benchmark == benchmark)
        .order_by(ForecastRun.target_date.desc())
        .limit(1)
    )


def prices_between(session: Session, start: date, end: date) -> list[MarketPrice]:
    return list(
        session.scalars(
            select(MarketPrice)
            .where(MarketPrice.trade_date.between(start, end))
            .order_by(MarketPrice.trade_date)
        )
    )


def runs_in_window(
    session: Session, batch: ForecastBatch, benchmark: str, start: date, end: date
) -> list[ForecastRun]:
    return list(
        session.scalars(
            select(ForecastRun)
            .options(selectinload(ForecastRun.predictions))
            .where(
                ForecastRun.batch_id == batch.id,
                ForecastRun.benchmark == benchmark,
                ForecastRun.target_date.between(start, end),
            )
            .order_by(ForecastRun.target_date)
        )
    )


def validation_metrics(session: Session, run: ForecastRun | None) -> list[ModelMetric]:
    if run is None:
        return []
    return list(
        session.scalars(
            select(ModelMetric).where(ModelMetric.run_id == run.id).order_by(ModelMetric.mae)
        )
    )


def settled_metrics(session: Session, batch: ForecastBatch) -> list[ModelMetric]:
    """Batch-level rows: those with no run are the settled window, not validation."""

    return list(
        session.scalars(
            select(ModelMetric)
            .where(ModelMetric.batch_id == batch.id, ModelMetric.run_id.is_(None))
            .order_by(ModelMetric.mae)
        )
    )
