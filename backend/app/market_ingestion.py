"""Bringing market observations into the price table, from a payload or EIA."""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .eia import EIAClient
from .models import MarketPrice

# The daily forecast target is Brent; the legacy latest_date field follows it.
PRIMARY_BENCHMARK = "brent"


def _upsert(session: Session, item: dict) -> bool:
    """Write one observation. Returns True when the row did not exist yet."""

    benchmark = str(item["benchmark"]).lower()
    existing = session.scalar(
        select(MarketPrice).where(
            MarketPrice.benchmark == benchmark, MarketPrice.trade_date == item["trade_date"]
        )
    )
    inserted = existing is None
    if existing is None:
        existing = MarketPrice(benchmark=benchmark, trade_date=item["trade_date"])
        session.add(existing)
    existing.close = float(item["close"])
    existing.source = str(item["source"])
    existing.fetched_at = item.get("fetched_at") or datetime.now(timezone.utc)
    return inserted


def _latest_dates(session: Session, benchmarks: set[str]) -> dict[str, str]:
    latest: dict[str, str] = {}
    for benchmark in sorted(benchmarks):
        value = session.scalar(
            select(func.max(MarketPrice.trade_date)).where(MarketPrice.benchmark == benchmark)
        )
        if value is not None:
            latest[benchmark] = value.isoformat()
    return latest


def ingest_rows(session: Session, rows: list[dict]) -> dict:
    new_rows = 0
    new_rows_by_benchmark: dict[str, int] = {}
    touched: set[str] = set()
    for item in rows:
        benchmark = str(item["benchmark"]).lower()
        new_rows_by_benchmark.setdefault(benchmark, 0)
        if _upsert(session, item):
            new_rows += 1
            new_rows_by_benchmark[benchmark] += 1
        touched.add(benchmark)
    session.commit()

    latest_dates = _latest_dates(session, touched)
    # Keep the legacy latest_date deterministic even when WTI publishes a newer
    # observation than Brent.
    latest_date = latest_dates.get(PRIMARY_BENCHMARK)
    if latest_date is None and latest_dates:
        latest_date = max(latest_dates.values())
    return {
        "status": "ingested" if new_rows else "no_new_data",
        "new_rows": new_rows,
        "new_rows_by_benchmark": new_rows_by_benchmark,
        "total_rows": len(rows),
        "benchmarks": sorted(touched),
        "latest_date": latest_date,
        "latest_dates": latest_dates,
    }


def ingest_from_eia(
    session: Session, eia: EIAClient, benchmarks: list[str], start: date, end: date | None = None
) -> dict:
    rows: list[dict] = []
    for benchmark in benchmarks:
        rows.extend(eia.fetch(benchmark, start, end))
    return ingest_rows(session, rows)
