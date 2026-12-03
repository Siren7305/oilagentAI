"""The request-scoped entry point every route depends on.

``OilService`` binds one session and the two outside clients, then delegates to
the module that owns each step:

    market_ingestion  price rows, from a payload or from EIA
    market_refresh    a bounded EIA window plus the five live sessions
    news              GDELT headlines, fetched and stored
    forecast_pipeline batches, forecast runs and their responses
    settlement        scoring a forecast against the actual price
    replay            forecast / ingest / settle over a stretch of history
    dashboard         the read model behind the UI
    agent_tools       the read-only payloads n8n calls
"""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from . import agent_tools, forecast_pipeline, market_ingestion
from .dashboard import build_dashboard, run_detail
from .eia import EIAClient
from .market_refresh import refresh_market_window
from .models import ForecastBatch, ForecastRun
from .news import GDELTClient, ingest_news, recent_headlines
from .replay import run_replay
from .settlement import settle_forecasts


class OilService:
    def __init__(self, session: Session, eia: EIAClient, gdelt: GDELTClient):
        self.session = session
        self.eia = eia
        self.gdelt = gdelt

    def ingest_rows(self, rows: list[dict]) -> dict:
        return market_ingestion.ingest_rows(self.session, rows)

    def ingest_from_eia(self, benchmarks: list[str], start: date, end: date | None = None) -> dict:
        return market_ingestion.ingest_from_eia(self.session, self.eia, benchmarks, start, end)

    def ingest_news(self, query: str, max_records: int = 10) -> dict:
        return ingest_news(self.session, self.gdelt, query, max_records)

    def refresh_market(self, benchmarks: list[str], lookback_days: int, run_forecast: bool) -> dict:
        return refresh_market_window(self, benchmarks, lookback_days, run_forecast)

    def create_batch(self, mode: str, metadata: dict | None = None) -> ForecastBatch:
        return forecast_pipeline.create_batch(self.session, mode, metadata)

    def forecast(
        self,
        mode: str,
        as_of_date: date,
        target_date: date | None = None,
        batch_id: str | None = None,
        horizon: int = 1,
        benchmark: str = "brent",
    ) -> dict:
        return forecast_pipeline.create_forecast(
            self.session, mode, as_of_date, target_date, batch_id, horizon, benchmark
        )

    def settle(self, target_date: date, benchmark: str = "brent", batch_id: str | None = None) -> dict:
        return settle_forecasts(self.session, target_date, benchmark, batch_id)

    def run_replay(self, cutoff: date, actual_points: list[dict]) -> dict:
        return run_replay(self.session, cutoff, actual_points)

    def dashboard(self, mode: str, benchmark: str, start: date | None, end: date | None) -> dict:
        return build_dashboard(self.session, mode, benchmark, start, end)

    @staticmethod
    def run_detail(run: ForecastRun) -> dict:
        return run_detail(run)

    def batch_detail(self, batch_id: str) -> dict:
        return forecast_pipeline.batch_detail(self.session, batch_id)

    def latest_forecast_tool(self, mode: str = "live", benchmark: str = "brent") -> dict:
        return agent_tools.latest_forecast(self.session, mode, benchmark)

    def metrics_tool(self, mode: str = "live", benchmark: str = "brent") -> dict:
        return agent_tools.model_metrics(self.session, mode, benchmark)

    def series_tool(
        self, start: date | None, end: date | None, mode: str = "live", benchmark: str = "brent"
    ) -> dict:
        return agent_tools.series_window(self.session, start, end, mode, benchmark)

    def feature_summary_tool(self, benchmark: str = "brent", as_of: date | None = None) -> dict:
        return agent_tools.feature_summary(self.session, benchmark, as_of)

    def news_context_tool(self, limit: int = 10) -> dict:
        return recent_headlines(self.session, limit)
