"""Section b: descriptive statistics, KDE, normality, correlation and VIF of the features."""

from __future__ import annotations

from html import escape

from . import normality
from .figures import bar_figure, density_figure, heatmap_figure
from .formatting import figure_card, html_table, number_text

GROUP_TITLES = {
    "log_return_ma": "Log-return và trung bình trượt",
    "momentum_volatility_technical": "Momentum, Volatility và chỉ báo kỹ thuật",
    "macro": "Biến vĩ mô",
}

DESCRIBE_HEADERS = ["Biến", "Min", "Max", "Mean", "Std", "Skewness", "Kurtosis", "VIF"]

VIF_SEVERE_COLOR = "#e5453a"
VIF_WATCH_COLOR = "#f0a020"
VIF_SAFE_COLOR = "#2aa876"


def _describe_rows(variables: list[dict]) -> list[list[str]]:
    return [
        [
            f"<code>{escape(str(item.get('name')))}</code>",
            number_text(item.get("min"), 4),
            number_text(item.get("max"), 4),
            number_text(item.get("mean"), 4),
            number_text(item.get("std"), 4),
            number_text(item.get("skewness")),
            number_text(item.get("kurtosis")),
            number_text(item.get("vif"), 2),
        ]
        for item in variables
    ]


def _density_groups(variables: list[dict]) -> str:
    groups = []
    for group, title in GROUP_TITLES.items():
        rows = [item for item in variables if item.get("group") == group and item.get("kde")]
        if not rows:
            continue
        cards = "".join(
            figure_card(
                str(item.get("name")),
                density_figure(
                    (item.get("kde") or {}).get("x") or [],
                    (item.get("kde") or {}).get("y") or [],
                    item.get("mean"),
                    item.get("median"),
                    label=f"Mật độ {item.get('name')}",
                ),
                f"Mean {number_text(item.get('mean'), 4)} · Median {number_text(item.get('median'), 4)}",
            )
            for item in rows
        )
        groups.append(f"<h4>{escape(title)} <small>{len(rows)} biến</small></h4><div class=\"fig-grid\">{cards}</div>")
    return "".join(groups)


def _vif_figure(variables: list[dict], safe: float, severe: float) -> str:
    scored = sorted(
        [item for item in variables if item.get("vif") is not None],
        key=lambda item: float(item["vif"]),
    )
    return bar_figure(
        [
            (
                str(item.get("name")),
                float(item["vif"]),
                VIF_SEVERE_COLOR
                if float(item["vif"]) >= severe
                else VIF_WATCH_COLOR
                if float(item["vif"]) >= safe
                else VIF_SAFE_COLOR,
            )
            for item in scored
        ],
        label="VIF các biến đặc trưng",
        value_label="VIF (Variance Inflation Factor)",
        value_digits=2,
    )


def _collinear_appendix(analysis: dict, safe: float) -> str:
    collinear_map = analysis.get("collinear_correlation")
    if not collinear_map:
        return ""
    names = ", ".join(str(item) for item in (analysis.get("collinear_features") or []))
    return f"""
<h3>b.6. Phụ lục: ma trận tương quan của các biến có VIF ≥ {safe:.0f}</h3>
{heatmap_figure(collinear_map.get('labels') or [], collinear_map.get('values') or [], label='Ma trận tương quan các biến cộng tuyến')}
<p class="muted">{escape(names)}.</p>
"""


def feature_analysis_section(analysis: dict) -> str:
    variables = analysis.get("variables") or []
    if not variables:
        return ""
    hypothesis = analysis.get("normality_hypothesis") or {}
    thresholds = analysis.get("vif_thresholds") or {"safe": 5.0, "severe": 10.0}
    safe = float(thresholds.get("safe", 5.0))
    severe = float(thresholds.get("severe", 10.0))
    correlation = analysis.get("correlation") or {}
    return f"""
<h2>6. b. Thống kê mô tả và phân phối của biến đặc trưng</h2>
<h3>b.1. Thống kê mô tả các biến đặc trưng</h3>
{html_table(DESCRIBE_HEADERS, _describe_rows(variables))}
<p class="muted">Tính trên bộ đặc trưng như lúc tạo ra, trước bước winsorize và chuẩn hóa.</p>
<h3>b.2. Biểu đồ mật độ (KDE) từng biến</h3>
{_density_groups(variables)}
<h3>b.3. Kết quả kiểm định phân phối chuẩn của các biến đặc trưng</h3>
<p class="notice-soft"><strong>H0:</strong> {escape(str(hypothesis.get('h0', '')))}<br><strong>H1:</strong> {escape(str(hypothesis.get('h1', '')))}</p>
{html_table(normality.HEADERS, normality.rows(variables, "name"))}
<p class="muted">Kolmogorov–Smirnov dùng tham số ước lượng từ chính mẫu (dạng Lilliefors) nên p-value mang tính tham khảo; Shapiro–Wilk chỉ lấy tối đa 5000 quan sát gần nhất.</p>
<h3>b.4. Ma trận tương quan các biến đặc trưng</h3>
{heatmap_figure(correlation.get('labels') or [], correlation.get('values') or [], label='Ma trận tương quan các biến đặc trưng')}
<h3>b.5. VIF các biến đặc trưng</h3>
<p class="muted">Ngưỡng đọc: an toàn VIF &lt; {safe:.0f} · cần chú ý {safe:.0f} ≤ VIF &lt; {severe:.0f} · nghiêm trọng VIF ≥ {severe:.0f}.</p>
{_vif_figure(variables, safe, severe)}
{_collinear_appendix(analysis, safe)}
"""
