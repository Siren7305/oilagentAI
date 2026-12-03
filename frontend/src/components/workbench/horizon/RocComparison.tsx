import { useMemo } from "react";
import { classifierLabel } from "../../../lib/classifiers";
import { formatMetricNumber } from "../../../lib/format";
import type { WorkbenchDiagnosticHorizon } from "../../../types/api";
import { ChartFrame } from "../ChartFrame";
import { DIAGNOSTIC_MODEL_COLORS } from "./palette";

export function RocComparison({ horizon }: { horizon: WorkbenchDiagnosticHorizon }) {
  const models = horizon.models.filter((item) => item.rocCurve.length > 0);
  const option = useMemo(() => models.length === 0 ? null : {
    grid: { left: 56, right: 20, top: 40, bottom: 50 },
    legend: { top: 6, textStyle: { fontSize: 11 } },
    tooltip: { trigger: "axis" },
    xAxis: { type: "value", min: 0, max: 1, name: "False Positive Rate", nameLocation: "middle", nameGap: 28 },
    yAxis: { type: "value", min: 0, max: 1, name: "True Positive Rate" },
    series: [
      ...models.map((model) => ({
        name: `${classifierLabel(model.modelName)} (AUC ${formatMetricNumber(model.auc)})`,
        type: "line",
        smooth: false,
        showSymbol: false,
        data: model.rocCurve.map((point) => [point.fpr, point.tpr]),
        lineStyle: { width: 2, color: DIAGNOSTIC_MODEL_COLORS[model.modelName] },
        itemStyle: { color: DIAGNOSTIC_MODEL_COLORS[model.modelName] },
      })),
      {
        name: "Ngẫu nhiên",
        type: "line",
        showSymbol: false,
        data: [[0, 0], [1, 1]],
        lineStyle: { width: 1, type: "dashed", color: "#9aa0a6" },
        itemStyle: { color: "#9aa0a6" },
      },
    ],
  }, [horizon]);
  if (models.length === 0) return <p>Chưa dựng được đường ROC cho phiên này.</p>;
  return <ChartFrame option={option} height={420} label={`So sánh ROC ba mô hình tại T+${horizon.horizon}`} />;
}
