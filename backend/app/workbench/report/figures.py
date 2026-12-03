"""Inline SVG figures for the printable run report.

The report is a standalone HTML file meant to be saved as PDF, so it cannot run
the ECharts bundle the workbench uses.  Every figure the training page draws is
re-drawn here as plain SVG from the same saved numbers: same reading, but it
prints.
"""

from __future__ import annotations

from html import escape

FIGURE_WIDTH = 720

# Cùng bảng màu với giao diện workbench để báo cáo và màn hình đọc như một.
MODEL_COLORS = {
    "logistic_regression": "#3b6fd4",
    "xgboost": "#e5843a",
    "lightgbm": "#2aa876",
}
SERIES_COLORS = ["#5b8ff9", "#e5843a", "#2aa876", "#9254de", "#d1394a"]
MEAN_COLOR = "#c22b3d"
MEDIAN_COLOR = "#0f7a52"
DIVERGING = ["#0b5fd0", "#6fa8ec", "#ffffff", "#f4907f", "#e5231a"]


def axis_number(value: float, digits: int = 2) -> str:
    """Nhãn trục gọn: rất nhỏ hoặc rất lớn thì chuyển sang lũy thừa 10."""

    magnitude = abs(value)
    if value == 0:
        return "0"
    if magnitude < 0.001 or magnitude >= 1e6:
        return f"{value:.0e}".replace("e+0", "e").replace("e-0", "e-")
    text = f"{value:.{digits}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


class _Plot:
    """Ánh xạ tuyến tính từ toạ độ dữ liệu sang pixel của khung SVG."""

    def __init__(
        self,
        width: int,
        height: int,
        x_bounds: tuple[float, float],
        y_bounds: tuple[float, float],
        left: int = 58,
        right: int = 18,
        top: int = 16,
        bottom: int = 44,
    ) -> None:
        self.width, self.height = width, height
        self.left, self.right, self.top, self.bottom = left, right, top, bottom
        self.x0, self.x1 = self._widen(x_bounds)
        self.y0, self.y1 = self._widen(y_bounds)

    @staticmethod
    def _widen(bounds: tuple[float, float]) -> tuple[float, float]:
        low, high = float(bounds[0]), float(bounds[1])
        if high > low:
            return low, high
        spread = abs(low) if low else 1.0
        return low - spread * 0.5, low + spread * 0.5

    @property
    def plot_width(self) -> float:
        return self.width - self.left - self.right

    @property
    def plot_height(self) -> float:
        return self.height - self.top - self.bottom

    def px(self, value: float) -> float:
        return self.left + (float(value) - self.x0) / (self.x1 - self.x0) * self.plot_width

    def py(self, value: float) -> float:
        return self.top + (self.y1 - float(value)) / (self.y1 - self.y0) * self.plot_height

    def frame(self, x_label: str, y_label: str, digits: tuple[int, int] = (2, 2), ticks: int = 5) -> str:
        """Lưới, vạch chia và tên hai trục."""

        parts = []
        for index in range(ticks):
            ratio = index / (ticks - 1)
            y = self.top + self.plot_height * ratio
            value = self.y1 - (self.y1 - self.y0) * ratio
            parts.append(f'<line class="grid" x1="{self.left:.1f}" x2="{self.width - self.right:.1f}" y1="{y:.1f}" y2="{y:.1f}" />')
            parts.append(f'<text class="tick" x="{self.left - 6:.1f}" y="{y + 3.5:.1f}" text-anchor="end">{escape(axis_number(value, digits[1]))}</text>')
            x = self.left + self.plot_width * ratio
            value = self.x0 + (self.x1 - self.x0) * ratio
            parts.append(f'<text class="tick" x="{x:.1f}" y="{self.height - self.bottom + 16:.1f}" text-anchor="middle">{escape(axis_number(value, digits[0]))}</text>')
        parts.append(
            f'<text class="axis-name" x="{self.left + self.plot_width / 2:.1f}" y="{self.height - 6:.1f}" text-anchor="middle">{escape(x_label)}</text>'
        )
        parts.append(f'<text class="axis-name" x="4" y="11">{escape(y_label)}</text>')
        return "".join(parts)


def _legend(entries: list[tuple[str, str]], width: int) -> str:
    """Chú giải một dòng, canh giữa dưới đáy hình."""

    if not entries:
        return ""
    items = []
    offset = 0.0
    for name, color in entries:
        items.append((offset, name, color))
        offset += 16 + len(name) * 6.2
    start = max(6.0, (width - offset) / 2)
    parts = []
    for position, name, color in items:
        x = start + position
        parts.append(f'<rect class="key" x="{x:.1f}" y="0" width="10" height="10" fill="{color}" />')
        parts.append(f'<text class="tick" x="{x + 14:.1f}" y="9">{escape(name)}</text>')
    return "".join(parts)


def _figure(width: int, height: int, body: str, label: str) -> str:
    return (
        f'<svg class="fig" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}" '
        f'preserveAspectRatio="xMidYMid meet">{body}</svg>'
    )


def line_figure(
    series: list[tuple[str, list[tuple[float, float]], str]],
    *,
    label: str,
    x_label: str,
    y_label: str,
    width: int = FIGURE_WIDTH,
    height: int = 260,
    x_bounds: tuple[float, float] | None = None,
    y_bounds: tuple[float, float] | None = None,
    digits: tuple[int, int] = (2, 2),
    markers: bool = False,
    reference_diagonal: bool = False,
) -> str:
    """Một hoặc nhiều đường: dùng cho KDE, ROC và AUC theo cấu hình tham số."""

    points = [point for _, data, _ in series for point in data]
    if not points:
        return ""
    legend_height = 18 if len(series) > 1 else 0
    plot = _Plot(
        width,
        height - legend_height,
        x_bounds or (min(x for x, _ in points), max(x for x, _ in points)),
        y_bounds or (min(y for _, y in points), max(y for _, y in points)),
    )
    body = [plot.frame(x_label, y_label, digits)]
    if reference_diagonal:
        body.append(
            f'<line class="diagonal" x1="{plot.px(0):.1f}" y1="{plot.py(0):.1f}" '
            f'x2="{plot.px(1):.1f}" y2="{plot.py(1):.1f}" />'
        )
    for name, data, color in series:
        if not data:
            continue
        drawn = " ".join(f"{plot.px(x):.1f},{plot.py(y):.1f}" for x, y in data)
        body.append(f'<polyline class="series" points="{drawn}" stroke="{color}" />')
        if markers:
            body.extend(
                f'<circle class="dot" cx="{plot.px(x):.1f}" cy="{plot.py(y):.1f}" r="3" fill="{color}" />'
                for x, y in data
            )
    if legend_height:
        body.append(
            f'<g transform="translate(0,{height - legend_height + 4})">'
            f'{_legend([(name, color) for name, _, color in series], width)}</g>'
        )
    return _figure(width, height, "".join(body), label)


def bar_figure(
    rows: list[tuple[str, float, str]],
    *,
    label: str,
    value_label: str,
    width: int = FIGURE_WIDTH,
    value_digits: int = 3,
) -> str:
    """Cột ngang xếp theo giá trị: dùng cho VIF và mức đóng góp biến."""

    if not rows:
        return ""
    left, right, top, bottom = 150, 76, 12, 40
    row_height = 20
    height = top + bottom + row_height * len(rows)
    high = max(value for _, value, _ in rows)
    plot = _Plot(width, height, (0.0, high if high > 0 else 1.0), (0.0, 1.0), left, right, top, bottom)
    body = [
        f'<line class="grid" x1="{left}" x2="{width - right}" y1="{top + row_height * len(rows):.1f}" '
        f'y2="{top + row_height * len(rows):.1f}" />'
    ]
    for index, (name, value, color) in enumerate(rows):
        y = top + index * row_height + 3
        bar = max(1.0, plot.px(value) - left)
        body.append(f'<rect class="bar" x="{left}" y="{y:.1f}" width="{bar:.1f}" height="{row_height - 7}" fill="{color}" />')
        body.append(f'<text class="tick" x="{left - 6}" y="{y + row_height - 10:.1f}" text-anchor="end">{escape(name)}</text>')
        body.append(
            f'<text class="tick" x="{left + bar + 5:.1f}" y="{y + row_height - 10:.1f}">{escape(axis_number(value, value_digits))}</text>'
        )
    body.append(
        f'<text class="axis-name" x="{left + (width - left - right) / 2:.1f}" y="{height - 8}" text-anchor="middle">{escape(value_label)}</text>'
    )
    return _figure(width, height, "".join(body), label)


def histogram_figure(
    counts: list[int],
    edges: list[float],
    mean: float | None,
    median: float | None,
    *,
    label: str,
    width: int = 344,
    height: int = 190,
) -> str:
    """Histogram kèm hai đường tham chiếu Mean và Median."""

    if not counts or len(edges) < 2:
        return ""
    plot = _Plot(width, height, (edges[0], edges[-1]), (0.0, float(max(counts) or 1)), 46, 12, 12, 38)
    body = [plot.frame("Giá trị", "Tần suất", (2, 0))]
    baseline = plot.py(0)
    for index, count in enumerate(counts):
        x = plot.px(edges[index])
        end = plot.px(edges[index + 1])
        top_y = plot.py(count)
        body.append(
            f'<rect class="bar" x="{x:.1f}" y="{top_y:.1f}" width="{max(0.6, end - x - 0.6):.1f}" '
            f'height="{max(0.0, baseline - top_y):.1f}" fill="#6f9ef5" />'
        )
    for value, color in ((mean, MEAN_COLOR), (median, MEDIAN_COLOR)):
        if value is None:
            continue
        x = plot.px(value)
        body.append(f'<line class="marker" x1="{x:.1f}" x2="{x:.1f}" y1="{plot.top}" y2="{baseline:.1f}" stroke="{color}" />')
    return _figure(width, height, "".join(body), label)


def density_figure(
    x_values: list[float],
    y_values: list[float],
    mean: float | None,
    median: float | None,
    *,
    label: str,
    width: int = 344,
    height: int = 190,
) -> str:
    """Đường mật độ KDE kèm hai đường tham chiếu Mean và Median."""

    if not x_values or not y_values:
        return ""
    plot = _Plot(width, height, (min(x_values), max(x_values)), (0.0, max(y_values) or 1.0), 46, 12, 12, 38)
    body = [plot.frame("Giá trị", "Mật độ", (2, 2))]
    curve = " ".join(f"{plot.px(x):.1f},{plot.py(y):.1f}" for x, y in zip(x_values, y_values))
    baseline = plot.py(0)
    body.append(
        f'<polygon class="area" points="{plot.px(x_values[0]):.1f},{baseline:.1f} {curve} '
        f'{plot.px(x_values[-1]):.1f},{baseline:.1f}" />'
    )
    body.append(f'<polyline class="series" points="{curve}" stroke="#3b6fd4" />')
    for value, color in ((mean, MEAN_COLOR), (median, MEDIAN_COLOR)):
        if value is None:
            continue
        x = plot.px(value)
        body.append(f'<line class="marker" x1="{x:.1f}" x2="{x:.1f}" y1="{plot.top}" y2="{baseline:.1f}" stroke="{color}" />')
    return _figure(width, height, "".join(body), label)


def _diverging_color(value: float) -> str:
    """Nội suy tuyến tính trên dải năm màu, giống visualMap của giao diện."""

    ratio = min(1.0, max(0.0, (value + 1.0) / 2.0)) * (len(DIVERGING) - 1)
    low = int(ratio)
    high = min(low + 1, len(DIVERGING) - 1)
    weight = ratio - low

    def channel(index: int) -> int:
        start = int(DIVERGING[low][1 + index * 2 : 3 + index * 2], 16)
        end = int(DIVERGING[high][1 + index * 2 : 3 + index * 2], 16)
        return round(start + (end - start) * weight)

    return f"#{channel(0):02x}{channel(1):02x}{channel(2):02x}"


def heatmap_figure(labels: list[str], values: list[list[float | None]], *, label: str) -> str:
    """Ma trận tương quan: ô vuông tô theo dải xanh–trắng–đỏ."""

    count = len(labels)
    if count == 0:
        return ""
    cell = 30 if count <= 16 else 22 if count <= 26 else 17
    left, top, bottom, right = 132, 8, 118, 16
    width = left + count * cell + right
    height = top + count * cell + bottom
    show_numbers = count <= 16
    body = []
    for row_index, row in enumerate(values):
        for column_index, item in enumerate(row[:count]):
            if item is None:
                continue
            x = left + column_index * cell
            y = top + row_index * cell
            body.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{_diverging_color(float(item))}" '
                f'stroke="rgba(0,0,0,0.08)" stroke-width="0.5" />'
            )
            if show_numbers:
                body.append(
                    f'<text class="cell" x="{x + cell / 2:.1f}" y="{y + cell / 2 + 3:.1f}" text-anchor="middle">{float(item):.2f}</text>'
                )
    for index, name in enumerate(labels):
        y = top + index * cell + cell / 2 + 3
        body.append(f'<text class="tick" x="{left - 6}" y="{y:.1f}" text-anchor="end">{escape(name)}</text>')
        x = left + index * cell + cell / 2
        body.append(
            f'<text class="tick" transform="rotate(-60 {x:.1f} {top + count * cell + 8})" '
            f'x="{x:.1f}" y="{top + count * cell + 8}" text-anchor="end">{escape(name)}</text>'
        )
    return _figure(width, height, "".join(body), label)
