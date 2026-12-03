"""Frame preparation and feature generation from the price series."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..models import WorkbenchDataset
from ..schemas import WorkbenchConfig

from .constants import MACD_FAST, MACD_SIGNAL, MACD_SLOW, CROSS_MARKET_FACTORS, MOMENTUM_WINDOWS, RETURN_LAGS, RSI_PERIOD, VOLATILITY_WINDOWS
from .datasets import _validate_mapping


def _winsorize_bounds(train_frame: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Percentile caps read from the training partition only.

    Financial series carry extreme shocks that distort the scaler, so values
    beyond the 1st/99th percentile are pulled back to those thresholds.  The
    thresholds come from training rows alone; applying validation or test
    percentiles would leak their distribution into the model.
    """

    return train_frame.quantile(0.01), train_frame.quantile(0.99)

def _prepare_frame(
    dataset: WorkbenchDataset, mapping: dict[str, str], config: WorkbenchConfig
) -> tuple[pd.DataFrame, list[str], dict]:
    _validate_mapping(dataset, mapping, config.target)
    raw = pd.DataFrame(dataset.records_json, columns=dataset.columns_json)
    frame = pd.DataFrame({canonical: raw[source] for canonical, source in mapping.items()})
    warnings: list[str] = []
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    invalid_dates = int(frame["date"].isna().sum())
    if invalid_dates:
        warnings.append(f"Đã bỏ {invalid_dates} dòng có ngày không hợp lệ")
    numeric_columns = [column for column in frame.columns if column != "date"]
    invalid_numeric: dict[str, int] = {}
    for column in numeric_columns:
        before = frame[column].notna()
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
        invalid_numeric[column] = int((before & frame[column].isna()).sum())
    for column, count in invalid_numeric.items():
        if count:
            warnings.append(f"{column}: {count} giá trị không phải số đã chuyển thành thiếu")
    frame = frame.dropna(subset=["date"]).sort_values("date")
    duplicate_count = int(frame["date"].duplicated(keep="last").sum())
    if duplicate_count:
        warnings.append(f"Đã giữ dòng cuối cho {duplicate_count} ngày bị trùng")
        frame = frame.drop_duplicates("date", keep="last")
    if config.cutoff:
        frame = frame[frame["date"].dt.date <= config.cutoff]
    target_column = f"{config.target}_close"
    missing_target = int(frame[target_column].isna().sum())
    if missing_target:
        warnings.append(f"Đã bỏ {missing_target} dòng thiếu {target_column}")
        frame = frame.dropna(subset=[target_column])
    if (frame[target_column] <= 0).any():
        raise ValueError(f"{target_column} phải lớn hơn 0")
    if len(frame) < 90:
        raise ValueError("Cần ít nhất 90 dòng hợp lệ để huấn luyện và walk-forward validation")
    if {"brent_close", "wti_close"}.issubset(frame.columns):
        frame["brent_wti_spread"] = frame["brent_close"] - frame["wti_close"]
    quality = {
        "input_rows": dataset.row_count,
        "usable_rows": len(frame),
        "invalid_dates": invalid_dates,
        "duplicate_dates": duplicate_count,
        "invalid_numeric": invalid_numeric,
        "missing_target": missing_target,
    }
    return frame.reset_index(drop=True), warnings, quality


def _rsi(close: pd.Series, period: int) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    relative_strength = gain / loss.replace(0, np.nan)
    result = 100 - (100 / (1 + relative_strength))
    return result.fillna(100.0).where(gain.notna())


def _feature_frame(
    frame: pd.DataFrame, config: WorkbenchConfig, warnings: list[str]
) -> tuple[pd.DataFrame, pd.Series]:
    """Build the fixed research feature set.

    Every column is strictly backward looking: it reads only prices at or
    before the origin date, so no future information can enter the design
    matrix.  The parameters are fixed by the research specification rather
    than configurable, so two runs are always comparable.
    """

    target_column = f"{config.target}_close"
    close = frame[target_column].astype(float)
    features = pd.DataFrame(index=frame.index)

    # Nhóm 1 - động học giá: log-return ngày và các biến trễ của nó.
    ret = np.log(close).diff()
    features["ret"] = ret
    for lag in RETURN_LAGS:
        features[f"ret_lag{lag}"] = ret.shift(lag)

    # Nhóm 2 - xu hướng: vị trí của giá so với MA ngắn/trung hạn và động lượng.
    ma5 = close.rolling(5).mean()
    ma20 = close.rolling(20).mean()
    features["p_over_ma5"] = close / ma5
    features["p_over_ma20"] = close / ma20
    features["ma5_over_ma20"] = ma5 / ma20 - 1.0
    for window in MOMENTUM_WINDOWS:
        features[f"mom{window}"] = close / close.shift(window) - 1.0

    # Nhóm 3 - biến động và chỉ báo kỹ thuật.
    for window in VOLATILITY_WINDOWS:
        features[f"vol{window}"] = ret.rolling(window).std()
    features[f"rsi{RSI_PERIOD}"] = _rsi(close, RSI_PERIOD)
    fast = close.ewm(span=MACD_FAST, adjust=False).mean()
    slow = close.ewm(span=MACD_SLOW, adjust=False).mean()
    macd = fast - slow
    signal = macd.ewm(span=MACD_SIGNAL, adjust=False).mean()
    features["macd"] = macd
    features["macd_hist"] = macd - signal

    # Nhóm 4 - nhân tố liên thị trường, chỉ lấy những cột đã được ánh xạ.
    available = [column for column in CROSS_MARKET_FACTORS if column in frame and column != target_column]
    if config.enabled_features is not None:
        requested = set(config.enabled_features)
        unknown = sorted(requested - set(available))
        if unknown:
            warnings.append("Bỏ qua biến liên thị trường chưa ánh xạ/không hỗ trợ: " + ", ".join(unknown))
        available = [column for column in available if column in requested]
    for column in available:
        name, transform = CROSS_MARKET_FACTORS[column]
        values = frame[column].astype(float)
        if transform == "log_return":
            features[name] = np.log(values.where(values > 0)).diff()
        elif transform == "level":
            features[name] = values
        else:
            features[name] = values.diff()
    missing = [
        CROSS_MARKET_FACTORS[column][0]
        for column in CROSS_MARKET_FACTORS
        if column not in frame and column != target_column
    ]
    if missing:
        warnings.append("Thiếu cột cho nhân tố liên thị trường: " + ", ".join(missing))

    features = features.replace([np.inf, -np.inf], np.nan)
    return features, close


def _forward_fill_within_partitions(frame: pd.DataFrame, config: WorkbenchConfig) -> pd.DataFrame:
    """Carry the last observation forward, without crossing a split boundary.

    Trading calendars differ between markets, so gaps are filled with the last
    known value (LOCF).  The fill is applied inside each chronological
    partition separately, as the research method requires the split to happen
    before any imputation.  Boundaries are taken on the raw rows here; the
    warm-up rows dropped later all sit at the start of the training partition,
    so this is never less conservative than filling after feature building.
    """

    numeric = [column for column in frame.columns if column != "date"]
    if not numeric:
        return frame
    row_count = len(frame)
    validation_start = int(round(row_count * config.train_ratio))
    test_ratio = config.test_ratio if config.test_ratio is not None else 0.0
    test_start = int(round(row_count * (1.0 - test_ratio)))
    validation_start = max(1, min(row_count, validation_start))
    test_start = max(validation_start, min(row_count, test_start))
    filled = frame.copy()
    for start, end in ((0, validation_start), (validation_start, test_start), (test_start, row_count)):
        if start >= end:
            continue
        block = filled.iloc[start:end]
        filled.iloc[start:end, [filled.columns.get_loc(name) for name in numeric]] = (
            block[numeric].ffill()
        )
    return filled
