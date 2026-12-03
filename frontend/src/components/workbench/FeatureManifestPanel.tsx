import { Braces, ChevronDown, Database, Layers3, ListChecks } from "lucide-react";
import type { WorkbenchRun } from "../../types/api";
import { BlockFrame } from "../TableFrame";

const FIELD_LABELS: Record<string, string> = {
  date: "Ngày giao dịch",
  brent_close: "Giá Brent",
  wti_close: "Giá WTI",
  dxy_close: "DXY",
  gold_close: "Giá vàng",
  vix_close: "VIX",
  ovx_close: "OVX",
  sp500_close: "S&P 500",
  us10y_yield: "US10Y",
  brent_wti_spread: "Chênh lệch Brent – WTI",
};

function label(value: string) {
  return FIELD_LABELS[value] ?? value;
}

function importance(value: number, share: number | null) {
  if (share != null) return new Intl.NumberFormat("vi-VN", { style: "percent", maximumFractionDigits: 1 }).format(share);
  return new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 4 }).format(value);
}

export function FeatureManifestPanel({ run, compact = false }: { run: WorkbenchRun; compact?: boolean }) {
  const manifest = run.featureManifest;
  const features = manifest.engineeredFeatures;
  const topImportance = manifest.topImportance.slice(0, compact ? 5 : 10);
  return (
    <details className={`feature-manifest-panel${compact ? " compact" : ""}`} aria-labelledby={`feature-manifest-${run.runId}`} open={!compact || undefined}>
      <summary>
        <div>
          <span className="feature-manifest-icon"><Braces size={18} aria-hidden="true" /></span>
          <div>
            <h3 id={`feature-manifest-${run.runId}`}>Dấu vết biến & đặc trưng</h3>
            <p>Run <code>{run.runId.slice(0, 8)}</code> · mục tiêu {label(manifest.targetField)}</p>
          </div>
        </div>
        <span className="feature-manifest-summary-meta"><strong>{manifest.engineeredFeatureCount} đặc trưng</strong><ChevronDown size={17} aria-hidden="true" /></span>
      </summary>

      <BlockFrame className="feature-manifest-grid" label={`Dấu vết biến & đặc trưng · run ${run.runId.slice(0, 8)}`}>
        <div>
          <h4><Database size={15} aria-hidden="true" />Biến đã ánh xạ</h4>
          {manifest.mappedVariables.length > 0 ? (
            <ul className="mapped-variable-list">
              {manifest.mappedVariables.map((item) => <li key={`${item.source}-${item.field}`}><code>{item.source || "Tính từ Brent & WTI"}</code><span>→</span><strong>{label(item.field)}</strong></li>)}
            </ul>
          ) : <p className="manifest-empty">Run cũ chưa lưu tên cột nguồn; các biến chuẩn vẫn được ghi bên cạnh.</p>}
          <h4><ListChecks size={15} aria-hidden="true" />Biến nguồn được chọn</h4>
          <div className="manifest-tags">
            {manifest.selectedVariables.length > 0 ? manifest.selectedVariables.map((item) => <span key={item}>{label(item)}</span>) : <em>Chỉ dùng đặc trưng kỹ thuật từ biến mục tiêu</em>}
          </div>
        </div>

        <div>
          <h4><Layers3 size={15} aria-hidden="true" />Đặc trưng đã tạo ({features.length})</h4>
          <div className="engineered-feature-list" role="list" aria-label="Danh sách đặc trưng đã tạo">
            {features.length > 0 ? features.map((feature) => <code role="listitem" key={feature}>{feature}</code>) : <span>Backend chưa cung cấp danh sách đặc trưng.</span>}
          </div>
        </div>

        <div>
          <h4><ListChecks size={15} aria-hidden="true" />Độ quan trọng nổi bật</h4>
          {topImportance.length > 0 ? (
            <ol className="manifest-importance-list">
              {topImportance.map((item) => (
                <li key={`${item.modelName ?? "model"}-${item.feature}`}>
                  <span><strong>{item.feature}</strong>{item.modelName && <small>{item.modelName}{item.horizon ? ` · T+${item.horizon}` : ""}</small>}</span>
                  <em>{importance(item.importance, item.share)}</em>
                </li>
              ))}
            </ol>
          ) : <p className="manifest-empty">Chưa có feature importance cho run này.</p>}
        </div>
      </BlockFrame>
    </details>
  );
}
