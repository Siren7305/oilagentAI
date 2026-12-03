"""Pull a bounded EIA window, then optionally rebuild the five live sessions.

EIA is a daily official feed, so the UI labels this near-real-time rather than
claiming intraday tick data. One benchmark failing to forecast does not fail the
refresh: its reason is reported in that benchmark's row.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - import only for the type hint
    from .services import OilService

LIVE_HORIZON = 5
SOURCE = "U.S. Energy Information Administration (EIA)"
FRESHNESS = "daily near-real-time (latest published EIA observation)"


def _forecast_row(service: OilService, benchmark: str, as_of_value: str | None) -> dict:
    if not as_of_value:
        return {"benchmark": benchmark, "status": "no_data", "as_of_date": None, "horizon": 0}
    try:
        result = service.forecast(
            "live", date.fromisoformat(as_of_value), horizon=LIVE_HORIZON, benchmark=benchmark
        )
    except (LookupError, ValueError) as exc:
        return {
            "benchmark": benchmark,
            "status": "forecast_failed",
            "as_of_date": as_of_value,
            "horizon": 0,
            "error": str(exc),
        }
    return {
        "benchmark": benchmark,
        "status": result.get("status", "forecasted"),
        "as_of_date": as_of_value,
        "horizon": result.get("horizon", LIVE_HORIZON),
        "target_dates": result.get("target_dates", []),
        "forecast": result,
    }


def refresh_market_window(
    service: OilService,
    benchmarks: list[str],
    lookback_days: int,
    run_forecast: bool,
) -> dict:
    end = date.today()
    start = end - timedelta(days=lookback_days)
    ingest = service.ingest_from_eia(benchmarks, start, end)
    latest_dates = ingest.get("latest_dates") or {}
    forecasts = (
        [_forecast_row(service, benchmark, latest_dates.get(benchmark)) for benchmark in benchmarks]
        if run_forecast
        else []
    )
    return {
        "status": "refreshed" if ingest.get("new_rows", 0) else "no_new_data",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "lookback_days": lookback_days,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "latest_dates": ingest.get("latest_dates", {}),
        "ingest": ingest,
        "forecasts": forecasts,
        "source": SOURCE,
        "freshness": FRESHNESS,
    }
