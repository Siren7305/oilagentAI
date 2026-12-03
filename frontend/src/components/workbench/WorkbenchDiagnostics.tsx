import { BarChart, LineChart, HeatmapChart, PieChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent, VisualMapComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useMemo, useRef, useState } from "react";
import type { RefObject } from "react";
import type { WorkbenchDiagnosticHorizon, WorkbenchDiagnostics as Diagnostics, WorkbenchRun } from "../../types/api";

echarts.use([BarChart, LineChart, HeatmapChart, PieChart, GridComponent, LegendComponent, TooltipComponent, VisualMapComponent, CanvasRenderer]);

function percent(value: number | null | undefined) {
  return value == null ? "—" : `${(value * 100).toFixed(1)}%`;
}

function label(value: string) {
  return ({ logistic_regression: "Logistic Regression", xgboost: "XGBoost", lightgbm: "LightGBM" } as Record<string, string>)[value] ?? value;
}

function useChart(ref: RefObject<HTMLDivElement>, option: Record<string, unknown> | null) {
  useEffect(() => {
    if (!ref.current || !option) return;
    if (typeof navigator !== "undefined" && /jsdom/i.test(navigator.userAgent) && ref.current.clientWidth === 0) return;
    const chart = echarts.init(ref.current);
    chart.setOption(option);
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(ref.current);
    return () => { observer.disconnect(); chart.dispose(); };
  }, [ref, option]);
}

function chartOptions(horizon: WorkbenchDiagnosticHorizon, selectedModel: string) {
  const metricNames = ["directionalAccuracy", "accuracy", "precision", "recall", "f1", "balancedAccuracy", "auc"] as const;
  const metricLabels = ["Hướng", "Accuracy", "Precision", "Recall", "F1", "Balanced", "AUC"];
  const metricSeries = metricNames.map((key, index) => ({
    name: metricLabels[index],
    type: "bar",
    barMaxWidth: 18,
    data: horizon.models.map((model) => Number(model[key] ?? 0)),
  }));
  const metricOption: Record<string, unknown> = {
    tooltip: { trigger: "axis", valueFormatter: (value: number) => percent(value) },
    legend: { top: 0, type: "scroll" },
    grid: { left: 44, right: 12, top: 34, bottom: 56 },
    xAxis: { type: "category", data: horizon.models.map((model) => label(model.modelName)), axisLabel: { rotate: 15, hideOverlap: true } },
    yAxis: { type: "value", min: 0, max: 1, axisLabel: { formatter: (value: number) => `${Math.round(value * 100)}%` } },
    series: metricSeries,
  };

  const rocSeries: Array<{ name: string; type: string; showSymbol: boolean; smooth?: boolean; data: number[][] }> = horizon.models.filter((model) => model.rocCurve.length > 0).map((model) => ({
    name: label(model.modelName), type: "line", showSymbol: false, smooth: false,
    data: model.rocCurve.map((point) => [point.fpr, point.tpr]),
  }));
  rocSeries.push({ name: "Ngẫu nhiên", type: "line", showSymbol: false, data: [[0, 0], [1, 1]] });
  const rocOption: Record<string, unknown> = {
    tooltip: { trigger: "axis", valueFormatter: (value: number) => percent(value) },
    legend: { top: 0, type: "scroll" },
    grid: { left: 42, right: 14, top: 34, bottom: 36 },
    xAxis: { type: "value", min: 0, max: 1, name: "False Positive Rate" },
    yAxis: { type: "value", min: 0, max: 1, name: "True Positive Rate" },
    series: rocSeries,
  };

  const corr = horizon.correlation;
  const heatData = corr ? corr.matrix.flatMap((line, row) => line.map((value, column) => [column, row, Number(value.toFixed(3))])) : [];
  const corrOption: Record<string, unknown> | null = corr ? {
    tooltip: { position: "top", formatter: (params: { value: [number, number, number] }) => `${corr.features[params.value[1]]} × ${corr.features[params.value[0]]}: ${params.value[2].toFixed(2)}` },
    grid: { left: 96, right: 20, top: 12, bottom: 72 },
    xAxis: { type: "category", data: corr.features, axisLabel: { rotate: 45, fontSize: 10 } },
    yAxis: { type: "category", data: corr.features, axisLabel: { fontSize: 10 } },
    visualMap: { min: -1, max: 1, calculable: true, orient: "horizontal", left: "center", bottom: 0 },
    series: [{ type: "heatmap", data: heatData, emphasis: { itemStyle: { shadowBlur: 8, shadowColor: "rgba(0,0,0,.25)" } } }],
  } : null;

  const importance = (horizon.models.find((model) => model.modelName === selectedModel) ?? horizon.models[0])?.featureImportance ?? [];
  const importanceOption: Record<string, unknown> = {
    tooltip: { trigger: "axis", valueFormatter: (value: number) => value.toFixed(3) },
    grid: { left: 118, right: 22, top: 12, bottom: 22 },
    xAxis: { type: "value" },
    yAxis: { type: "category", inverse: true, data: importance.slice(0, 12).map((item) => item.feature) },
    series: [{ type: "bar", data: importance.slice(0, 12).map((item) => item.share || item.importance), itemStyle: { color: "#0b4db8" }, barMaxWidth: 16 }],
  };
  const classOption: Record<string, unknown> = {
    tooltip: { trigger: "item", formatter: (params: { name: string; value: number; percent: number }) => `${params.name}: ${params.value} (${params.percent}%)` },
    series: [{ type: "pie", radius: ["42%", "72%"], label: { formatter: "{b}: {c}" }, data: horizon.classBalance.map((item) => ({ name: item.label === "up" ? "Tăng" : "Không tăng", value: item.value })) }],
  };
  return { metricOption, rocOption, corrOption, importanceOption, classOption };
}

export function WorkbenchDiagnostics({ run }: { run: WorkbenchRun }) {
  const diagnostics: Diagnostics | null | undefined = run.diagnostics;
  const horizons = diagnostics?.horizons ?? [];
  const [horizonNumber, setHorizonNumber] = useState<number>(run.config.horizon);
  const [selectedModel, setSelectedModel] = useState(run.displayModel);
  const horizon = useMemo(() => horizons.find((item) => item.horizon === horizonNumber) ?? horizons.at(-1), [horizons, horizonNumber]);
  const options = useMemo(() => horizon ? chartOptions(horizon, selectedModel) : null, [horizon, selectedModel]);
  const metricRef = useRef<HTMLDivElement>(null);
  const rocRef = useRef<HTMLDivElement>(null);
  const corrRef = useRef<HTMLDivElement>(null);
  const importanceRef = useRef<HTMLDivElement>(null);
  const classRef = useRef<HTMLDivElement>(null);
  useChart(metricRef, options?.metricOption ?? null);
  useChart(rocRef, options?.rocOption ?? null);
  useChart(corrRef, options?.corrOption ?? null);
  useChart(importanceRef, options?.importanceOption ?? null);
  useChart(classRef, options?.classOption ?? null);

  if (!horizon) return <section className="workbench-panel diagnostics-panel"><h2>Phân tích chẩn đoán</h2><p>Phiên chạy chưa trả về dữ liệu chẩn đoán. Hãy chạy lại với dữ liệu có đủ nhãn tăng / không tăng.</p></section>;
  const selected = horizon.models.find((model) => model.modelName === selectedModel) ?? horizon.models[0];
  return <section className="workbench-panel diagnostics-panel" aria-labelledby="diagnostics-title">
    <div className="diagnostics-heading"><div><h2 id="diagnostics-title">Biểu đồ phân tích mô hình</h2><p>ROC và ma trận nhầm lẫn dùng holdout test; feature importance lấy từ mô hình fit trên train; tương quan và phân phối mô tả toàn bộ dòng dùng được.</p></div><label>Horizon<select value={horizon.horizon} onChange={(event) => setHorizonNumber(Number(event.target.value))}>{horizons.map((item) => <option value={item.horizon} key={item.horizon}>T+{item.horizon}</option>)}</select></label></div>
    <div className="diagnostics-toolbar"><label>Mô hình xem feature importance<select value={selectedModel} onChange={(event) => setSelectedModel(event.target.value)}>{horizon.models.map((model) => <option value={model.modelName} key={model.modelName}>{label(model.modelName)}</option>)}</select></label><span>{horizon.rows} dòng dùng được trước khi chia · {horizon.models[0]?.observations ?? 0} dòng holdout test ở T+{horizon.horizon}.</span></div>
    <div className="diagnostics-grid"><article><h3>So sánh metric</h3><div ref={metricRef} className="diagnostic-chart" /></article><article><h3>ROC curve</h3><div ref={rocRef} className="diagnostic-chart" /></article><article><h3>Cân bằng lớp</h3><div ref={classRef} className="diagnostic-chart diagnostic-chart-small" /></article><article><h3>Feature importance · {label(selected?.modelName ?? selectedModel)}</h3><div ref={importanceRef} className="diagnostic-chart" /></article><article className="diagnostic-wide"><h3>Ma trận tương quan</h3><div ref={corrRef} className="diagnostic-chart" /></article></div>
    <div className="diagnostic-confusion"><h3>Confusion matrix trên test</h3><div className="confusion-cards">{horizon.models.map((model) => <article key={model.modelName}><strong>{label(model.modelName)}</strong>{model.confusionMatrix ? <div className="confusion-matrix" aria-label={`Confusion matrix ${label(model.modelName)}`}><span /><span className="axis-label">Dự đoán tăng</span><span className="axis-label">Dự đoán không tăng</span><span className="axis-label">Thực tế tăng</span><b>{model.confusionMatrix.tp}</b><b>{model.confusionMatrix.fn}</b><span className="axis-label">Thực tế không tăng</span><b>{model.confusionMatrix.fp}</b><b>{model.confusionMatrix.tn}</b></div> : <p>Chưa đủ hai lớp.</p>}<small>Precision {percent(model.precision)} · Recall {percent(model.recall)} · Specificity {percent(model.specificity)}</small></article>)}</div></div>
    {horizon.distributions.length > 0 && <details className="diagnostic-distributions"><summary>Phân phối biến đầu vào ({horizon.distributions.length})</summary><div>{horizon.distributions.map((distribution) => <span key={distribution.feature}><strong>{distribution.feature}</strong><small>μ {distribution.mean.toFixed(2)} · σ {distribution.std.toFixed(2)}</small></span>)}</div></details>}
  </section>;
}
