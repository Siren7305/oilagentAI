from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def uuid4_str() -> str:
    return str(uuid.uuid4())


class MarketPrice(Base):
    __tablename__ = "market_prices"
    __table_args__ = (UniqueConstraint("benchmark", "trade_date", name="uq_market_benchmark_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    benchmark: Mapped[str] = mapped_column(String(16), index=True)
    trade_date: Mapped[date] = mapped_column(Date, index=True)
    close: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(255))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ForecastBatch(Base):
    __tablename__ = "forecast_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4_str)
    mode: Mapped[str] = mapped_column(String(16), index=True)
    status: Mapped[str] = mapped_column(String(32), default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    runs: Mapped[list["ForecastRun"]] = relationship(back_populates="batch")


class ForecastRun(Base):
    __tablename__ = "forecast_runs"
    __table_args__ = (
        UniqueConstraint(
            "batch_id", "as_of_date", "target_date", "model_version", name="uq_run_identity"
        ),
        Index("ix_run_mode_target", "mode", "target_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4_str)
    batch_id: Mapped[str] = mapped_column(ForeignKey("forecast_batches.id"), index=True)
    mode: Mapped[str] = mapped_column(String(16), index=True)
    benchmark: Mapped[str] = mapped_column(String(16), default="brent")
    as_of_date: Mapped[date] = mapped_column(Date)
    target_date: Mapped[date] = mapped_column(Date)
    dataset_hash: Mapped[str] = mapped_column(String(64))
    feature_version: Mapped[str] = mapped_column(String(32))
    model_version: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(32), default="forecasted")
    actual_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    batch: Mapped[ForecastBatch] = relationship(back_populates="runs")
    predictions: Mapped[list["ModelPrediction"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class ModelPrediction(Base):
    __tablename__ = "model_predictions"
    __table_args__ = (UniqueConstraint("run_id", "model_name", name="uq_prediction_run_model"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("forecast_runs.id"), index=True)
    model_name: Mapped[str] = mapped_column(String(64))
    predicted_return: Mapped[float] = mapped_column(Float)
    predicted_price: Mapped[float] = mapped_column(Float)
    lower_80: Mapped[float | None] = mapped_column(Float, nullable=True)
    upper_80: Mapped[float | None] = mapped_column(Float, nullable=True)
    run: Mapped[ForecastRun] = relationship(back_populates="predictions")


class ModelMetric(Base):
    __tablename__ = "model_metrics"
    __table_args__ = (
        UniqueConstraint("batch_id", "run_id", "model_name", "window", name="uq_metric_scope"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("forecast_batches.id"), nullable=True, index=True)
    run_id: Mapped[str | None] = mapped_column(ForeignKey("forecast_runs.id"), nullable=True, index=True)
    model_name: Mapped[str] = mapped_column(String(64))
    window: Mapped[str] = mapped_column(String(32))
    mae: Mapped[float] = mapped_column(Float)
    rmse: Mapped[float] = mapped_column(Float)
    directional_accuracy: Mapped[float] = mapped_column(Float)
    f1_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    roc_auc: Mapped[float | None] = mapped_column(Float, nullable=True)
    skill_vs_naive: Mapped[float | None] = mapped_column(Float, nullable=True)
    observations: Mapped[int] = mapped_column(Integer)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InsightSource(Base):
    __tablename__ = "insight_sources"
    __table_args__ = (UniqueConstraint("url", name="uq_insight_url"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    headline: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(255))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WorkbenchDataset(Base):
    """A user supplied tabular dataset, normalized to JSON for a portable single-user setup."""

    __tablename__ = "workbench_datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4_str)
    filename: Mapped[str] = mapped_column(String(255))
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    row_count: Mapped[int] = mapped_column(Integer)
    columns_json: Mapped[list] = mapped_column(JSON, default=list)
    records_json: Mapped[list] = mapped_column(JSON, default=list)
    suggested_mapping_json: Mapped[dict] = mapped_column(JSON, default=dict)
    quality_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    runs: Mapped[list["WorkbenchRun"]] = relationship(back_populates="dataset")


class WorkbenchRun(Base):
    """Reproducible configuration and result for a classification workbench run."""

    __tablename__ = "workbench_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4_str)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("workbench_datasets.id"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="running", index=True)
    cutoff_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    target: Mapped[str] = mapped_column(String(16))
    # Historic column name.  It holds the model shown by default for the run;
    # nothing is ranked, so this is a display choice, not a winner.
    champion_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mapping_json: Mapped[dict] = mapped_column(JSON, default=dict)
    config_json: Mapped[dict] = mapped_column(JSON, default=dict)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict)
    error_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    dataset: Mapped[WorkbenchDataset] = relationship(back_populates="runs")


class AgentAction(Base):
    """Auditable model-selection proposal created by the n8n/Gemini agent.

    The proposal deliberately stores only a model from the backend allowlist
    and a snapshot of authoritative run metadata.  It never accepts a file
    path, arbitrary training data or hyperparameters from the agent.
    """

    __tablename__ = "agent_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4_str)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    source: Mapped[str] = mapped_column(String(32), default="n8n_gemini")
    action_type: Mapped[str] = mapped_column(String(32), default="select_and_run")
    source_run_id: Mapped[str] = mapped_column(ForeignKey("workbench_runs.id"), index=True)
    target: Mapped[str] = mapped_column(String(16), index=True)
    dataset_hash: Mapped[str] = mapped_column(String(64))
    requested_model: Mapped[str] = mapped_column(String(64))
    reason: Mapped[str] = mapped_column(Text)
    context_json: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="proposed", index=True)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict)
    error_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ActiveWorkbenchRun(Base):
    """Published workbench state, one authoritative run per oil benchmark."""

    __tablename__ = "active_workbench_runs"

    target: Mapped[str] = mapped_column(String(16), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("workbench_runs.id"), index=True)
    selected_model: Mapped[str] = mapped_column(String(64))
    source_action_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_actions.id"), nullable=True, index=True
    )
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class GeminiIntegrationState(Base):
    """Non-secret evidence about AI provider credentials held by n8n.

    Raw provider API keys are intentionally absent from this table. Only a
    masked suffix and bounded verification metadata are persisted so a page
    refresh can show the last known integration state without exposing the
    credential.
    """

    __tablename__ = "gemini_integration_state"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default="google_gemini")
    api_key_hint: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="not_configured", index=True)
    model: Mapped[str] = mapped_column(String(128))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DirectAiConfig(Base):
    """Endpoint called straight from the backend, bypassing n8n entirely.

    Unlike the n8n providers above, there is no external credential store to
    hold the secret, so ``api_key`` is persisted here in clear text at the
    operator's explicit request. The column is never returned by any API: the
    routes expose only ``api_key_hint``.
    """

    __tablename__ = "direct_ai_config"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default="default")
    base_url: Mapped[str] = mapped_column(String(512))
    model: Mapped[str] = mapped_column(String(128))
    api_key: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="not_configured", index=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
