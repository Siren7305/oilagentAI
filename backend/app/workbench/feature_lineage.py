"""What every generated column is, said in plain language.

The manifest, the printable report and the assistant all quote these
descriptions, so a feature never appears anywhere as a bare column name.
"""

from __future__ import annotations

from .constants import (
    CROSS_MARKET_FACTORS,
    MACD_FAST,
    MACD_SIGNAL,
    MACD_SLOW,
    RSI_PERIOD,
)


def _target_derived_lineage(name: str, target_field: str) -> dict | None:
    """Columns computed from the target price series alone."""

    if name == "ret":
        return {
            "name": name,
            "group": "price_dynamics",
            "source_fields": [target_field],
            "lookback_sessions": 1,
            "formula": f"ln({target_field}_t / {target_field}_(t-1))",
            "description": "Lợi suất logarit ngày của giá mục tiêu.",
        }
    if name.startswith("ret_lag"):
        lag = int(name.removeprefix("ret_lag"))
        return {
            "name": name,
            "group": "price_dynamics",
            "source_fields": [target_field],
            "lookback_sessions": lag + 1,
            "formula": f"ret_(t-{lag})",
            "description": f"Lợi suất logarit ngày, lùi {lag} phiên.",
        }
    if name in {"p_over_ma5", "p_over_ma20"}:
        window = 5 if name.endswith("ma5") else 20
        return {
            "name": name,
            "group": "trend",
            "source_fields": [target_field],
            "lookback_sessions": window,
            "formula": f"{target_field}_t / MA{window}_t",
            "description": f"Vị trí của giá hiện tại so với trung bình trượt {window} phiên.",
        }
    if name == "ma5_over_ma20":
        return {
            "name": name,
            "group": "trend",
            "source_fields": [target_field],
            "lookback_sessions": 20,
            "formula": "MA5_t / MA20_t - 1",
            "description": "Chênh lệch tương đối giữa trung bình trượt 5 và 20 phiên.",
        }
    if name.startswith("mom"):
        window = int(name.removeprefix("mom"))
        return {
            "name": name,
            "group": "trend",
            "source_fields": [target_field],
            "lookback_sessions": window,
            "formula": f"{target_field}_t / {target_field}_(t-{window}) - 1",
            "description": f"Động lượng giá trong {window} phiên.",
        }
    if name.startswith("vol"):
        window = int(name.removeprefix("vol"))
        return {
            "name": name,
            "group": "volatility",
            "source_fields": [target_field],
            "lookback_sessions": window,
            "formula": f"SD(ret_t, ..., ret_(t-{window - 1}))",
            "description": f"Độ lệch chuẩn trượt của lợi suất log trong {window} phiên.",
        }
    if name == f"rsi{RSI_PERIOD}":
        return {
            "name": name,
            "group": "oscillator",
            "source_fields": [target_field],
            "lookback_sessions": RSI_PERIOD,
            "formula": f"100 - 100 / (1 + RS{RSI_PERIOD})",
            "description": f"Chỉ báo RSI {RSI_PERIOD} ngày, thang 0-100, phản ánh trạng thái quá mua/quá bán.",
        }
    if name in {"macd", "macd_hist"}:
        descriptions = {
            "macd": f"MACD: EMA{MACD_FAST} trừ EMA{MACD_SLOW} của giá mục tiêu.",
            "macd_hist": f"Độ lệch giữa MACD và đường tín hiệu EMA{MACD_SIGNAL}.",
        }
        formulas = {
            "macd": f"EMA{MACD_FAST}({target_field}) - EMA{MACD_SLOW}({target_field})",
            "macd_hist": f"MACD - EMA{MACD_SIGNAL}(MACD)",
        }
        return {
            "name": name,
            "group": "trend",
            "source_fields": [target_field],
            "lookback_sessions": MACD_SLOW,
            "formula": formulas[name],
            "description": descriptions[name],
        }
    return None


def _cross_market_lineage(name: str) -> dict | None:
    """Columns computed from another market: an index, a yield or the spread."""

    for source, (factor_name, transform) in CROSS_MARKET_FACTORS.items():
        if name != factor_name:
            continue
        if transform == "log_return":
            formula = f"ln({source}_t / {source}_(t-1))"
            description = f"Lợi suất logarit một phiên của {source}."
        elif transform == "level":
            formula = "brent_close_t - wti_close_t"
            description = "Chênh lệch Brent trừ WTI, giữ nguyên mức, không sai phân."
        else:
            formula = f"{source}_t - {source}_(t-1)"
            description = f"Sai phân bậc 1 của {source}."
        # The spread is derived from two mapped price columns, not one, and it
        # reads only the current session because it is not differenced.
        source_fields = (
            ["brent_close", "wti_close"] if source == "brent_wti_spread" else [source]
        )
        return {
            "name": name,
            "group": "cross_market",
            "source_fields": source_fields,
            "lookback_sessions": 0 if transform == "level" else 1,
            "formula": formula,
            "description": description,
        }
    return None


def feature_lineage(name: str, target_field: str) -> dict:
    """Describe a generated column in plain language for humans and agents."""

    return (
        _target_derived_lineage(name, target_field)
        or _cross_market_lineage(name)
        or {
            "name": name,
            "group": "other",
            "source_fields": [],
            "lookback_sessions": None,
            "formula": name,
            "description": "Đặc trưng số được tạo bởi pipeline huấn luyện.",
        }
    )
