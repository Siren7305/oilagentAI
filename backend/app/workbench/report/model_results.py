"""Per-model blocks inside section c: regression table, confusion matrix, tuning curve."""

from __future__ import annotations

from html import escape

from ..constants import MODEL_LABELS
from .figures import MODEL_COLORS, SERIES_COLORS, bar_figure, line_figure
from .formatting import html_table, number_text, p_value_text, percent_text

COEFFICIENT_HEADERS = ["Biến", "Hệ số", "S.E", "z", "P_value", "Odds Ratio"]
REPORT_HEADERS = ["", "precision", "recall", "f1-score", "support"]
DEFAULT_IMPORTANCE_COLOR = "#8b5cf6"


def config_label(entry: dict | None) -> str:
    """Spell a tuned configuration out in full, skipping knobs the model lacks."""

    if not entry:
        return "—"
    parts = []
    for key in ("C", "n_estimators", "max_depth", "learning_rate", "num_leaves"):
        if entry.get(key) is None:
            continue
        value = entry[key]
        parts.append(f"{key} = {value if not isinstance(value, float) else f'{value:g}'}")
    return ", ".join(parts) or "—"


def tuning_block(tuning: dict | None, model_name: str) -> str:
    """Đồ thị AUC theo cấu hình tham số, đọc như biểu đồ c.2 trên giao diện."""

    if not tuning:
        return ""
    scored = [item for item in (tuning.get("grid") or []) if item.get("roc_auc") is not None]
    if not scored:
        return ""
    is_tree = any(item.get("n_estimators") is not None for item in scored)
    # Lưới của Logistic lưu tham số điều chuẩn dưới khoá "C" viết hoa.
    axis_key = "n_estimators" if is_tree else "C"
    series_key = "max_depth" if is_tree else None
    axis_values = sorted({item[axis_key] for item in scored if item.get(axis_key) is not None})
    series_values = sorted({item.get(series_key) for item in scored} if series_key else {None}, key=lambda item: item or 0)
    series = []
    for index, depth in enumerate(series_values):
        points = []
        for axis in axis_values:
            matches = [
                item
                for item in scored
                if item.get(axis_key) == axis and (series_key is None or item.get(series_key) == depth)
            ]
            if matches:
                # Nhiều cấu hình trùng toạ độ (learning_rate, num_leaves), lấy AUC cao nhất.
                points.append((float(axis), float(max(item["roc_auc"] for item in matches))))
        name = "AUC theo C" if depth is None else f"max_depth = {depth}"
        series.append((name, points, SERIES_COLORS[index % len(SERIES_COLORS)]))
    best = tuning.get("best") or {}
    applied = tuning.get("applied") or best
    figure = line_figure(
        series,
        label=f"AUC-ROC theo cấu hình tham số của {MODEL_LABELS.get(model_name, model_name)}",
        x_label="n_estimators" if is_tree else "C (nghịch đảo cường độ điều chuẩn)",
        y_label="AUC-ROC (tập xác thực)",
        height=250,
        digits=(0 if is_tree else 2, 3),
        markers=True,
    )
    return f"""
<h5>Điều chỉnh tham số tối ưu</h5>
{figure}
<p class="muted">Đã quét {len(scored)} cấu hình, chấm bằng AUC-ROC trên tập xác thực; tập kiểm tra không tham gia bước này.
Cấu hình tốt nhất: <strong>{escape(config_label(best))}</strong> (AUC = {number_text(best.get('roc_auc'))}).
Cấu hình áp dụng cho mọi bước sau: <strong>{escape(config_label(applied))}</strong>.</p>
"""


def _classification_report_rows(report: dict) -> list[list[str]]:
    rows = [
        [
            escape(str(row.get("name"))),
            number_text(row.get("precision")),
            number_text(row.get("recall")),
            number_text(row.get("f1_score")),
            str(row.get("support") or 0),
        ]
        for row in (report.get("classes") or [])
    ]
    for key, title in (("macro_avg", "macro avg"), ("weighted_avg", "weighted avg")):
        average = report.get(key) or {}
        if average:
            rows.append(
                [
                    title,
                    number_text(average.get("precision")),
                    number_text(average.get("recall")),
                    number_text(average.get("f1_score")),
                    str(average.get("support") or 0),
                ]
            )
    return rows


def _coefficient_table(coefficients: list[dict]) -> str:
    if not coefficients:
        return ""
    rows = [
        [
            f"<code>{escape(str(row.get('feature')))}</code>",
            number_text(row.get("coefficient"), 4),
            number_text(row.get("std_error"), 4),
            number_text(row.get("z_value")),
            p_value_text(row.get("p_value")),
            number_text(row.get("odds_ratio"), 4),
        ]
        for row in coefficients
    ]
    return (
        "<h5>Kết quả hồi quy logistic</h5>"
        + html_table(COEFFICIENT_HEADERS, rows)
        + '<p class="muted">Hệ số tính trên biến đã chuẩn hóa: một đơn vị là một độ lệch chuẩn của tập train.</p>'
    )


def _importance_figure(importance: list[dict], model_name: str) -> str:
    return bar_figure(
        [
            (
                str(row.get("feature")),
                float(row.get("importance") or 0.0),
                MODEL_COLORS.get(model_name, DEFAULT_IMPORTANCE_COLOR),
            )
            for row in sorted(importance, key=lambda row: float(row.get("importance") or 0.0))
        ],
        label=f"Mức đóng góp biến {MODEL_LABELS.get(model_name, model_name)}",
        value_label="Mức đóng góp",
        value_digits=4,
    )


def model_block(model: dict, threshold: dict | None) -> str:
    name = str(model.get("model_name"))
    matrix = model.get("confusion_matrix") or {}
    cut = "—" if not threshold else number_text(threshold.get("threshold"), 2)
    searched = "tối ưu Balanced Accuracy trên tập xác thực" if (threshold or {}).get("searched") else "ngưỡng mặc định"
    confusion = html_table(
        ["", "Dự đoán 0", "Dự đoán 1"],
        [
            ["<strong>Thực tế 0</strong>", str(matrix.get("tn", 0)), str(matrix.get("fp", 0))],
            ["<strong>Thực tế 1</strong>", str(matrix.get("fn", 0)), str(matrix.get("tp", 0))],
        ],
        css_class="matrix",
    )
    importance = _importance_figure(model.get("feature_importance") or [], name)
    return f"""
<h4>{escape(MODEL_LABELS.get(name, name))}</h4>
{_coefficient_table(model.get("coefficients") or [])}
<h5>Kết quả tổng hợp — tập kiểm tra · Threshold = {cut} ({searched})</h5>
<div class="matrix-pair">
{confusion}
{html_table(REPORT_HEADERS, _classification_report_rows(model.get("classification_report") or {}))}
</div>
<p class="muted">Accuracy {percent_text(model.get('accuracy'))} · ROC AUC {number_text(model.get('roc_auc'))} · Kappa {number_text(model.get('kappa'))} · Balanced Accuracy {number_text(model.get('balanced_accuracy'))}</p>
{'<h5>Biến có mức đóng góp cao nhất</h5>' + importance if importance else ''}
"""
