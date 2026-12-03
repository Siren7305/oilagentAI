/**
 * The ECharts option of the forecast chart, built from data alone.
 *
 * Keeping it out of the component makes the chart a pure function of the run
 * and the dashboard series: no refs, no lifecycle, and readable end to end.
 */

import type { LineSeriesOption } from "echarts/charts";
import type {
  GridComponentOption,
  LegendComponentOption,
  TooltipComponentOption,
} from "echarts/components";
import type { ComposeOption } from "echarts/core";
import { CLASSIFIER_LABELS } from "../../lib/classifiers";
import { formatDate, formatPrice } from "../../lib/format";
import type {
  DashboardData,
  WorkbenchForecast,
  WorkbenchPriceHistoryPoint,
  WorkbenchRun,
} from "../../types/api";
import { FORECAST_MODELS, FORECAST_MODEL_COLORS, selectedPrice } from "./models";
import type { ClassifierName } from "../../lib/classifiers";

export type ForecastChartOption = ComposeOption<
  LineSeriesOption | GridComponentOption | LegendComponentOption | TooltipComponentOption
>;

export interface ForecastChartInput {
  data?: DashboardData | null;
  run?: WorkbenchRun | null;
  history: WorkbenchPriceHistoryPoint[];
  forecasts: WorkbenchForecast[];
  hasProjection: boolean;
  activeModel: ClassifierName;
  runModel: string;
  showAll: boolean;
}

export function buildForecastChartOption({
  data,
  run,
  history,
  forecasts,
  hasProjection,
  activeModel,
  runModel,
  showAll,
}: ForecastChartInput): ForecastChartOption {
  const categories = hasProjection
    ? [...history.map((point) => point.date), ...forecasts.map((point) => point.forecastDate)]
    : (data?.series ?? []).map((point) => point.tradeDate);
  const sourceSeries = hasProjection
    ? [...history.map((point) => point.price), ...forecasts.map(() => null)]
    : (data?.series ?? []).map((point) => point.actual);
  const comparisonBenchmark = data?.meta.benchmark ?? run?.config.target ?? "brent";
  const comparisonLabel = comparisonBenchmark === "brent" ? "WTI so sánh" : "Brent so sánh";
  const lineSeries: LineSeriesOption[] = [];
  const cutoff = hasProjection ? history.at(-1)?.date : null;
  const lastForecastDate = hasProjection ? forecasts.at(-1)?.forecastDate : null;

  if (hasProjection && cutoff) {
    const selectedBand = forecasts.map((forecast) => selectedPrice(forecast, activeModel, runModel));
    const base = [...history.slice(0, -1).map(() => null), history.at(-1)?.price ?? null, ...selectedBand.map((item) => item?.lower80 ?? null)];
    const width = [...history.slice(0, -1).map(() => null), 0, ...selectedBand.map((item) => item?.lower80 != null && item.upper80 != null ? item.upper80 - item.lower80 : null)];
    lineSeries.push(
      {
        name: "__Khoảng 80% base",
        type: "line",
        stack: "interval-80",
        data: base,
        symbol: "none",
        lineStyle: { opacity: 0 },
        areaStyle: { opacity: 0 },
        silent: true,
        tooltip: { show: false },
      },
      {
        name: "Khoảng dự báo 80%",
        type: "line",
        stack: "interval-80",
        data: width,
        symbol: "none",
        lineStyle: { opacity: 0 },
        areaStyle: { color: "rgba(240, 123, 22, .22)" },
        silent: true,
        tooltip: { show: false },
      },
    );
    const visibleModels = showAll ? FORECAST_MODELS : [activeModel];
    visibleModels.forEach((model) => {
      const projection = forecasts.map((forecast) => selectedPrice(forecast, model, runModel)?.predictedPrice ?? null);
      lineSeries.push({
        name: `Dự báo ${CLASSIFIER_LABELS[model]}`,
        type: "line",
        data: [...history.slice(0, -1).map(() => null), history.at(-1)?.price ?? null, ...projection],
        symbol: "circle",
        symbolSize: model === activeModel ? 7 : 5,
        connectNulls: false,
        lineStyle: { width: model === activeModel ? 2.6 : 1.8, color: FORECAST_MODEL_COLORS[model], type: model === activeModel ? "solid" : "dashed" },
        itemStyle: { color: FORECAST_MODEL_COLORS[model] },
        emphasis: { focus: "series" },
      });
    });
  }

  const option: ForecastChartOption = {
    animationDuration: 340,
    color: ["#082b66", "#f07b16", "#1595a3", "#7457c8", "#7b8799"],
    grid: { left: 48, right: 24, top: 64, bottom: 48, containLabel: false },
    legend: {
      top: 4,
      left: 12,
      itemWidth: 22,
      itemHeight: 8,
      textStyle: { color: "#25324b", fontSize: 12 },
      data: hasProjection
        ? ["Giá thực tế", ...(showAll ? FORECAST_MODELS : [activeModel]).map((model) => `Dự báo ${CLASSIFIER_LABELS[model]}`), "Khoảng dự báo 80%"]
        : ["Giá mục tiêu thực tế", comparisonLabel],
    },
    tooltip: {
      trigger: "axis",
      backgroundColor: "rgba(255,255,255,.98)",
      borderColor: "#d9e1eb",
      textStyle: { color: "#102044", fontSize: 12 },
      formatter: (rawParams: unknown) => {
        const params = Array.isArray(rawParams) ? rawParams as Array<Record<string, unknown>> : [];
        const rawDate = String(params[0]?.axisValue ?? params[0]?.axisValueLabel ?? "");
        const rows = params
          .filter((item) => !String(item.seriesName).startsWith("__") && String(item.seriesName) !== "Khoảng dự báo 80%" && item.value != null)
          .map((item) => `${item.marker ?? ""}${item.seriesName}: <b>${formatPrice(Number(item.value))}</b>`)
          .join("<br/>");
        const forecast = hasProjection ? forecasts.find((item) => item.forecastDate === rawDate) : null;
        const band = forecast ? selectedPrice(forecast, activeModel, runModel) : null;
        const interval = band?.lower80 != null && band.upper80 != null
          ? `<br/><span style="color:#7b4a16">Khoảng 80%: <b>${formatPrice(band.lower80)} – ${formatPrice(band.upper80)}</b></span>`
          : "";
        return `<b>${formatDate(rawDate)}</b><br/>${rows}${interval}`;
      },
    },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: categories,
      axisLine: { lineStyle: { color: "#c8d1df" } },
      axisTick: { show: false },
      axisLabel: { color: "#526077", fontSize: 11, hideOverlap: true, formatter: (value: string) => formatDate(value) },
    },
    yAxis: {
      type: "value",
      scale: true,
      name: data?.meta.unit ?? "USD/thùng",
      nameTextStyle: { color: "#526077", fontSize: 11, align: "left" },
      splitLine: { lineStyle: { color: "#edf1f6" } },
      axisLabel: { color: "#526077", fontSize: 11 },
    },
    series: [
      {
        name: hasProjection ? "Giá thực tế" : "Giá mục tiêu thực tế",
        type: "line",
        data: sourceSeries,
        symbol: "circle",
        symbolSize: 7,
        connectNulls: false,
        lineStyle: { width: 2.4, color: "#082b66" },
        itemStyle: { color: "#082b66" },
        emphasis: { focus: "series" },
        markLine: hasProjection && cutoff ? {
          silent: true,
          symbol: ["none", "none"],
          label: { formatter: "Cutoff", color: "#526077", fontSize: 10 },
          lineStyle: { color: "#8b97a9", type: "dashed", width: 1.2 },
          data: [{ xAxis: cutoff }],
        } : undefined,
        markArea: hasProjection && cutoff && lastForecastDate ? {
          silent: true,
          label: { show: true, formatter: "5 phiên dự báo", color: "#8a5a21", fontSize: 10 },
          itemStyle: { color: "rgba(245, 177, 72, .08)" },
          data: [[{ xAxis: cutoff }, { xAxis: lastForecastDate }]],
        } : undefined,
      },
      ...(!hasProjection ? [{
        name: comparisonLabel,
        type: "line" as const,
        data: (data?.series ?? []).map((point) => point.comparison),
        symbol: "none",
        connectNulls: false,
        lineStyle: { width: 1.6, type: "dashed" as const, color: "#7b8799" },
        itemStyle: { color: "#7b8799" },
        emphasis: { focus: "series" as const },
      }] : []),
      ...lineSeries,
    ],
  };

  return option;
}
