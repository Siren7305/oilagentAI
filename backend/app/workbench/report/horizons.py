"""Section c: per-horizon model results, and section d: the ROC comparison."""

from __future__ import annotations

from html import escape

from ..constants import MODEL_LABELS
from .figures import MODEL_COLORS, line_figure
from .formatting import html_table, number_text, percent_text
from .model_results import model_block, tuning_block

PERFORMANCE_HEADERS = [
    "Mô hình",
    "Directional Accuracy",
    "F1-score",
    "AUC-ROC",
    "Accuracy",
    "Precision",
    "Recall",
    "Balanced Accuracy",
    "Specificity",
]
DEFAULT_ROC_COLOR = "#5b8ff9"


def _performance_table(models: list[dict]) -> str:
    return html_table(
        PERFORMANCE_HEADERS,
        [
            [
                escape(MODEL_LABELS.get(str(model.get("model_name")), str(model.get("model_name")))),
                percent_text(model.get("directional_accuracy")),
                percent_text(model.get("f1_score")),
                number_text(model.get("roc_auc")),
                percent_text(model.get("accuracy")),
                percent_text(model.get("precision")),
                percent_text(model.get("recall")),
                percent_text(model.get("balanced_accuracy")),
                percent_text(model.get("specificity")),
            ]
            for model in models
        ],
    )


def _roc_figure(models: list[dict], horizon_number: int) -> str:
    series = [
        (
            f"{MODEL_LABELS.get(str(model.get('model_name')), str(model.get('model_name')))} (AUC {number_text(model.get('roc_auc'))})",
            [(float(point["fpr"]), float(point["tpr"])) for point in (model.get("roc_curve") or [])],
            MODEL_COLORS.get(str(model.get("model_name")), DEFAULT_ROC_COLOR),
        )
        for model in models
        if model.get("roc_curve")
    ]
    return line_figure(
        series,
        label=f"So sánh ROC ba mô hình tại T+{horizon_number}",
        x_label="False Positive Rate",
        y_label="True Positive Rate",
        x_bounds=(0.0, 1.0),
        y_bounds=(0.0, 1.0),
        height=300,
        reference_diagonal=True,
    )


def _horizon_block(horizon: dict) -> str:
    number = horizon.get("horizon")
    models = horizon.get("models") or []
    thresholds = horizon.get("thresholds") or {}
    tuning = horizon.get("tuning") or {}
    balance = {str(item.get("label")): int(item.get("value") or 0) for item in (horizon.get("class_balance") or [])}
    rows = int(horizon.get("rows") or 0)
    model_blocks = "".join(
        model_block(model, thresholds.get(str(model.get("model_name"))))
        + tuning_block(tuning.get(str(model.get("model_name"))), str(model.get("model_name")))
        for model in models
    )
    return f"""
<h3>c. T+{number} — hiệu suất, hồi quy, tinh chỉnh và mức đóng góp biến</h3>
{_performance_table(models)}
<p class="muted">Biến mục tiêu <code>{escape(str(horizon.get('target_name')))}</code>: {balance.get('down', 0)} quan sát lớp 0 (không tăng),
{balance.get('up', 0)} quan sát lớp 1 (tăng) trên tổng {rows} dòng
({percent_text(balance.get('up', 0) / rows if rows else None)} thuộc lớp 1).</p>
{model_blocks}
<h4>d. So sánh đường ROC của ba mô hình tại T+{number}</h4>
{_roc_figure(models, number)}
"""


def horizon_section(diagnostics: dict) -> str:
    horizons = (diagnostics or {}).get("horizons") or []
    if not horizons:
        return ""
    return "<h2>7. c. Kết quả mô hình theo từng phiên dự báo</h2>" + "".join(
        _horizon_block(horizon) for horizon in horizons
    )
