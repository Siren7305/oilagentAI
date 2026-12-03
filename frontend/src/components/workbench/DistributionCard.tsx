import type { ReactNode } from "react";
import { ChartFrame } from "./ChartFrame";

/** Màu hai đường tham chiếu, dùng chung cho histogram gốc và đường KDE. */
const MEAN_COLOR = "#d1394a";
const MEDIAN_COLOR = "#2aa876";

const AXIS_TEXT = "#68748a";
const AXIS_LINE = "rgba(16, 32, 68, 0.18)";
const SPLIT_LINE = "rgba(16, 32, 68, 0.08)";

const STAT = new Intl.NumberFormat("vi-VN", { maximumSignificantDigits: 5 });
const AXIS_NUMBER = new Intl.NumberFormat("vi-VN", { maximumSignificantDigits: 3 });

function statText(value: number | null) {
  return value == null ? "—" : STAT.format(value);
}

/** Nhãn trục gọn: mật độ rất nhỏ hoặc tần suất rất lớn chuyển sang lũy thừa 10. */
function axisNumber(value: number) {
  if (value === 0) return "0";
  const magnitude = Math.abs(value);
  if (magnitude < 0.001 || magnitude >= 1e6) return value.toExponential(0).replace("e+", "e");
  return AXIS_NUMBER.format(value);
}

export function ChartLegend() {
  return (
    <p className="chart-legend">
      <span className="legend-mean"><i aria-hidden="true" />Mean (trung bình)</span>
      <span className="legend-median"><i aria-hidden="true" />Median (trung vị)</span>
    </p>
  );
}

/**
 * Cặp trục dùng chung cho biểu đồ phân phối.
 *
 * Tên biến và giá trị Mean/Median được in bằng HTML ở phần chú thích của thẻ,
 * nên biểu đồ không cần title lẫn nhãn trên đường tham chiếu — đó chính là hai
 * lớp chữ trước đây chồng lên nhau ở đỉnh khung vẽ.
 */
export function distributionAxes(densityName: string) {
  return {
    xAxis: {
      type: "value",
      name: "Giá trị",
      nameLocation: "middle",
      nameGap: 26,
      nameTextStyle: { fontSize: 10, color: AXIS_TEXT },
      scale: true,
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
      axisLabel: { fontSize: 10, color: AXIS_TEXT, hideOverlap: true, formatter: axisNumber },
      splitLine: { show: false },
    },
    yAxis: {
      type: "value",
      name: densityName,
      nameGap: 10,
      nameTextStyle: { fontSize: 10, color: AXIS_TEXT, align: "left" },
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { fontSize: 10, color: AXIS_TEXT, hideOverlap: true, formatter: axisNumber },
      splitLine: { lineStyle: { color: SPLIT_LINE, type: "dashed" } },
    },
  };
}

/** Hai đường tham chiếu, không nhãn: số liệu đã nằm ở chú thích của thẻ. */
export function meanMedianMarkLine(mean: number | null, median: number | null) {
  const data: Record<string, unknown>[] = [];
  if (mean != null) data.push({ xAxis: mean, lineStyle: { color: MEAN_COLOR, type: "dashed", width: 1.6 } });
  if (median != null) data.push({ xAxis: median, lineStyle: { color: MEDIAN_COLOR, type: [7, 4], width: 1.6 } });
  return { silent: true, symbol: "none", label: { show: false }, data };
}

export const CHART_TOOLTIP = {
  trigger: "axis",
  borderWidth: 0,
  padding: [7, 10],
  textStyle: { fontSize: 11 },
  axisPointer: { type: "line", lineStyle: { color: "rgba(16, 32, 68, 0.25)" } },
};

interface DistributionCardProps {
  name: string;
  mean: number | null;
  median: number | null;
  ariaLabel: string;
  option: Record<string, unknown> | null;
  height: number;
  badge?: ReactNode;
}

/**
 * Thẻ biểu đồ phân phối: tên biến và Mean/Median ở trên, khung vẽ ở dưới.
 *
 * Thẻ nằm trong lưới hàng chục biểu đồ nhỏ nên dùng thanh công cụ gọn: chỉ
 * phóng to, toàn màn hình và tải PNG; muốn đổi khổ tự do thì kéo góc khung.
 */
export function DistributionCard({ name, mean, median, ariaLabel, option, height, badge }: DistributionCardProps) {
  return (
    <figure className="dist-card">
      <figcaption>
        <span className="dist-name"><strong>{name}</strong>{badge}</span>
        <span className="dist-stats">
          <span className="dist-stat dist-mean">Mean {statText(mean)}</span>
          <span className="dist-stat dist-median">Median {statText(median)}</span>
        </span>
      </figcaption>
      <ChartFrame option={option} height={height} label={ariaLabel} compact />
    </figure>
  );
}
