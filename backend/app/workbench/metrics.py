"""Classification metrics computed from probabilities."""

from __future__ import annotations

import numpy as np

from collections import defaultdict
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support, precision_score, recall_score, roc_auc_score

from .constants import MODEL_NAMES
from .numeric import finite_or_none

def _metric_record(
    model_name: str,
    horizon: int,
    actual: np.ndarray,
    probabilities: np.ndarray,
    probability_threshold: float,
) -> dict:
    predicted = probabilities >= probability_threshold
    actual = np.asarray(actual).astype(int)
    predicted = np.asarray(predicted).astype(int)
    matrix = confusion_matrix(actual, predicted, labels=[0, 1])
    tn, fp, fn, tp = (int(value) for value in matrix.ravel())
    precision = float(precision_score(actual, predicted, zero_division=0))
    recall = float(recall_score(actual, predicted, zero_division=0))
    specificity = float(tn / (tn + fp)) if tn + fp else None
    balanced = float(balanced_accuracy_score(actual, predicted))
    auc = float(roc_auc_score(actual, probabilities)) if np.unique(actual).size == 2 else None
    return {
        "model_name": model_name,
        "horizon": horizon,
        "directional_accuracy": float(accuracy_score(actual, predicted)),
        "f1_score": float(f1_score(actual, predicted, zero_division=0)),
        "precision": precision,
        "recall": recall,
        "specificity": specificity,
        "balanced_accuracy": balanced,
        "roc_auc": auc,
        "accuracy": float(accuracy_score(actual, predicted)),
        "observations": int(len(actual)),
    }


def _downsample_curve(values: np.ndarray, limit: int = 101) -> list[float]:
    """Keep ROC payloads compact while retaining the endpoints."""

    values = np.asarray(values, dtype=float)
    if len(values) <= limit:
        return [float(value) for value in values]
    indices = np.linspace(0, len(values) - 1, limit, dtype=int)
    return [float(values[index]) for index in indices]


def _classification_report(actual: np.ndarray, predicted: np.ndarray) -> dict:
    """Per-class precision/recall/F1/support plus macro and weighted averages."""

    precision, recall, f1, support = precision_recall_fscore_support(
        actual, predicted, labels=[0, 1], zero_division=0
    )
    classes = [
        {
            "label": index,
            "name": "0 (không tăng)" if index == 0 else "1 (tăng)",
            "precision": finite_or_none(precision[index]),
            "recall": finite_or_none(recall[index]),
            "f1_score": finite_or_none(f1[index]),
            "support": int(support[index]),
        }
        for index in (0, 1)
    ]
    averages = {}
    for average in ("macro", "weighted"):
        avg_precision, avg_recall, avg_f1, _ = precision_recall_fscore_support(
            actual, predicted, labels=[0, 1], average=average, zero_division=0
        )
        averages[f"{average}_avg"] = {
            "precision": finite_or_none(avg_precision),
            "recall": finite_or_none(avg_recall),
            "f1_score": finite_or_none(avg_f1),
            "support": int(len(actual)),
        }
    return {"classes": classes, **averages}


def _aggregate_metrics(metrics: list[dict]) -> list[dict]:
    by_model: dict[str, list[dict]] = defaultdict(list)
    for metric in metrics:
        by_model[metric["model_name"]].append(metric)
    summaries = []
    for model_name in MODEL_NAMES:
        rows = by_model[model_name]
        # A holdout can legitimately skip a model when the retained training
        # portion contains only one class.  Walk-forward validation still
        # requires all models, but keeping aggregation tolerant here lets the
        # API return the usable holdout rows and an explanatory warning.
        if not rows:
            continue
        summaries.append(
            {
                "model_name": model_name,
                "directional_accuracy": float(np.mean([row["directional_accuracy"] for row in rows])),
                "f1_score": float(np.mean([row["f1_score"] for row in rows])),
                "precision": float(np.mean([row["precision"] for row in rows])),
                "recall": float(np.mean([row["recall"] for row in rows])),
                "specificity": (
                    float(np.mean([row["specificity"] for row in rows if row["specificity"] is not None]))
                    if any(row["specificity"] is not None for row in rows)
                    else None
                ),
                "balanced_accuracy": float(np.mean([row["balanced_accuracy"] for row in rows])),
                "roc_auc": (
                    float(np.mean([row["roc_auc"] for row in rows if row["roc_auc"] is not None]))
                    if any(row["roc_auc"] is not None for row in rows)
                    else None
                ),
                "accuracy": float(np.mean([row["accuracy"] for row in rows])),
                "observations": int(sum(row["observations"] for row in rows)),
            }
        )
    return summaries
