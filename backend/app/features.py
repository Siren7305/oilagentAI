from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd


FEATURE_VERSION = "oil-v1"
RETURN_LAGS = (1, 2, 3, 5, 10, 20)
WINDOWS = (5, 10, 20)


@dataclass(frozen=True)
class FeatureSet:
    training_x: pd.DataFrame
    training_y: pd.Series
    training_dates: pd.Series
    training_origin_prices: pd.Series
    origin_x: pd.DataFrame
    origin_date: date
    origin_price: float
    feature_names: tuple[str, ...]


def _rsi(close: pd.Series, window: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(window).mean()
    loss = (-delta.clip(upper=0)).rolling(window).mean()
    relative_strength = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + relative_strength))
    return rsi.fillna(50.0)


def build_features(prices: pd.DataFrame, as_of_date: date) -> FeatureSet:
    """Create next-observation targets using only observations available at origin."""
    required = {"trade_date", "close"}
    if not required.issubset(prices.columns):
        raise ValueError(f"prices must contain {sorted(required)}")
    frame = prices.loc[:, ["trade_date", "close"]].copy()
    frame["trade_date"] = pd.to_datetime(frame["trade_date"], errors="raise")
    frame["close"] = pd.to_numeric(frame["close"], errors="raise")
    frame = (
        frame[frame["trade_date"].dt.date <= as_of_date]
        .sort_values("trade_date")
        .drop_duplicates("trade_date", keep="last")
        .reset_index(drop=True)
    )
    if len(frame) < 100:
        raise ValueError("At least 100 historical observations are required")

    frame["log_return"] = np.log(frame["close"] / frame["close"].shift(1))
    for lag in RETURN_LAGS:
        frame[f"return_lag_{lag}"] = frame["log_return"].shift(lag)
    for window in WINDOWS:
        frame[f"return_mean_{window}"] = frame["log_return"].rolling(window).mean()
        frame[f"return_volatility_{window}"] = frame["log_return"].rolling(window).std(ddof=0)
        frame[f"momentum_{window}"] = frame["close"] / frame["close"].shift(window) - 1
    frame["rsi_14"] = _rsi(frame["close"])
    frame["ema_12"] = frame["close"].ewm(span=12, adjust=False).mean()
    frame["ema_26"] = frame["close"].ewm(span=26, adjust=False).mean()
    frame["weekday"] = frame["trade_date"].dt.weekday.astype(float)
    frame["target_return"] = frame["log_return"].shift(-1)
    frame["target_date"] = frame["trade_date"].shift(-1)

    feature_names = tuple(
        column
        for column in frame.columns
        if column not in {"trade_date", "close", "log_return", "target_return", "target_date"}
    )
    usable = frame.dropna(subset=[*feature_names]).copy()
    origin = usable.iloc[-1]
    training = usable.dropna(subset=["target_return"])
    if len(training) < 75:
        raise ValueError("Not enough feature-complete observations to train")
    if training["target_date"].max().date() > as_of_date:
        raise AssertionError("Feature target leakage detected")

    return FeatureSet(
        training_x=training.loc[:, feature_names].reset_index(drop=True),
        training_y=training["target_return"].reset_index(drop=True),
        training_dates=training["target_date"].reset_index(drop=True),
        training_origin_prices=training["close"].reset_index(drop=True),
        origin_x=origin.loc[list(feature_names)].to_frame().T.astype(float),
        origin_date=origin["trade_date"].date(),
        origin_price=float(origin["close"]),
        feature_names=feature_names,
    )
