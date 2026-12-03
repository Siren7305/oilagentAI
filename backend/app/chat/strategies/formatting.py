"""Cách viết số trong mọi câu trả lời về chiến lược."""

from __future__ import annotations

from ...workbench.constants import MODEL_LABELS


def model_label(model_name: str | None) -> str:
    return MODEL_LABELS.get(model_name or "", model_name or "—")


def _vn(text: str) -> str:
    """Dấu thập phân tiếng Việt là dấu phẩy."""
    return text.replace(".", ",")


def percent(value: float | None) -> str:
    return "—" if value is None else _vn(f"{float(value) * 100:.2f}") + "%"


def ratio(value: float | None) -> str:
    return "—" if value is None else _vn(f"{float(value):.4f}")


def metric_text(key: str, value: float | None) -> str:
    """ROC-AUC đọc theo thang 0–1; các chỉ tiêu còn lại đọc theo phần trăm."""
    return ratio(value) if key == "roc_auc" else percent(value)
