import { useState } from "react";
import { ArrowDownRight, ArrowRight, ArrowUpRight, Boxes, ChevronLeft, ChevronRight, TrendingDown, TrendingUp } from "lucide-react";
import { formatPercent, formatPrice, formatShortDate } from "../lib/format";
import type { DashboardData, TrendDirection, WorkbenchRun } from "../types/api";

function Change({ value, label, direction }: { value: number | null; label: string; direction?: TrendDirection | null }) {
  if (value == null) return <span className="kpi-note">Chưa đủ dữ liệu để so sánh</span>;
  const positive = direction ? direction === "up" : value > 0;
  const flat = direction ? direction === "flat" : value === 0;
  const Icon = flat ? ArrowRight : positive ? ArrowUpRight : ArrowDownRight;
  return (
    <span className={flat ? "kpi-change neutral" : positive ? "kpi-change positive" : "kpi-change negative"}>
      <Icon size={15} strokeWidth={2.2} aria-hidden="true" />
      {formatPercent(value, true)} <span className="comparison-note">{label}</span>
    </span>
  );
}

export function KpiStrip({ data, modelRun }: { data?: DashboardData | null; modelRun: WorkbenchRun | null }) {
  // One entry per forecast horizon; each entry already carries every model's probability.
  const horizons = Array.from(new Set((modelRun?.forecasts ?? []).map((item) => item.horizon))).sort((a, b) => a - b);
  const [horizonIndex, setHorizonIndex] = useState(0);
  const activeIndex = horizons.length === 0 ? 0 : Math.min(horizonIndex, horizons.length - 1);
  const activeHorizon = horizons[activeIndex];
  const activeForecast = activeHorizon == null
    ? undefined
    : modelRun?.forecasts.find((item) => item.horizon === activeHorizon);

  const actualPoints = data?.series.filter((point) => point.actual != null) ?? [];
  const historyPoints = modelRun?.priceHistory ?? [];
  const currentActual = data?.kpis.latestActual ?? historyPoints.at(-1)?.price ?? null;
  const previousActual = actualPoints.length > 1 ? actualPoints.at(-2)?.actual ?? null : null;
  const previousHistory = historyPoints.length > 1 ? historyPoints.at(-2)?.price ?? null : null;
  const previousPrice = previousActual ?? previousHistory;
  const actualChange = currentActual != null && previousPrice != null && previousPrice !== 0
    ? ((currentActual - previousPrice) / previousPrice) * 100
    : null;
  const lastActualDate = actualPoints.at(-1)?.tradeDate ?? data?.meta.asOfDate ?? historyPoints.at(-1)?.date ?? null;
  const probabilities = activeForecast ? Object.values(activeForecast.modelProbabilities) : [];
  const upVotes = probabilities.filter((value) => value >= (modelRun?.config.signalThreshold ?? .5)).length;
  const totalModels = probabilities.length || 3;
  const consensusDirection = upVotes * 2 > totalModels ? "up" : "down";
  const ConsensusIcon = consensusDirection === "up" ? TrendingUp : TrendingDown;

  return (
    <section className="kpi-strip" aria-label="Chỉ số chính">
      <article className="kpi-item">
        <h3>Giá EIA tham chiếu mới nhất <span>({formatShortDate(lastActualDate)})</span></h3>
        <p><strong>{formatPrice(currentActual)}</strong> <span>{data?.meta.unit ?? "USD/thùng"}</span></p>
        <Change value={actualChange} label="so với phiên trước" />
      </article>
      <article className="kpi-item">
        <h3>Run mô hình đang dùng</h3>
        <p><Boxes size={22} /><strong>{modelRun ? "3 mô hình" : "Chưa huấn luyện"}</strong></p>
        <span className="kpi-note">{modelRun ? `${modelRun.filename} · cutoff ${formatShortDate(modelRun.dataCutoffTime)}` : "Hãy nhập dữ liệu và chạy mô hình"}</span>
      </article>
      <article className={`kpi-item outlook-card ${modelRun ? consensusDirection : "unknown"}`}>
        <div className="outlook-header">
          <h3>Đồng thuận T+{activeHorizon ?? 1} <span>({formatShortDate(activeForecast?.forecastDate)})</span></h3>
          {horizons.length > 1 && (
            <div className="horizon-nav">
              <button
                type="button"
                onClick={() => setHorizonIndex(Math.max(0, activeIndex - 1))}
                disabled={activeIndex === 0}
                aria-label="Phiên dự báo trước"
              >
                <ChevronLeft size={16} aria-hidden="true" />
              </button>
              <span aria-live="polite">{activeIndex + 1}/{horizons.length}</span>
              <button
                type="button"
                onClick={() => setHorizonIndex(Math.min(horizons.length - 1, activeIndex + 1))}
                disabled={activeIndex === horizons.length - 1}
                aria-label="Phiên dự báo kế tiếp"
              >
                <ChevronRight size={16} aria-hidden="true" />
              </button>
            </div>
          )}
        </div>
        <p className="outlook-value">
          <ConsensusIcon size={24} strokeWidth={2.2} aria-hidden="true" />
          <strong>{modelRun ? (consensusDirection === "up" ? "Tăng" : "Không tăng") : "Chưa có"}</strong>
        </p>
        <span className="kpi-note interval-note">{modelRun ? `${upVotes}/${totalModels} mô hình dự báo tăng; từng xác suất hiển thị bên dưới.` : "Không dùng dự báo tổng hợp từ pipeline cũ."}</span>
      </article>
    </section>
  );
}
