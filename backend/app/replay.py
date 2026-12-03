"""Replaying a stretch of history one session at a time.

Local orchestration used by tests and internal recovery; in production n8n owns
the same three steps and calls the routes directly.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from .forecast_pipeline import create_batch, create_forecast
from .market_ingestion import ingest_rows
from .settlement import settle_forecasts

REPLAY_BENCHMARK = "brent"


def run_replay(session: Session, cutoff: date, actual_points: list[dict]) -> dict:
    """Forecast, ingest the actual, settle — for each session after the cutoff."""

    batch = create_batch(session, "replay", {"cutoff": cutoff.isoformat(), "events": []})
    as_of = cutoff
    events: list[dict] = []
    for point in sorted(actual_points, key=lambda item: item["trade_date"]):
        target = point["trade_date"]
        forecast = create_forecast(session, "replay", as_of, target, batch.id)
        events.append({"step": "forecast", "target_date": target.isoformat(), "run_id": forecast["run_id"]})
        ingest = ingest_rows(session, [point])
        events.append({"step": "ingest_actual", "target_date": target.isoformat(), "new_rows": ingest["new_rows"]})
        settled = settle_forecasts(session, target, REPLAY_BENCHMARK, batch.id)
        events.append({"step": "settle", "target_date": target.isoformat(), "settled_runs": settled["settled_runs"]})
        as_of = target
    batch.status = "completed"
    batch.completed_at = datetime.now(timezone.utc)
    batch.metadata_json = {**batch.metadata_json, "events": events}
    session.commit()
    return {"batch_id": batch.id, "status": batch.status, "events": events}
