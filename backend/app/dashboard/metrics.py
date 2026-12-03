"""Model metric rows, flattened per scoring window.

Validation dài hạn và metric đã settle là hai cửa sổ độc lập: không xếp hạng
chung năm điểm replay với 300 điểm validation.

Không có mô hình nào được đánh dấu là "tốt nhất". Với số quan sát ở đây, chênh
lệch MAE giữa các mô hình nằm trong khoảng nhiễu, nên việc phong một mô hình
đứng đầu là báo cáo nhiễu chứ không phải báo cáo kết quả. Bảng hiệu suất liệt
kê cả năm dòng — gồm cả ``naive`` — để người đọc tự đối chiếu với baseline.
"""

from __future__ import annotations

from ..models import ModelMetric


def _metric_payload(metric: ModelMetric) -> dict:
    return {
        "model_name": metric.model_name,
        "window": metric.window,
        "mae": metric.mae,
        "rmse": metric.rmse,
        "directional_accuracy": metric.directional_accuracy,
        "f1_score": metric.f1_score,
        "roc_auc": metric.roc_auc,
        "skill_vs_naive": metric.skill_vs_naive,
        "observations": metric.observations,
    }


def build_metrics(
    validation_rows: list[ModelMetric], settled_rows: list[ModelMetric]
) -> list[dict]:
    """Both windows flattened into one list, in the order the queries returned."""

    return [
        _metric_payload(metric)
        for rows in (validation_rows, settled_rows)
        for metric in rows
    ]
