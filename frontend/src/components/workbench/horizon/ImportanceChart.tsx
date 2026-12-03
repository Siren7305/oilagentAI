import { useMemo } from "react";
import { classifierLabel } from "../../../lib/classifiers";
import { formatMetricNumber, formatMetricPercent } from "../../../lib/format";
import type { WorkbenchDiagnosticModel } from "../../../types/api";
import { ChartFrame } from "../ChartFrame";
import { DIAGNOSTIC_MODEL_COLORS, FALLBACK_BAR_COLOR } from "./palette";

/** The chart stays readable at this many bars; the rest contribute very little. */
const TOP_FEATURES = 15;

export function ImportanceChart({ model }: { model: WorkbenchDiagnosticModel }) {
  const rows = useMemo(
    () => [...model.featureImportance]
      .sort((left, right) => left.importance - right.importance)
      .slice(-TOP_FEATURES),
    [model.featureImportance],
  );
  const option = useMemo(() => rows.length === 0 ? null : {
    grid: { left: 140, right: 90, top: 12, bottom: 40 },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    xAxis: { type: "value", name: "Mức đóng góp", nameLocation: "middle", nameGap: 26 },
    yAxis: { type: "category", data: rows.map((item) => item.feature), axisLabel: { fontSize: 10 } },
    series: [{
      type: "bar",
      data: rows.map((item) => item.importance),
      itemStyle: { color: DIAGNOSTIC_MODEL_COLORS[model.modelName] ?? FALLBACK_BAR_COLOR },
      label: {
        show: true, position: "right", fontSize: 10,
        formatter: (item: { dataIndex: number; value: number }) =>
          `${formatMetricNumber(item.value)} (${formatMetricPercent(rows[item.dataIndex].share, 2)})`,
      },
    }],
  }, [rows, model.modelName]);
  if (rows.length === 0) return <p>Mô hình không cung cấp mức đóng góp biến.</p>;
  return <ChartFrame option={option} height={380} label={`Mức đóng góp biến ${classifierLabel(model.modelName)}`} />;
}
