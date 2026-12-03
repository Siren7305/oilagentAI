from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator


Benchmark = Literal["brent", "wti"]
Mode = Literal["replay", "live"]
AiProvider = Literal["google_gemini", "openai", "groq", "direct"]


class PriceInput(BaseModel):
    trade_date: date
    close: float = Field(gt=0)
    source: str = Field(min_length=3, max_length=255)


class IngestRequest(BaseModel):
    benchmarks: list[Benchmark] = Field(default_factory=lambda: ["brent", "wti"])
    start: date | None = None
    end: date | None = None
    rows: dict[Benchmark, list[PriceInput]] | None = None

    @model_validator(mode="before")
    @classmethod
    def accept_single_benchmark_contract(cls, value):
        if not isinstance(value, dict):
            return value
        normalized = dict(value)
        if "benchmark" in normalized and "benchmarks" not in normalized:
            normalized["benchmarks"] = [normalized.pop("benchmark")]
        if "start_date" in normalized and "start" not in normalized:
            normalized["start"] = normalized.pop("start_date")
        if "end_date" in normalized and "end" not in normalized:
            normalized["end"] = normalized.pop("end_date")
        return normalized


class ForecastRequest(BaseModel):
    mode: Mode
    benchmark: Benchmark = "brent"
    as_of_date: date
    target_date: date | None = None
    batch_id: str | None = None
    horizon: int = Field(default=1, ge=1, le=5)


class LiveRefreshRequest(BaseModel):
    """Request a bounded refresh from the official EIA daily feed.

    EIA publishes daily spot observations rather than intraday ticks.  The
    endpoint intentionally keeps the lookback small so a user clicking
    refresh cannot trigger a full historical re-ingest.
    """

    benchmarks: list[Benchmark] = Field(default_factory=lambda: ["brent"], min_length=1, max_length=2)
    lookback_days: int = Field(default=7, ge=1, le=30)
    run_forecast: bool = True

    @model_validator(mode="after")
    def unique_benchmarks(self) -> "LiveRefreshRequest":
        if len(set(self.benchmarks)) != len(self.benchmarks):
            raise ValueError("benchmarks must be unique")
        return self


class SettleRequest(BaseModel):
    target_date: date
    benchmark: Benchmark = "brent"
    batch_id: str | None = None


class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1200)


class DirectAiConfigUpdate(BaseModel):
    """Endpoint called straight from the backend, no n8n in the path."""

    base_url: str = Field(min_length=8, max_length=512)
    model: str = Field(min_length=1, max_length=128)
    api_key: str = Field(min_length=8, max_length=512)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    provider: AiProvider = "google_gemini"
    mode: Mode = "live"
    benchmark: Benchmark = "brent"
    from_date: date | None = Field(default=None, alias="from")
    to_date: date | None = Field(default=None, alias="to")
    session_id: str | None = Field(default=None, min_length=8, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    history: list[ChatHistoryMessage] = Field(default_factory=list, max_length=10)
    workbench_run_id: str | None = Field(default=None, min_length=36, max_length=36)
    # The browser may send a small amount of UI context to improve continuity.
    # The API always rebuilds authoritative values from its database before
    # forwarding to n8n, so this field is never trusted for pricing decisions.
    data_context: dict[str, Any] | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def dates_in_order(self) -> "ChatRequest":
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValueError("from must not be after to")
        if sum(len(item.content) for item in self.history) > 8000:
            raise ValueError("chat history is too large")
        if self.data_context is not None and len(str(self.data_context)) > 12000:
            raise ValueError("data context is too large")
        return self


class ReplayRequest(BaseModel):
    cutoff: date = date(2026, 6, 26)
    target_dates: list[date] = Field(
        default_factory=lambda: [
            date(2026, 6, 29),
            date(2026, 6, 30),
            date(2026, 7, 1),
            date(2026, 7, 2),
            date(2026, 7, 3),
        ],
        min_length=1,
        max_length=31,
    )

    @model_validator(mode="after")
    def targets_after_cutoff(self) -> "ReplayRequest":
        if self.target_dates != sorted(set(self.target_dates)):
            raise ValueError("target_dates must be unique and sorted")
        if self.target_dates[0] <= self.cutoff:
            raise ValueError("all target_dates must be after cutoff")
        return self


class NewsRequest(BaseModel):
    query: str = Field(default="Brent crude oil", min_length=3, max_length=200)
    max_records: int = Field(default=10, ge=1, le=10)


WorkbenchModel = Literal["logistic_regression", "xgboost", "lightgbm"]


class WorkbenchConfig(BaseModel):
    target: Benchmark = "brent"
    horizons: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5], min_length=1, max_length=5)
    cutoff: date | None = None
    # ``None`` keeps the compatibility behaviour (all mapped external
    # variables). An explicit empty list means technical/target-derived
    # features only, which lets the UI honour the user's variable selection.
    enabled_features: list[str] | None = Field(default=None, max_length=20)
    # The feature set is fixed by the research specification: log-return and
    # its lags, trend/momentum ratios, rolling volatility, RSI14 and MACD.
    # Only the cross-market factor selection above stays configurable, so two
    # runs on the same data are always comparable.
    probability_threshold: float = Field(default=0.5, ge=0.5, le=0.8)
    evaluation_window: int = Field(default=40)
    validation_splits: int = Field(default=3, ge=2, le=5)
    # Which of the three models the run should display by default.  ``None``
    # keeps the fixed neutral default (Logistic Regression).  The three models
    # are never ranked against each other, so this picks a view, not a winner.
    model_override: WorkbenchModel | None = None
    # Chronological three-way split. The dataset is cut in time order into
    # train / validation / test before any scaling happens, so no future
    # information can reach an earlier partition. Only ``train_ratio`` and
    # ``validation_ratio`` are supplied by clients; the remainder is the test
    # partition and is filled in by the validator below.
    train_ratio: float = Field(default=0.7, ge=0.4, le=0.9)
    validation_ratio: float = Field(default=0.15, ge=0.05, le=0.4)
    test_ratio: float | None = Field(default=None, ge=0.05, le=0.5)

    @model_validator(mode="after")
    def validate_workbench_config(self) -> "WorkbenchConfig":
        if self.horizons != sorted(set(self.horizons)) or any(item < 1 or item > 5 for item in self.horizons):
            raise ValueError("horizons must be unique, sorted and between 1 and 5")
        if self.evaluation_window not in {20, 40, 60}:
            raise ValueError("evaluation_window must be one of 20, 40 or 60")
        # The test partition is always the remainder so the three ratios cannot
        # drift apart. Clients that still send an explicit ``test_ratio`` must
        # send one that agrees with the other two.
        remainder = round(1.0 - self.train_ratio - self.validation_ratio, 6)
        if remainder < 0.05:
            raise ValueError(
                "train_ratio and validation_ratio must leave at least 5% for the test partition"
            )
        if self.test_ratio is None:
            self.test_ratio = remainder
        elif abs(self.test_ratio - remainder) > 1e-6:
            raise ValueError("train_ratio, validation_ratio and test_ratio must add up to 1")
        return self


class WorkbenchTrainRequest(BaseModel):
    dataset_id: str = Field(min_length=36, max_length=36)
    mapping: dict[str, str] = Field(min_length=2, max_length=20)
    config: WorkbenchConfig = Field(default_factory=WorkbenchConfig)


class AgentActionProposal(BaseModel):
    """Narrow contract exposed to n8n/Gemini for a model proposal."""

    model_config = ConfigDict(extra="forbid")

    source_run_id: str = Field(min_length=36, max_length=36)
    model_name: WorkbenchModel
    reason: str = Field(min_length=8, max_length=1200)
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$",
    )
    source: Literal["n8n_gemini"] = "n8n_gemini"


class AgentActionConfirm(BaseModel):
    """Explicit user confirmation; no model/config override is accepted here."""

    model_config = ConfigDict(extra="forbid")

    confirm: Literal[True] = True


class WorkbenchActivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_name: WorkbenchModel | None = None


class AiApiKeyUpdate(BaseModel):
    """A write-only provider key supplied by an authenticated application user."""

    model_config = ConfigDict(extra="forbid")

    api_key: SecretStr

    @field_validator("api_key")
    @classmethod
    def validate_api_key_shape(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value().strip()
        if len(raw) < 20 or len(raw) > 512 or any(character.isspace() for character in raw):
            raise ValueError("API key không hợp lệ")
        return SecretStr(raw)


# Backward-compatible import used by earlier callers and tests.
GeminiApiKeyUpdate = AiApiKeyUpdate
