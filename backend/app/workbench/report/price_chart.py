"""The T+1..T+5 price fan of section 9, drawn as inline SVG.

Kept apart from :mod:`figures` because it is the one chart of the report that
carries a confidence band and reads on the page as the headline picture rather
than as one of the analysis panels.
"""

from __future__ import annotations

from html import escape

WIDTH, HEIGHT = 760, 260
LEFT, RIGHT, TOP, BOTTOM = 55, 20, 20, 45


def price_forecast_svg(result: dict) -> str:
    forecasts = result.get("forecasts") or []
    if not forecasts:
        return ""
    origin = float(result.get("origin_price") or forecasts[0].get("origin_price"))
    prices = [origin, *[float(item["predicted_price"]) for item in forecasts]]
    lowers = [origin, *[float(item["lower_80"]) for item in forecasts]]
    uppers = [origin, *[float(item["upper_80"]) for item in forecasts]]
    low_value = min(lowers)
    high_value = max(uppers)
    spread = max(0.01, high_value - low_value)
    plot_width = WIDTH - LEFT - RIGHT
    plot_height = HEIGHT - TOP - BOTTOM

    def point(index: int, value: float) -> tuple[float, float]:
        x = LEFT + plot_width * index / max(1, len(prices) - 1)
        y = TOP + (high_value - value) / spread * plot_height
        return x, y

    price_points = " ".join(f"{x:.1f},{y:.1f}" for x, y in (point(i, v) for i, v in enumerate(prices)))
    upper_points = [point(i, value) for i, value in enumerate(uppers)]
    lower_points = [point(i, value) for i, value in enumerate(lowers)]
    band_points = " ".join(f"{x:.1f},{y:.1f}" for x, y in [*upper_points, *reversed(lower_points)])
    labels = ["Cutoff", *[f"T+{item['horizon']}" for item in forecasts]]
    x_labels = "".join(
        f'<text x="{point(index, prices[index])[0]:.1f}" y="{HEIGHT - 14}" text-anchor="middle">{escape(label)}</text>'
        for index, label in enumerate(labels)
    )
    grid = "".join(
        f'<line x1="{LEFT}" x2="{WIDTH-RIGHT}" y1="{TOP + plot_height*i/4:.1f}" y2="{TOP + plot_height*i/4:.1f}" />'
        for i in range(5)
    )
    return f"""<svg class="forecast-chart" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="Giá dự đoán và khoảng dự báo 80 phần trăm">
<g class="grid">{grid}</g>
<polygon class="band" points="{band_points}" />
<polyline class="price-line" points="{price_points}" />
{x_labels}
<text x="8" y="18" class="axis-label">USD/thùng</text>
</svg>"""
