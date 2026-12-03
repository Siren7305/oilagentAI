import { HeatmapChart } from "echarts/charts";
import { GridComponent, TooltipComponent, VisualMapComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useMemo } from "react";
import { ChartFrame } from "./ChartFrame";
import type { WorkbenchCorrelation } from "../../types/api";

echarts.use([HeatmapChart, GridComponent, TooltipComponent, VisualMapComponent, CanvasRenderer]);

// Dải phân kỳ: xanh dương tươi (-1) qua trắng (0) tới đỏ tươi (+1).
const DIVERGING = ["#0b5fd0", "#6fa8ec", "#ffffff", "#f4907f", "#e5231a"];

const CELL = 34;
const MARGIN = { left: 148, right: 26, top: 14, bottom: 132 };

export function CorrelationHeatmap({ correlation, label }: { correlation: WorkbenchCorrelation; label: string }) {
  const { labels, values } = correlation;
  const count = labels.length;

  const option = useMemo(() => {
    if (count === 0) return null;
    const cells: [number, number, number][] = [];
    values.forEach((row, rowIndex) => row.forEach((cell, columnIndex) => {
      if (cell != null) cells.push([columnIndex, rowIndex, Number(cell.toFixed(2))]);
    }));
    return {
      tooltip: {
        position: "top",
        formatter: (item: { value: [number, number, number] }) =>
          `${labels[item.value[1]]} × ${labels[item.value[0]]}<br/><strong>${item.value[2].toFixed(2)}</strong>`,
      },
      // Fixed pixel grid so every cell is an exact square.
      grid: { left: MARGIN.left, top: MARGIN.top, width: count * CELL, height: count * CELL },
      xAxis: { type: "category", data: labels, axisLabel: { rotate: 60, fontSize: 10 }, splitArea: { show: true } },
      yAxis: { type: "category", data: labels, axisLabel: { fontSize: 10 }, splitArea: { show: true } },
      visualMap: {
        min: -1, max: 1, calculable: true, orient: "vertical",
        left: MARGIN.left + count * CELL + 8, top: "middle",
        inRange: { color: DIVERGING },
        textStyle: { fontSize: 10 },
      },
      series: [{
        type: "heatmap",
        data: cells,
        label: {
          show: true,
          fontSize: count > 22 ? 8 : 9,
          formatter: (item: { value: [number, number, number] }) => item.value[2].toFixed(2),
        },
        itemStyle: { borderColor: "rgba(0,0,0,0.08)", borderWidth: 0.5 },
        emphasis: { itemStyle: { shadowBlur: 8, shadowColor: "rgba(0,0,0,.25)" } },
      }],
    };
  }, [labels, values, count]);

  if (count === 0) return null;
  // Ô vuông có cỡ pixel cố định, nên khung phải mở đúng bằng bản vẽ chứ không
  // co theo bề rộng trang; phóng to sẽ nhân cả hai chiều lên cùng hệ số.
  return (
    <ChartFrame
      option={option}
      label={label}
      naturalWidth={MARGIN.left + count * CELL + MARGIN.right + 60}
      height={MARGIN.top + count * CELL + MARGIN.bottom}
    />
  );
}
