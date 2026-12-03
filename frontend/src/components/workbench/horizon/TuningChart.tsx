import { useMemo } from "react";
import { classifierLabel } from "../../../lib/classifiers";
import { formatMetricNumber } from "../../../lib/format";
import type { WorkbenchTuning, WorkbenchTuningEntry } from "../../../types/api";
import { ChartFrame } from "../ChartFrame";
import { DEPTH_COLORS } from "./palette";

/** Spell a tuned configuration out in full, skipping knobs the model does not have. */
export function configLabel(entry: WorkbenchTuningEntry | null): string {
  if (!entry) return "—";
  const parts: string[] = [];
  if (entry.c != null) parts.push(`C = ${formatMetricNumber(entry.c)}`);
  if (entry.nEstimators != null) parts.push(`n_estimators = ${entry.nEstimators}`);
  if (entry.maxDepth != null) parts.push(`max_depth = ${entry.maxDepth}`);
  if (entry.learningRate != null) parts.push(`learning_rate = ${formatMetricNumber(entry.learningRate)}`);
  if (entry.numLeaves != null) parts.push(`num_leaves = ${entry.numLeaves}`);
  return parts.length > 0 ? parts.join(", ") : "—";
}

export function TuningChart({ tuning, modelName }: { tuning: WorkbenchTuning; modelName: string }) {
  const scored = tuning.grid.filter((item) => item.rocAuc != null);
  const isTree = scored.some((item) => item.nEstimators != null);
  // Logistic varies C alone; the tree models vary n_estimators on the x axis.
  const axisOf = (item: WorkbenchTuningEntry) => (isTree ? item.nEstimators : item.c);
  const seriesOf = (item: WorkbenchTuningEntry) => (isTree ? item.maxDepth : null);
  const estimators = [...new Set(scored.map(axisOf))].filter((item): item is number => item != null).sort((a, b) => a - b);
  const depths = [...new Set(scored.map(seriesOf))].sort((a, b) => (a ?? 0) - (b ?? 0));
  // learning_rate and num_leaves also vary, so several grid points share one
  // (x, series) coordinate. Plot the best AUC among them instead of whichever
  // one happens to come first, which would hide entire branches of the grid.
  const bestAt = (axis: number, series: number | null) => {
    const matches = scored.filter((item) => axisOf(item) === axis && seriesOf(item) === series);
    return matches.length === 0 ? null : matches.reduce((a, b) => ((b.rocAuc as number) > (a.rocAuc as number) ? b : a));
  };
  const best = tuning.best;
  const applied = tuning.applied ?? best;
  // AUC values sit in a narrow band, so anchoring the axis at zero would hide
  // the differences the grid is meant to reveal.
  const values = scored.map((item) => item.rocAuc as number);
  const low = Math.min(...values);
  const high = Math.max(...values);
  const pad = Math.max(0.01, (high - low) * 0.25);

  // Derived purely from the two props, so they are the only dependencies the
  // memoised option needs.
  const option = useMemo(() => scored.length === 0 ? null : {
    grid: { left: 62, right: 20, top: 46, bottom: 44 },
    legend: { top: 6, textStyle: { fontSize: 11 } },
    tooltip: { trigger: "axis" },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: estimators.map(String),
      name: isTree ? "n_estimators" : "C (nghịch đảo cường độ điều chuẩn)",
      nameLocation: "middle",
      nameGap: 26,
    },
    yAxis: {
      type: "value",
      name: "AUC-ROC (tập xác thực)",
      min: Number((low - pad).toFixed(3)),
      max: Number((high + pad).toFixed(3)),
      axisLabel: { formatter: (value: number) => value.toFixed(3) },
    },
    series: depths.map((depth, index) => {
      const color = DEPTH_COLORS[index % DEPTH_COLORS.length];
      return {
      name: depth == null ? "AUC theo C" : `max_depth = ${depth}`,
      type: "line",
      smooth: false,
      // A solid circle, not the default hollow one: the winning point is
      // marked by a ring around a filled centre, and an empty symbol turns
      // itemStyle.color into the outline so that ring never renders.
      symbol: "circle",
      symbolSize: 9,
      lineStyle: { width: 2, color },
      itemStyle: { color },
      data: estimators.map((estimator) => {
        const entry = bestAt(estimator, depth);
        if (!entry) return null;
        const isBest = best != null && entry.rocAuc === best.rocAuc;
        // The winning configuration is marked by size and a dark ring only. It
        // keeps its own line's colour, so emphasis never borrows a hue that
        // means something else on this page.
        return isBest
          ? {
              value: entry.rocAuc,
              symbolSize: 16,
              itemStyle: { color, borderColor: "#101828", borderWidth: 2.5 },
            }
          : entry.rocAuc;
      }),
      label: {
        show: true,
        position: "top",
        fontSize: 9,
        formatter: (item: { value: number | null }) => (item.value == null ? "" : item.value.toFixed(3)),
      },
      };
    }),
  }, [tuning, modelName]);
  if (scored.length === 0) return null;
  return (
    <>
      <ChartFrame option={option} height={320} label={`AUC-ROC theo cấu hình tham số của ${classifierLabel(modelName)}`} />
      {best && (
        <p className="chart-legend">
          <span>
            Đã quét {scored.length} cấu hình. Điểm viền đậm là cấu hình tốt nhất: {configLabel(best)}, AUC = {formatMetricNumber(best.rocAuc)}.
            {isTree && " Mỗi điểm là AUC cao nhất trong các cấu hình cùng toạ độ."}
          </span>
        </p>
      )}
      {applied && (
        <p className="holdout-note">
          Cấu hình áp dụng cho mọi bước sau: <strong>{configLabel(applied)}</strong>. Toàn bộ chỉ tiêu,
          ma trận nhầm lẫn, đường ROC và giá dự báo bên dưới đều sinh ra từ cấu hình này.
        </p>
      )}
    </>
  );
}
