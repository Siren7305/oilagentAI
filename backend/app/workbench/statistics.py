"""Descriptive statistics, distribution tests and correlation payloads."""

from __future__ import annotations

import numpy as np
import pandas as pd

from scipy import stats as scipy_stats

from .constants import CANONICAL_DESCRIPTIONS, RSI_PERIOD, SHAPIRO_MAX_ROWS
from .numeric import finite_or_none

def _histogram(values: np.ndarray, bins: int = 30) -> dict:
    counts, edges = np.histogram(values, bins=bins)
    return {"counts": [int(item) for item in counts], "bin_edges": [float(item) for item in edges]}


def _normality_tests(values: np.ndarray) -> dict:
    """Kiểm định H0: dữ liệu tuân theo phân phối chuẩn."""

    sample_size = int(values.size)
    result: dict = {
        "kolmogorov_smirnov": {"statistic": None, "df": sample_size, "p_value": None},
        "shapiro_wilk": {"statistic": None, "df": sample_size, "p_value": None, "truncated": False},
    }
    if sample_size < 8:
        return result
    mean = float(np.mean(values))
    deviation = float(np.std(values, ddof=1))
    if deviation > 0:
        # Parameters are estimated from the sample, so this is the Lilliefors
        # situation: the p-value is conservative rather than exact.
        # Pass the fitted CDF as a callable: the string form resolves the loc
        # and scale arguments differently across SciPy versions.
        ks = scipy_stats.kstest(values, scipy_stats.norm(loc=mean, scale=deviation).cdf)
        result["kolmogorov_smirnov"] = {
            "statistic": finite_or_none(ks.statistic),
            "df": sample_size,
            "p_value": finite_or_none(ks.pvalue),
            "parameters_estimated_from_sample": True,
        }
    # scipy warns that the Shapiro-Wilk p-value is unreliable beyond 5000 rows.
    sample = values[-SHAPIRO_MAX_ROWS:] if sample_size > SHAPIRO_MAX_ROWS else values
    shapiro = scipy_stats.shapiro(sample)
    result["shapiro_wilk"] = {
        "statistic": finite_or_none(shapiro.statistic),
        "df": int(sample.size),
        "p_value": finite_or_none(shapiro.pvalue),
        "truncated": bool(sample_size > SHAPIRO_MAX_ROWS),
    }
    return result


def _describe_series(symbol: str, label: str, series: pd.Series) -> dict | None:
    values = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if values.empty:
        return None
    array = values.to_numpy(dtype=float)
    return {
        "symbol": symbol,
        "label": label,
        "count": int(array.size),
        "mean": finite_or_none(np.mean(array)),
        "std": finite_or_none(np.std(array, ddof=1)) if array.size > 1 else None,
        "min": finite_or_none(np.min(array)),
        "median": finite_or_none(np.median(array)),
        "max": finite_or_none(np.max(array)),
        # Fisher definition: a normal distribution has skewness 0 and kurtosis 0.
        "skewness": finite_or_none(scipy_stats.skew(array, bias=False)) if array.size > 2 else None,
        "kurtosis": finite_or_none(scipy_stats.kurtosis(array, bias=False, fisher=True)) if array.size > 3 else None,
        "histogram": _histogram(array),
        "normality": _normality_tests(array),
    }


def _spread_only_columns(target_field: str) -> set[str]:
    """Giá của benchmark dầu không phải mục tiêu.

    Khi mục tiêu là Brent thì WTI chỉ tham gia mô hình qua ``brent_wti_spread``:
    bản thân chuỗi giá WTI không phải một biến của nghiên cứu, nên không mô tả
    lại phân phối của nó ở khối thống kê dữ liệu gốc (và ngược lại nếu mục tiêu
    là WTI).
    """

    other = {"brent_close": "wti", "wti_close": "brent"}.get(target_field)
    if other is None:
        return set()
    return {f"{other}_close", f"{other}_high", f"{other}_low"}


def _raw_variable_analysis(frame: pd.DataFrame, target_field: str) -> dict:
    """Descriptive statistics, histograms and normality tests for raw inputs."""

    excluded = _spread_only_columns(target_field)
    variables = []
    for column in frame.columns:
        if column == "date" or column in excluded:
            continue
        described = _describe_series(column, CANONICAL_DESCRIPTIONS.get(column, column), frame[column])
        if described is not None:
            described["is_target"] = column == target_field
            variables.append(described)
    return {
        "kurtosis_definition": "fisher_excess",
        "normality_hypothesis": {
            "h0": "Dữ liệu tuân theo phân phối chuẩn",
            "h1": "Dữ liệu không tuân theo phân phối chuẩn",
        },
        "variables": variables,
    }


def _feature_display_group(name: str) -> str:
    if name == "ret" or name.startswith("ret_lag") or name.startswith("p_over_ma") or name == "ma5_over_ma20":
        return "log_return_ma"
    if name.startswith("mom") or name.startswith("vol") or name in {f"rsi{RSI_PERIOD}", "macd", "macd_hist"}:
        return "momentum_volatility_technical"
    return "macro"


def _kde_curve(values: np.ndarray, points: int = 120) -> dict | None:
    """Gaussian kernel density estimate sampled on an even grid."""

    if values.size < 5:
        return None
    spread = float(np.std(values, ddof=1))
    if not np.isfinite(spread) or spread <= 0:
        return None
    try:
        kernel = scipy_stats.gaussian_kde(values)
    except (np.linalg.LinAlgError, ValueError):
        return None
    low = float(np.min(values)) - spread
    high = float(np.max(values)) + spread
    grid = np.linspace(low, high, points)
    density = kernel(grid)
    return {
        "x": [float(item) for item in grid],
        "y": [float(item) for item in density],
    }


def _variance_inflation_factors(frame: pd.DataFrame) -> dict[str, float | None]:
    """VIF read from the diagonal of the inverted correlation matrix.

    ``VIF_i = 1 / (1 - R2_i)`` equals the i-th diagonal entry of the inverse
    correlation matrix, which avoids fitting one regression per feature.  The
    research feature set is deliberately collinear (a price level and its own
    moving averages), so the matrix is close to singular and the pseudo-inverse
    is used to keep the very large values instead of failing.
    """

    correlation = frame.corr().replace([np.inf, -np.inf], np.nan)
    usable = [column for column in correlation.columns if correlation[column].notna().all()]
    if len(usable) < 2:
        return {column: None for column in frame.columns}
    matrix = correlation.loc[usable, usable].to_numpy(dtype=float)
    try:
        inverted = np.linalg.inv(matrix)
    except np.linalg.LinAlgError:
        inverted = np.linalg.pinv(matrix)
    diagonal = np.diag(inverted)
    result: dict[str, float | None] = {column: None for column in frame.columns}
    for column, value in zip(usable, diagonal):
        result[column] = finite_or_none(value)
    return result


def _correlation_payload(frame: pd.DataFrame) -> dict:
    matrix = frame.corr().replace([np.inf, -np.inf], np.nan).fillna(0.0)
    labels = [str(column) for column in matrix.columns]
    return {
        "labels": labels,
        "values": [[finite_or_none(matrix.iat[row, column]) for column in range(len(labels))] for row in range(len(labels))],
    }


def _feature_analysis(features: pd.DataFrame) -> dict:
    """Descriptive statistics, KDE curves, correlation and VIF of the features.

    Computed on the feature matrix as it is built, before winsorization and
    scaling, so the numbers describe the real distribution of each variable.
    """

    numeric = features.replace([np.inf, -np.inf], np.nan).dropna(axis=1, how="all")
    variables = []
    for column in numeric.columns:
        values = numeric[column].dropna().to_numpy(dtype=float)
        if values.size == 0:
            continue
        variables.append(
            {
                "name": str(column),
                "group": _feature_display_group(str(column)),
                "count": int(values.size),
                "min": finite_or_none(np.min(values)),
                "max": finite_or_none(np.max(values)),
                "mean": finite_or_none(np.mean(values)),
                "median": finite_or_none(np.median(values)),
                "std": finite_or_none(np.std(values, ddof=1)) if values.size > 1 else None,
                "skewness": finite_or_none(scipy_stats.skew(values, bias=False)) if values.size > 2 else None,
                "kurtosis": finite_or_none(scipy_stats.kurtosis(values, bias=False, fisher=True)) if values.size > 3 else None,
                "kde": _kde_curve(values),
                # Đặc trưng cũng phải kiểm định chuẩn như biến gốc: phần lớn là
                # log-return và chỉ báo kỹ thuật, không mặc nhiên chuẩn.
                "normality": _normality_tests(values),
            }
        )
    vif = _variance_inflation_factors(numeric)
    for item in variables:
        item["vif"] = vif.get(item["name"])
    # Appendix: the correlation structure behind the inflated VIF values.
    collinear = [item["name"] for item in variables if (item["vif"] or 0.0) >= 5.0]
    return {
        "computed_on": "features_before_winsorization_and_scaling",
        "normality_hypothesis": {
            "h0": "Biến đặc trưng tuân theo phân phối chuẩn",
            "h1": "Biến đặc trưng không tuân theo phân phối chuẩn",
        },
        "vif_thresholds": {"safe": 5.0, "severe": 10.0},
        "variables": variables,
        "correlation": _correlation_payload(numeric),
        "collinear_features": collinear,
        "collinear_correlation": _correlation_payload(numeric[collinear]) if len(collinear) >= 2 else None,
    }
