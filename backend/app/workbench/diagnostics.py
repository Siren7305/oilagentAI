"""Per-model diagnostic payloads: importance, coefficients, curves."""

from __future__ import annotations

import numpy as np
import pandas as pd

from scipy import stats as scipy_stats
from sklearn.metrics import cohen_kappa_score, confusion_matrix, roc_curve

from .metrics import _classification_report, _downsample_curve, _metric_record
from .numeric import finite_or_none

def _feature_importance(model, feature_names: list[str]) -> list[dict]:
    """Return model-agnostic, normalized feature importances for the UI."""

    values: np.ndarray | None = None
    if hasattr(model, "named_steps") and "model" in model.named_steps:
        estimator = model.named_steps["model"]
        if hasattr(estimator, "coef_"):
            values = np.abs(np.asarray(estimator.coef_)).reshape(-1)
    elif hasattr(model, "feature_importances_"):
        values = np.asarray(model.feature_importances_, dtype=float).reshape(-1)
    if values is None or len(values) != len(feature_names):
        return []
    values = np.nan_to_num(values, nan=0.0, posinf=0.0, neginf=0.0)
    total = float(values.sum())
    if total <= 0:
        return []
    rows = [
        {
            "feature": name,
            "importance": float(value),
            "share": float(value / total),
        }
        for name, value in zip(feature_names, values)
    ]
    rows.sort(key=lambda row: row["importance"], reverse=True)
    return rows[:15]


def _dataset_diagnostics(
    clean: pd.DataFrame,
    y: pd.Series,
    horizon: int,
    model_records: list[dict],
    tuning: dict | None = None,
    thresholds: dict | None = None,
) -> dict:
    """Build compact diagnostics that mirror the research report figures."""

    feature_names = [str(column) for column in clean.columns]
    selected_features = feature_names[:20]
    matrix = clean[selected_features].corr().replace([np.inf, -np.inf], np.nan).fillna(0.0)
    distributions: list[dict] = []
    # Histograms are intentionally limited to six features to keep saved runs
    # and browser payloads small while still showing the data shape.
    for feature in feature_names[:6]:
        values = pd.to_numeric(clean[feature], errors="coerce").dropna().to_numpy(dtype=float)
        if values.size == 0:
            continue
        counts, edges = np.histogram(values, bins=12)
        distributions.append(
            {
                "feature": feature,
                "bins": [float(edge) for edge in edges],
                "counts": [int(count) for count in counts],
                "min": float(np.min(values)),
                "max": float(np.max(values)),
                "mean": float(np.mean(values)),
                "std": float(np.std(values)),
            }
        )
    class_counts = y.astype(int).value_counts().to_dict()
    return {
        "horizon": horizon,
        "rows": int(len(clean)),
        "feature_names": feature_names,
        "class_balance": [
            {"label": "down", "value": int(class_counts.get(0, 0))},
            {"label": "up", "value": int(class_counts.get(1, 0))},
        ],
        "target_name": f"y(t) — T+{horizon}",
        "tuning": tuning or {},
        # Operating point per model, searched on validation.
        "thresholds": thresholds or {},
        "correlation": {
            "features": selected_features,
            "matrix": [
                [float(value) for value in matrix.loc[feature].to_numpy()]
                for feature in selected_features
            ],
        },
        "distributions": distributions,
        "models": model_records,
    }


def _logistic_coefficients(model, feature_names: list[str], fit_features: pd.DataFrame) -> list[dict]:
    """Coefficients, standard errors, p-values and odds ratios.

    The estimator is a scaler + logistic regression pipeline, so the reported
    coefficients are in standardised units: one unit is one standard deviation
    of the training partition.  Standard errors come from the observed Fisher
    information ``inv(X' W X)`` with ``W = diag(p(1-p))``, which is the same
    quantity a statistics package reports.
    """

    try:
        scaler = model.named_steps["scale"]
        classifier = model.named_steps["model"]
    except (AttributeError, KeyError):
        return []
    design = np.asarray(scaler.transform(fit_features), dtype=float)
    probabilities = np.asarray(classifier.predict_proba(design)[:, 1], dtype=float)
    # Intercept first so the covariance matrix matches statistical convention.
    augmented = np.hstack([np.ones((design.shape[0], 1)), design])
    weights = np.clip(probabilities * (1.0 - probabilities), 1e-10, None)
    information = augmented.T @ (augmented * weights[:, None])
    try:
        covariance = np.linalg.inv(information)
    except np.linalg.LinAlgError:
        covariance = np.linalg.pinv(information)
    standard_errors = np.sqrt(np.clip(np.diag(covariance), 0.0, None))
    coefficients = np.concatenate([np.asarray(classifier.intercept_, dtype=float), np.asarray(classifier.coef_[0], dtype=float)])
    names = ["(Hệ số chặn)", *feature_names]
    rows = []
    for index, name in enumerate(names):
        coefficient = float(coefficients[index])
        error = float(standard_errors[index]) if index < standard_errors.size else float("nan")
        if np.isfinite(error) and error > 0:
            z_value = coefficient / error
            p_value = float(2.0 * scipy_stats.norm.sf(abs(z_value)))
        else:
            z_value = float("nan")
            p_value = float("nan")
        rows.append(
            {
                "feature": name,
                "coefficient": finite_or_none(coefficient),
                "std_error": finite_or_none(error),
                "z_value": finite_or_none(z_value),
                "p_value": finite_or_none(p_value),
                "odds_ratio": finite_or_none(np.exp(coefficient)),
            }
        )
    return rows


def _diagnostic_model_record(
    model_name: str,
    horizon: int,
    actual: np.ndarray,
    probabilities: np.ndarray,
    probability_threshold: float,
    model,
    feature_names: list[str],
    fit_features: pd.DataFrame | None = None,
) -> dict:
    metric = _metric_record(model_name, horizon, actual, probabilities, probability_threshold)
    predicted = (np.asarray(probabilities) >= probability_threshold).astype(int)
    actual = np.asarray(actual).astype(int)
    tn, fp, fn, tp = (int(value) for value in confusion_matrix(actual, predicted, labels=[0, 1]).ravel())
    if np.unique(actual).size == 2:
        fpr, tpr, thresholds = roc_curve(actual, probabilities)
        roc = [
            {
                "fpr": fpr_value,
                "tpr": tpr_value,
                "threshold": threshold if np.isfinite(threshold) else None,
            }
            for fpr_value, tpr_value, threshold in zip(
                _downsample_curve(fpr), _downsample_curve(tpr), _downsample_curve(thresholds)
            )
        ]
    else:
        roc = []
    coefficients = (
        _logistic_coefficients(model, feature_names, fit_features)
        if model_name == "logistic_regression" and fit_features is not None
        else []
    )
    return {
        **metric,
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "kappa": finite_or_none(cohen_kappa_score(actual, predicted)),
        "classification_report": _classification_report(actual, predicted),
        "roc_curve": roc,
        "feature_importance": _feature_importance(model, feature_names),
        "coefficients": coefficients,
        "coefficient_scale": "standardized_train_partition_units" if coefficients else None,
    }
