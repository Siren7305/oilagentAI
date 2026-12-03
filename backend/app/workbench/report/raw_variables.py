"""Section a: descriptive statistics and distribution of the uploaded prices."""

from __future__ import annotations

from html import escape

from . import normality
from .figures import histogram_figure
from .formatting import figure_card, html_table, number_text

DESCRIBE_HEADERS = ["Ký hiệu", "Tên biến", "N", "Mean", "Std", "Min", "Median", "Max", "Skewness", "Kurtosis"]


def _describe_rows(variables: list[dict]) -> list[list[str]]:
    return [
        [
            f"<code>{escape(str(item.get('symbol')))}</code>"
            + (" <small>(mục tiêu)</small>" if item.get("is_target") else ""),
            escape(str(item.get("label") or "")),
            str(item.get("count") or 0),
            number_text(item.get("mean")),
            number_text(item.get("std")),
            number_text(item.get("min")),
            number_text(item.get("median")),
            number_text(item.get("max")),
            number_text(item.get("skewness")),
            number_text(item.get("kurtosis")),
        ]
        for item in variables
    ]


def _histograms(variables: list[dict]) -> str:
    return "".join(
        figure_card(
            str(item.get("symbol")),
            histogram_figure(
                (item.get("histogram") or {}).get("counts") or [],
                (item.get("histogram") or {}).get("bin_edges") or [],
                item.get("mean"),
                item.get("median"),
                label=f"Phân phối {item.get('symbol')}",
            ),
            f"Mean {number_text(item.get('mean'), 4)} · Median {number_text(item.get('median'), 4)}",
        )
        for item in variables
    )


def raw_analysis_section(analysis: dict) -> str:
    variables = analysis.get("variables") or []
    if not variables:
        return ""
    hypothesis = analysis.get("normality_hypothesis") or {}
    return f"""
<h2>5. a. Thống kê mô tả và phân phối của dữ liệu gốc</h2>
<h3>a.1. Thống kê mô tả các biến giá và biến thị trường</h3>
{html_table(DESCRIBE_HEADERS, _describe_rows(variables))}
<p class="muted">Kurtosis theo định nghĩa Fisher: phân phối chuẩn có Skewness và Kurtosis đều bằng 0.</p>
<h3>a.2. Biểu đồ mật độ phân phối</h3>
<p class="muted">Đường đứt đỏ là Mean, đường đứt xanh lá là Median.</p>
<div class="fig-grid">{_histograms(variables)}</div>
<h3>a.3. Kiểm định phân phối chuẩn của biến gốc</h3>
<p class="notice-soft"><strong>H0:</strong> {escape(str(hypothesis.get('h0', '')))}<br><strong>H1:</strong> {escape(str(hypothesis.get('h1', '')))}</p>
{html_table(normality.HEADERS, normality.rows(variables, "symbol"))}
"""
