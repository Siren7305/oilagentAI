import { LineChart } from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { BarChart3 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { CLASSIFIER_LABELS } from "../lib/classifiers";
import type { DashboardData, WorkbenchRun } from "../types/api";
import { buildForecastChartOption } from "./forecast/chartOption";
import { ForecastPriceTable } from "./forecast/ForecastPriceTable";
import {
  FORECAST_MODELS,
  displayModelOf,
  hasWorkbenchPriceProjection,
  selectedPrice,
  type ForecastModelChoice,
} from "./forecast/models";

echarts.use([LineChart, GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent, CanvasRenderer]);

export type { ForecastModelChoice } from "./forecast/models";
export { hasWorkbenchPriceProjection } from "./forecast/models";

const HISTORY_SESSIONS = 60;

interface ForecastChartProps {
  data?: DashboardData | null;
  run?: WorkbenchRun | null;
  modelChoice?: ForecastModelChoice;
  onModelChoiceChange?: (model: ForecastModelChoice) => void;
  compareAll?: boolean;
  onCompareAllChange?: (compare: boolean) => void;
}

export default function ForecastChart({
  data,
  run,
  modelChoice,
  onModelChoiceChange,
  compareAll,
  onCompareAllChange,
}: ForecastChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [internalChoice, setInternalChoice] = useState<ForecastModelChoice>("auto");
  const [internalCompareAll, setInternalCompareAll] = useState(false);
  const choice = modelChoice ?? internalChoice;
  const showAll = compareAll ?? internalCompareAll;
  const hasProjection = hasWorkbenchPriceProjection(run);
  const defaultModel = displayModelOf(run);
  const runModel = run?.displayModel ?? defaultModel;
  const activeModel = choice === "auto" ? defaultModel : choice;
  const history = useMemo(
    () => hasProjection
      ? [...run.priceHistory].sort((left, right) => left.date.localeCompare(right.date)).slice(-HISTORY_SESSIONS)
      : [],
    [hasProjection, run],
  );
  const forecasts = useMemo(
    () => hasProjection ? [...run.forecasts].sort((left, right) => left.horizon - right.horizon) : [],
    [hasProjection, run],
  );

  const changeChoice = (next: ForecastModelChoice) => {
    setInternalChoice(next);
    onModelChoiceChange?.(next);
  };

  const changeCompare = (next: boolean) => {
    setInternalCompareAll(next);
    onCompareAllChange?.(next);
  };

  useEffect(() => {
    if (!containerRef.current || (!hasProjection && (data?.series.length ?? 0) === 0)) return;
    // jsdom does not provide a canvas context; keep unit tests deterministic while
    // allowing the real browser renderer to initialise normally.
    if (typeof navigator !== "undefined" && /jsdom/i.test(navigator.userAgent) && containerRef.current.clientWidth === 0) return;
    const chart = echarts.init(containerRef.current, undefined, { renderer: "canvas" });
    chart.setOption(
      buildForecastChartOption({ data, run, history, forecasts, hasProjection, activeModel, runModel, showAll }),
    );
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(containerRef.current);
    return () => {
      observer.disconnect();
      chart.dispose();
    };
  }, [activeModel, data, forecasts, hasProjection, history, run, runModel, showAll]);

  if (!hasProjection && (data?.series.length ?? 0) === 0) {
    return (
      <div className="chart-empty" role="status">
        <BarChart3 size={30} aria-hidden="true" />
        <strong>Chưa có chuỗi dữ liệu để vẽ biểu đồ</strong>
        <span>Hãy chạy replay hoặc chờ lần cập nhật dữ liệu tiếp theo.</span>
      </div>
    );
  }

  return (
    <>
      {hasProjection && (
        <div className="forecast-chart-controls">
          <label htmlFor="forecast-model-choice">Mô hình hiển thị
            <select id="forecast-model-choice" value={choice} onChange={(event) => changeChoice(event.target.value as ForecastModelChoice)}>
              <option value="auto">Mặc định ({CLASSIFIER_LABELS[defaultModel]})</option>
              {FORECAST_MODELS.map((model) => (
                <option
                  key={model}
                  value={model}
                  disabled={!forecasts.some((forecast) => selectedPrice(forecast, model, runModel)?.predictedPrice != null)}
                >
                  {CLASSIFIER_LABELS[model]}
                </option>
              ))}
            </select>
          </label>
          <label className="compare-models-control"><input type="checkbox" checked={showAll} onChange={(event) => changeCompare(event.target.checked)} />So sánh cả 3 mô hình</label>
          <span className="chart-source-inline">Nguồn: {run.filename} · cutoff {run.dataCutoffTime}</span>
        </div>
      )}
      <div
        ref={containerRef}
        className="chart-canvas"
        role="img"
        aria-label={hasProjection
          ? `Biểu đồ giá thực tế và giá dự báo 5 phiên của ${CLASSIFIER_LABELS[activeModel]}, có khoảng dự báo 80%`
          : "Biểu đồ giá dầu EIA tham chiếu"}
      />
      {hasProjection && (
        <ForecastPriceTable forecasts={forecasts} activeModel={activeModel} runModel={runModel} showAll={showAll} />
      )}
    </>
  );
}
