"""Small shared values used by the service and the dashboard read model."""

from __future__ import annotations

from datetime import date, timedelta
import hashlib

from .models import MarketPrice

BENCHMARK_LABELS = {"brent": "Brent Europe Spot", "wti": "WTI Cushing Spot"}
FLAT_TREND_THRESHOLD_PERCENT = 0.2


def next_weekday(origin: date) -> date:
    candidate = origin + timedelta(days=1)
    while candidate.weekday() >= 5:
        candidate += timedelta(days=1)
    return candidate


def next_weekdays(origin: date, count: int) -> list[date]:
    result: list[date] = []
    cursor = origin
    while len(result) < count:
        cursor = next_weekday(cursor)
        result.append(cursor)
    return result


def trend_direction(change_percent: float | None) -> str | None:
    if change_percent is None:
        return None
    if change_percent > FLAT_TREND_THRESHOLD_PERCENT:
        return "up"
    if change_percent < -FLAT_TREND_THRESHOLD_PERCENT:
        return "down"
    return "flat"


def dataset_hash(rows: list[MarketPrice]) -> str:
    canonical = "\n".join(f"{row.trade_date.isoformat()},{row.close:.8f}" for row in rows)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
