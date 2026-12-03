import { lazy, Suspense, useMemo } from "react";
import { DashboardEmpty, DashboardError, DashboardSkeleton } from "../DashboardStates";
import { DashboardToolbar } from "../DashboardToolbar";
import { GeminiAssistant } from "../assistant/GeminiAssistant";
import { KpiStrip } from "../KpiStrip";
import { displayModelOf, hasWorkbenchPriceProjection, type ForecastModelChoice } from "../forecast/models";
import { ModelOverview } from "../workbench/ModelOverview";
import { useMarketRefresh } from "../../hooks/useMarketRefresh";
import { formatDate } from "../../lib/format";
import type { DashboardData, DashboardFilters, WorkbenchRun } from "../../types/api";

const ForecastChart = lazy(() => import("../ForecastChart"));

interface OverviewPageProps {
  filters: DashboardFilters;
  onFiltersChange: (filters: DashboardFilters) => void;
  data: DashboardData | null;
  loading: boolean;
  error: string | null;
  reload: () => void;
  run: WorkbenchRun | null;
  onRunApplied: (run: WorkbenchRun) => void;
  onConfigure: () => void;
  modelChoice: ForecastModelChoice;
  onModelChoiceChange: (choice: ForecastModelChoice) => void;
  compareAll: boolean;
  onCompareAllChange: (compare: boolean) => void;
}

function benchmarkLabel(data: DashboardData | null, filters: DashboardFilters): string {
  return data?.meta.benchmarkLabel ?? (filters.benchmark === "brent" ? "Brent" : "WTI");
}

export function OverviewPage({
  filters,
  onFiltersChange,
  data,
  loading,
  error,
  reload,
  run,
  onRunApplied,
  onConfigure,
  modelChoice,
  onModelChoiceChange,
  compareAll,
  onCompareAllChange,
}: OverviewPageProps) {
  const market = useMarketRefresh(filters.benchmark, reload);
  const hasProjection = hasWorkbenchPriceProjection(run);
  // The model the reader is currently looking at: the run's neutral default
  // until they pick another one in the chart's selector.
  const activeModel = modelChoice === "auto" ? displayModelOf(run) : modelChoice;
  const hasData = Boolean(data && (
    data.series.length > 0 || data.timeline.length > 0 || data.metrics.length > 0 || data.kpis.latestActual != null
  ));
  const chartTitle = useMemo(() => {
    if (hasProjection && run) {
      const target = run.config.target === "brent" ? "Brent" : "WTI";
      return `${target}: giá thực tế & dự báo 5 phiên · ${run.filename}`;
    }
    return `${benchmarkLabel(data, filters)}: giá EIA tham chiếu (${formatDate(filters.from)} - ${formatDate(filters.to)})`;
  }, [data, filters, hasProjection, run]);

  return (
    <>
      <div className="dashboard-heading" id="tong-quan">
        <div>
          <h1>{benchmarkLabel(data, filters)}: mô hình xu hướng 5 phiên</h1>
          <p>Giá tính bằng USD/thùng, cập nhật tự động hằng ngày (không trong ngày).</p>
        </div>
        <DashboardToolbar
          filters={filters}
          onChange={onFiltersChange}
          onRefresh={() => void market.refresh()}
          refreshing={market.refreshing}
        />
      </div>

      {market.message && <div className="refresh-progress" role="status">{market.message}</div>}

      {loading && !data ? <DashboardSkeleton /> : error ? (
        <DashboardError message={error} onRetry={reload} />
      ) : !hasProjection && (!data || !hasData) ? (
        <DashboardEmpty onRetry={reload} />
      ) : (
        <>
          {loading && <div className="refresh-progress" role="status">Đang cập nhật dữ liệu...</div>}
          <KpiStrip data={data} modelRun={run} />
          <div className="primary-grid overview-operational-grid">
            <section className="panel chart-panel">
              <div className="panel-header">
                <h2>{chartTitle}</h2>
              </div>
              <Suspense fallback={<div className="chart-loading" role="status">Đang tải biểu đồ...</div>}>
                <ForecastChart
                  data={data}
                  run={run}
                  modelChoice={modelChoice}
                  onModelChoiceChange={onModelChoiceChange}
                  compareAll={compareAll}
                  onCompareAllChange={onCompareAllChange}
                />
              </Suspense>
              <p className="chart-note">
                {hasProjection && run
                  ? `Đường giá thực lấy từ ${run.filename}; giá và khoảng 80% do backend suy ra từ tập train của từng classifier. Cutoff ${run.dataCutoffTime}.`
                  : `Run hiện tại chưa có projection giá đầy đủ, nên biểu đồ chỉ hiển thị chuỗi EIA tham chiếu và không tự dựng giá. Nguồn: ${data?.meta.source ?? "Workbench"}.`}
              </p>
            </section>
            <GeminiAssistant filters={filters} data={data} workbenchRun={run} onRunApplied={onRunApplied} />
          </div>
          <ModelOverview run={run} activeModel={activeModel} onConfigure={onConfigure} />
        </>
      )}
    </>
  );
}
