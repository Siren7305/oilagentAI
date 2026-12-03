"""The dashboard read model.

One pass over batches, prices, runs and metrics, shaped into the payload the UI
renders. Nothing here writes, so it stays outside :class:`OilService`.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.orm import Session

from ..market import BENCHMARK_LABELS
from ..models import ForecastBatch, ForecastRun, MarketPrice
from . import forecast_path, metrics as metric_view, queries
from .series import build_series

DEFAULT_WINDOW_DAYS = 180
LIVE_LOOKAHEAD_DAYS = 10
SOURCE = "U.S. Energy Information Administration (EIA)"


def run_detail(run: ForecastRun) -> dict:
    return {
        "id": run.id,
        "batch_id": run.batch_id,
        "benchmark": run.benchmark,
        "status": run.status,
        "as_of_date": run.as_of_date.isoformat(),
        "target_date": run.target_date.isoformat(),
        "dataset_hash": run.dataset_hash,
        "feature_version": run.feature_version,
        "model_version": run.model_version,
    }


def _window(mode: str, start: date | None, end: date | None) -> tuple[date, date]:
    """Live looks a little ahead so the forecast sessions stay on the chart."""

    end = end or (date.today() + timedelta(days=LIVE_LOOKAHEAD_DAYS) if mode == "live" else date.today())
    return start or (end - timedelta(days=DEFAULT_WINDOW_DAYS)), end


def _headline_run(runs: list[ForecastRun], fallback: ForecastRun | None, mode: str) -> ForecastRun | None:
    """Live quotes the nearest session ahead; replay quotes the last one settled."""

    if not runs:
        return fallback
    return runs[0] if mode == "live" else runs[-1]


def _meta(mode: str, benchmark: str, batch: ForecastBatch | None, prices: list[MarketPrice]) -> dict:
    max_fetched = max((price.fetched_at for price in prices), default=None)
    as_of = max((price.trade_date for price in prices if price.benchmark == benchmark), default=None)
    return {
        "mode": mode,
        "benchmark": benchmark,
        "benchmark_label": BENCHMARK_LABELS[benchmark],
        "currency": "USD",
        "unit": "USD/barrel",
        "source": SOURCE,
        "updated_at": max_fetched.isoformat() if max_fetched else None,
        "as_of_date": as_of.isoformat() if as_of else None,
        "batch_id": batch.id if batch else None,
        "data_freshness": "Cập nhật tự động hằng ngày",
    }


def _kpis(series: list[dict], headline_run: ForecastRun | None) -> dict:
    latest_actual_row = next((row for row in reversed(series) if row["actual"] is not None), None)
    latest_actual = latest_actual_row["actual"] if latest_actual_row else None
    ensemble = (
        next((item for item in headline_run.predictions if item.model_name == "ensemble"), None)
        if headline_run
        else None
    )
    ensemble_price = ensemble.predicted_price if ensemble else None
    return {
        "latest_actual": latest_actual,
        "ensemble_forecast": ensemble_price,
        "forecast_change_percent": (
            ((ensemble_price / latest_actual) - 1) * 100
            if ensemble_price is not None and latest_actual
            else None
        ),
    }


def build_dashboard(
    session: Session,
    mode: str,
    benchmark: str,
    start: date | None,
    end: date | None,
) -> dict:
    batch = queries.latest_batch(session, mode, benchmark)
    start, end = _window(mode, start, end)
    prices = queries.prices_between(session, start, end)
    runs = queries.runs_in_window(session, batch, benchmark, start, end) if batch else []
    newest_of_batch = queries.newest_run_of_batch(session, batch, benchmark) if batch else None
    headline_run = _headline_run(runs, newest_of_batch, mode)

    metrics: list[dict] = []
    if batch:
        metrics = metric_view.build_metrics(
            queries.validation_metrics(session, headline_run),
            queries.settled_metrics(session, batch),
        )

    series = build_series(prices, runs, benchmark)
    points = forecast_path.build_path(runs, mode)
    return {
        "meta": _meta(mode, benchmark, batch, prices),
        "kpis": _kpis(series, headline_run),
        "series": series,
        "timeline": forecast_path.build_timeline(points),
        "metrics": metrics,
        "forecast_summary": forecast_path.build_summary(points),
        "latest_run": run_detail(headline_run) if headline_run else None,
    }
