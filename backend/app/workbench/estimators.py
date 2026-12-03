"""Model construction, chronological splitting and tuning."""

from __future__ import annotations

import numpy as np
import pandas as pd

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from ..schemas import WorkbenchConfig

from .constants import (
    THRESHOLD_GRID_MAX,
    THRESHOLD_GRID_MIN,
    THRESHOLD_GRID_STEP,
    TUNING_C,
    TUNING_LEARNING_RATE,
    TUNING_MAX_DEPTH,
    TUNING_N_ESTIMATORS,
    TUNING_NUM_LEAVES,
)
from .numeric import finite_or_none

def _model(
    name: str,
    *,
    n_estimators: int | None = None,
    max_depth: int | None = None,
    learning_rate: float | None = None,
    num_leaves: int | None = None,
    C: float | None = None,
):
    """Build an estimator; any argument left as None keeps the default."""

    if name == "logistic_regression":
        return Pipeline(
            [
                ("scale", StandardScaler()),
                (
                    "model",
                    LogisticRegression(
                        C=C if C is not None else 1.0,
                        class_weight="balanced",
                        max_iter=1_000,
                        random_state=42,
                    ),
                ),
            ]
        )
    if name == "xgboost":
        from xgboost import XGBClassifier

        return XGBClassifier(
            n_estimators=n_estimators if n_estimators is not None else 80,
            max_depth=max_depth if max_depth is not None else 3,
            learning_rate=learning_rate if learning_rate is not None else 0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            eval_metric="logloss",
            tree_method="hist",
            n_jobs=1,
            random_state=42,
        )
    if name == "lightgbm":
        from lightgbm import LGBMClassifier

        return LGBMClassifier(
            n_estimators=n_estimators if n_estimators is not None else 80,
            learning_rate=learning_rate if learning_rate is not None else 0.05,
            num_leaves=num_leaves if num_leaves is not None else 15,
            max_depth=max_depth if max_depth is not None else 5,
            min_child_samples=10,
            class_weight="balanced",
            verbosity=-1,
            n_jobs=1,
            random_state=42,
            deterministic=True,
            force_col_wise=True,
        )
    raise ValueError(f"Mô hình không hỗ trợ: {name}")


def _splitter(
    sample_count: int,
    desired_splits: int,
    evaluation_window: int,
    gap: int = 0,
) -> TimeSeriesSplit:
    splits = min(desired_splits, max(2, sample_count // 30))
    # The folds together cover the requested recent 20/40/60-session window.
    # TimeSeriesSplit keeps these folds at the end of the sample, so the price
    # calibration responds to the customer's selected recency window.
    test_size = max(5, evaluation_window // splits)
    while splits > 2 and sample_count - splits * test_size < 30:
        splits -= 1
    if sample_count - splits * test_size < 20:
        test_size = max(5, (sample_count - 20) // splits)
    return TimeSeriesSplit(n_splits=splits, test_size=test_size, gap=gap)


def _three_way_boundaries(sample_count: int, config: WorkbenchConfig, horizon: int) -> dict[str, int]:
    """Cut the sample into train / validation / test in strict time order.

    The boundaries are computed on raw row positions before any model or
    scaler touches the data, so every transform is fitted inside a single
    partition and no future price can reach an earlier one.  The last
    ``horizon`` origins of each fitting partition are purged because their
    labels are read from prices that fall inside the following partition.
    """

    validation_start = int(round(sample_count * config.train_ratio))
    test_ratio = config.test_ratio if config.test_ratio is not None else 0.0
    test_start = int(round(sample_count * (1.0 - test_ratio)))
    # Keep every partition non-empty even on short datasets.
    validation_start = max(horizon + 1, min(sample_count - 2, validation_start))
    test_start = max(validation_start + 1, min(sample_count - 1, test_start))
    return {
        "train_end": max(1, validation_start - horizon),
        "validation_start": validation_start,
        "validation_end": test_start,
        # Fitting for the test report may use train + validation, so the purge
        # is measured back from the test boundary.
        "fit_end": max(1, test_start - horizon),
        "test_start": test_start,
    }


def _parameter_grid(model_name: str) -> list[dict]:
    """Candidate configurations searched for one model.

    The three models expose different knobs, so each gets the grid that matters
    for it rather than a shared one that would leave parameters untuned.
    """

    if model_name == "logistic_regression":
        return [{"C": c} for c in TUNING_C]
    if model_name == "xgboost":
        return [
            {"n_estimators": n, "max_depth": d, "learning_rate": lr}
            for n in TUNING_N_ESTIMATORS
            for d in TUNING_MAX_DEPTH
            for lr in TUNING_LEARNING_RATE
        ]
    if model_name == "lightgbm":
        return [
            {"n_estimators": n, "max_depth": d, "learning_rate": lr, "num_leaves": leaves}
            for n in TUNING_N_ESTIMATORS
            for d in TUNING_MAX_DEPTH
            for lr in TUNING_LEARNING_RATE
            for leaves in TUNING_NUM_LEAVES
        ]
    raise ValueError(f"Mô hình không hỗ trợ: {model_name}")


def _tune_model(
    model_name: str,
    x_train: pd.DataFrame,
    y_train: pd.Series,
    x_validation: pd.DataFrame,
    y_validation: pd.Series,
) -> dict:
    """Grid search scored by AUC-ROC on validation.

    AUC is threshold-free, so the configuration is chosen independently of the
    operating point that :func:`optimal_threshold` picks afterwards. The test
    partition takes no part in either step.
    """

    grid = _parameter_grid(model_name)
    if y_train.nunique() < 2 or y_validation.nunique() < 2:
        return {"grid": [], "best": None, "scored_on": "validation", "metric": "roc_auc"}
    actual = y_validation.to_numpy()
    results = []
    for params in grid:
        model = _model(model_name, **params)
        model.fit(x_train, y_train.to_numpy())
        probabilities = np.asarray(model.predict_proba(x_validation)[:, 1])
        results.append({**params, "roc_auc": finite_or_none(roc_auc_score(actual, probabilities))})
    scored = [item for item in results if item["roc_auc"] is not None]
    best = max(scored, key=lambda item: item["roc_auc"]) if scored else None
    return {
        "grid": results,
        "grid_size": len(results),
        "best": best,
        "scored_on": "validation",
        "metric": "roc_auc",
        "note": "Tập kiểm tra không tham gia bước tinh chỉnh tham số.",
    }


def optimal_threshold(actual: np.ndarray, probabilities: np.ndarray, fallback: float) -> dict:
    """Operating point that maximises Balanced Accuracy on validation.

    A fixed 0.5 cut assumes balanced classes and equal error costs; neither
    holds here, so the cut is searched instead of assumed.
    """

    actual = np.asarray(actual).astype(int)
    if np.unique(actual).size < 2:
        return {"threshold": fallback, "balanced_accuracy": None, "searched": False}
    candidates = np.arange(
        THRESHOLD_GRID_MIN, THRESHOLD_GRID_MAX + THRESHOLD_GRID_STEP / 2, THRESHOLD_GRID_STEP
    )
    best_threshold, best_score = fallback, -1.0
    for threshold in candidates:
        predicted = (np.asarray(probabilities) >= threshold).astype(int)
        score = balanced_accuracy_score(actual, predicted)
        if score > best_score:
            best_threshold, best_score = float(threshold), float(score)
    return {
        "threshold": round(best_threshold, 4),
        "balanced_accuracy": finite_or_none(best_score),
        "searched": True,
        "grid": [round(float(THRESHOLD_GRID_MIN), 2), round(float(THRESHOLD_GRID_MAX), 2)],
        "step": THRESHOLD_GRID_STEP,
        "criterion": "balanced_accuracy",
        "scored_on": "validation",
    }


def direction_at(probability: float, threshold: float) -> str:
    """Label a probability against the operating point chosen on validation."""

    return "up" if float(probability) >= float(threshold) else "down"


def confidence_at(probability: float, threshold: float) -> float:
    """Distance from the operating point, rescaled to 0-1.

    Zero means the observation sits exactly on the cut, one means it reaches a
    certainty bound.  Measuring against the tuned cut rather than a fixed 0.5
    keeps the number consistent with the direction actually published: a
    probability of 0.53 under a 0.55 cut is a weak *down*, not a weak *up*.
    """

    probability = float(probability)
    threshold = min(max(float(threshold), 1e-9), 1.0 - 1e-9)
    span = (1.0 - threshold) if probability >= threshold else threshold
    return float(min(1.0, abs(probability - threshold) / span))


def selected_hyperparameters(tuning: dict) -> dict[str, dict]:
    """Best grid point per model, ready to be splatted into :func:`_model`.

    Models the search could not score (a partition with a single class) are
    absent, so the caller falls back to the default configuration.
    """

    chosen: dict[str, dict] = {}
    for model_name, result in tuning.items():
        best = (result or {}).get("best")
        if not best:
            continue
        # Every key except the score is a constructor argument, so the same
        # helper serves models with entirely different parameter sets.
        chosen[model_name] = {key: value for key, value in best.items() if key != "roc_auc"}
    return chosen