from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select

from app.db import Base, build_engine, build_session_factory
from app.eia import EIAClient
from app.forecasting import ForecastOutput
from app.models import ForecastBatch, MarketPrice
from app.news import GDELTClient
from app.services import OilService


def fake_forecast(features):
    base = features.origin_price
    predictions = {
        name: {
            "predicted_return": 0.0,
            "predicted_price": base,
            "lower_80": base - 1 if name == "ensemble" else None,
            "upper_80": base + 1 if name == "ensemble" else None,
        }
        for name in ("ridge", "hist_gradient_boosting", "mlp", "ensemble", "naive")
    }
    metrics = {
        name: {
            "mae": 1.0,
            "rmse": 1.0,
            "directional_accuracy": 0.5,
            "f1_score": 0.5,
            "roc_auc": 0.5,
            "skill_vs_naive": 0.0,
            "observations": 60,
        }
        for name in predictions
    }
    return ForecastOutput(predictions, metrics, (-1.0, 1.0))


def fake_forecast_horizon(prices, as_of_date, target_dates):
    frame = prices[prices["trade_date"].map(lambda value: value <= as_of_date)]
    base = float(frame.iloc[-1]["close"])
    predictions = {
        name: {
            "predicted_return": 0.0,
            "predicted_price": base,
            "lower_80": base - 1 if name == "ensemble" else None,
            "upper_80": base + 1 if name == "ensemble" else None,
        }
        for name in ("ridge", "hist_gradient_boosting", "mlp", "ensemble", "naive")
    }
    metrics = {
        name: {
            "mae": 1.0,
            "rmse": 1.0,
            "directional_accuracy": 0.5,
            "f1_score": 0.5,
            "roc_auc": 0.5,
            "skill_vs_naive": 0.0,
            "observations": 60,
        }
        for name in predictions
    }
    output = ForecastOutput(predictions, metrics, (-1.0, 1.0))
    return [output for _ in target_dates]


def test_replay_order_and_price_idempotency(tmp_path, rows_from_frame, monkeypatch):
    monkeypatch.setattr("app.forecast_pipeline.train_and_forecast_horizon", fake_forecast_horizon)
    engine = build_engine(f"sqlite:///{tmp_path / 'replay.db'}")
    Base.metadata.create_all(engine)
    factory = build_session_factory(engine)
    history = rows_from_frame[:-3]
    actual_points = rows_from_frame[-3:]
    with factory() as session:
        service = OilService(session, EIAClient(None), GDELTClient())
        service.ingest_rows(history)
        cutoff = history[-1]["trade_date"]
        first = service.run_replay(cutoff, actual_points)
        count_after_first = session.scalar(select(func.count()).select_from(MarketPrice))
        second = service.run_replay(cutoff, actual_points)
        count_after_second = session.scalar(select(func.count()).select_from(MarketPrice))
        assert first["batch_id"] != second["batch_id"]
        assert count_after_first == count_after_second == len(rows_from_frame)
        for result in (first, second):
            assert [event["step"] for event in result["events"]] == [
                "forecast", "ingest_actual", "settle",
                "forecast", "ingest_actual", "settle",
                "forecast", "ingest_actual", "settle",
            ]
        assert session.scalar(select(func.count()).select_from(ForecastBatch)) == 2
        dashboard = service.dashboard(
            "replay", "brent", cutoff, actual_points[-1]["trade_date"]
        )
        assert {metric["window"] for metric in dashboard["metrics"]} == {
            "validation", "replay_5"
        }
        # No model is flagged as the best one: the rows are reported side by side.
        assert all("is_best" not in metric for metric in dashboard["metrics"])
        assert all("f1_score" in metric and "roc_auc" in metric for metric in dashboard["metrics"])


def test_settle_completes_n8n_owned_batch(tmp_path, rows_from_frame, monkeypatch):
    monkeypatch.setattr("app.forecast_pipeline.train_and_forecast_horizon", fake_forecast_horizon)
    engine = build_engine(f"sqlite:///{tmp_path / 'n8n-settle.db'}")
    Base.metadata.create_all(engine)
    factory = build_session_factory(engine)
    history = rows_from_frame[:-1]
    actual = rows_from_frame[-1]
    with factory() as session:
        service = OilService(session, EIAClient(None), GDELTClient())
        service.ingest_rows(history)
        batch = service.create_batch("replay")
        service.forecast("replay", history[-1]["trade_date"], actual["trade_date"], batch.id)
        assert batch.status == "running"

        service.ingest_rows([actual])
        settled = service.settle(actual["trade_date"], "brent", batch.id)

        session.refresh(batch)
        assert settled["status"] == "settled"
        assert batch.status == "completed"
        assert batch.completed_at is not None


def test_live_forecast_persists_five_trading_sessions_and_trend(tmp_path, rows_from_frame, monkeypatch):
    monkeypatch.setattr("app.forecast_pipeline.train_and_forecast_horizon", fake_forecast_horizon)
    engine = build_engine(f"sqlite:///{tmp_path / 'live-five-day.db'}")
    Base.metadata.create_all(engine)
    factory = build_session_factory(engine)
    history = rows_from_frame[:180]

    with factory() as session:
        service = OilService(session, EIAClient(None), GDELTClient())
        service.ingest_rows(history)
        as_of = history[-1]["trade_date"]
        result = service.forecast("live", as_of, horizon=5)

        assert result["horizon"] == 5
        assert len(result["runs"]) == 5
        assert all(date.fromisoformat(value).weekday() < 5 for value in result["target_dates"])

        dashboard = service.dashboard(
            "live", "brent", as_of - timedelta(days=7), date.fromisoformat(result["target_dates"][-1])
        )
        assert len(dashboard["timeline"]) == 5
        assert dashboard["forecast_summary"]["horizon"] == 5
        assert dashboard["forecast_summary"]["direction"] == "flat"
        assert dashboard["forecast_summary"]["trend_suggestion"] == {
            "direction": "flat",
            "matching_sessions": 5,
            "up_sessions": 0,
            "down_sessions": 0,
            "flat_sessions": 5,
            "agreement_percent": 100.0,
        }
        assert {item["direction"] for item in dashboard["timeline"]} == {"flat"}


def test_wti_forecast_and_dashboard_use_wti_runs(tmp_path, rows_from_frame, monkeypatch):
    monkeypatch.setattr("app.forecast_pipeline.train_and_forecast_horizon", fake_forecast_horizon)
    engine = build_engine(f"sqlite:///{tmp_path / 'live-wti-five-day.db'}")
    Base.metadata.create_all(engine)
    factory = build_session_factory(engine)
    brent_history = rows_from_frame[:180]
    wti_history = [
        {**row, "benchmark": "wti", "close": row["close"] - 2.5}
        for row in brent_history
    ]

    with factory() as session:
        service = OilService(session, EIAClient(None), GDELTClient())
        service.ingest_rows([*brent_history, *wti_history])
        as_of = wti_history[-1]["trade_date"]
        result = service.forecast("live", as_of, horizon=5, benchmark="wti")

        assert result["benchmark"] == "wti"
        assert result["horizon"] == 5
        assert {run["benchmark"] for run in result["runs"]} == {"wti"}

        dashboard = service.dashboard(
            "live", "wti", as_of - timedelta(days=7), date.fromisoformat(result["target_dates"][-1])
        )
        assert dashboard["meta"]["benchmark"] == "wti"
        assert dashboard["kpis"]["latest_actual"] == wti_history[-1]["close"]
        assert dashboard["kpis"]["ensemble_forecast"] == wti_history[-1]["close"]
        assert dashboard["forecast_summary"]["trend_suggestion"]["direction"] == "flat"
        assert len(dashboard["timeline"]) == 5
        assert all(point["ensemble"] is not None for point in dashboard["timeline"])
