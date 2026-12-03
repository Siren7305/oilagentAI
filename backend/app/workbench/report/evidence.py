"""Section 8: the row-by-row backtest evidence of the test partition."""

from __future__ import annotations

from html import escape

from ..constants import MODEL_LABELS
from .formatting import html_table, percent_text

BASE_HEADERS = ["#", "Ngày gốc", "Ngày test", "Giá gốc", "Giá thực tế", "Thay đổi", "Hướng thực tế"]


def _headers(models: list[str]) -> list[str]:
    headers = list(BASE_HEADERS)
    for name in models:
        headers.extend([f"{MODEL_LABELS[name]} — xác suất tăng", f"{MODEL_LABELS[name]} — đối chiếu"])
    return headers


def _row_cells(row: dict, models: list[str]) -> list[str]:
    predictions = row.get("models") or {}
    cells = [
        str(row.get("row_number")),
        escape(str(row.get("origin_date"))),
        escape(str(row.get("target_date"))),
        f"{float(row.get('origin_price', 0)):.2f}",
        f"{float(row.get('actual_price', 0)):.2f}",
        f"{float(row.get('actual_change_pct', 0)):+.2f}%",
        "Tăng" if row.get("actual_direction") == "up" else "Giảm",
    ]
    for name in models:
        prediction = predictions.get(name) or {}
        cells.append(percent_text(prediction.get("probability_up")))
        cells.append(
            '<span class="hit">Khớp</span>' if prediction.get("correct") else '<span class="miss">Sai</span>'
        )
    return cells


def evidence_section(split: dict) -> str:
    rows = split.get("comparison_rows") or []
    if not rows:
        return ""
    horizon = split.get("comparison_horizon")
    models = [name for name in MODEL_LABELS if any(name in (row.get("models") or {}) for row in rows)]
    return f"""
<h2>8. Bằng chứng backtest từng dòng của tập kiểm tra</h2>
<p class="muted">Toàn bộ {len(rows)} dòng test tại T+{horizon}, đúng bảng đối chiếu hiển thị trên trang Huấn luyện &amp; backtest.
“Khớp” nghĩa là hướng dự báo trùng hướng giá thực tế từ ngày gốc đến ngày test, không phải độ khớp giá tuyệt đối.</p>
{html_table(_headers(models), [_row_cells(row, models) for row in rows], css_class="evidence")}
"""
