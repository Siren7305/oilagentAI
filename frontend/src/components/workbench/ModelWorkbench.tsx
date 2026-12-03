import {
  BarChart3,
  Bot,
  CalendarDays,
  CheckCircle2,
  Database,
  Download,
  Info,
  Leaf,
  LoaderCircle,
  Play,
  RotateCcw,
  Settings2,
} from "lucide-react";
import type { WorkbenchConfig, WorkbenchField, WorkbenchPreview, WorkbenchRun } from "../../types/api";
import { classifierLabel } from "../../lib/classifiers";
import { formatMetricPercent } from "../../lib/format";
import { workbenchExportUrl } from "../../lib/api";
import { useSplitRatios } from "../../hooks/useSplitRatios";
import { WorkflowProgress, type WorkflowProgressState } from "./WorkflowProgress";
import { FeatureAudit } from "./FeatureAudit";
import { TableFrame } from "../TableFrame";
import { ComparisonNotes } from "./ComparisonNotes";

interface ModelWorkbenchProps {
  preview: WorkbenchPreview | null;
  mapping: Record<string, WorkbenchField | "">;
  config: WorkbenchConfig;
  run: WorkbenchRun | null;
  busy: boolean;
  error: string | null;
  onChange: (config: WorkbenchConfig) => void;
  onTrain: (configOverride?: WorkbenchConfig) => void;
  onGoData: () => void;
  /** Clears the whole workbench session back to its empty state. */
  onReset: () => void;
  workflowState: WorkflowProgressState;
}

// Nhóm nhân tố liên thị trường - phần duy nhất còn cho chọn. Ba nhóm còn lại
// (động học giá, xu hướng, biến động) luôn được tính theo đúng đặc tả.
const VARIABLE_ROWS = [
  { key: "sp500_close", label: "S&P 500", detail: "SP500_lret — log-return, trạng thái thị trường cổ phiếu" },
  { key: "vix_close", label: "VIX", detail: "VIXCLS_lret — log-return, tâm lý rủi ro và bất định" },
  { key: "ovx_close", label: "OVX", detail: "OVX_lret — log-return biến động hàm ý của dầu thô" },
  { key: "dxy_close", label: "USD Index", detail: "DTWEXBGS_lret — log-return, sức mạnh đồng USD" },
  { key: "us10y_yield", label: "US10Y", detail: "DGS10_diff — sai phân bậc 1 lợi suất trái phiếu Mỹ 10 năm" },
  { key: "gold_close", label: "Giá vàng", detail: "Dgold_diff — sai phân bậc 1 giá vàng" },
  { key: "brent_wti_spread", label: "Chênh lệch Brent – WTI", detail: "spread — mức chênh lệch Brent trừ WTI; cần cả hai cột giá" },
];

export function ModelWorkbench({ preview, mapping, config, run: incomingRun, busy, error, onChange, onTrain, onGoData, onReset, workflowState }: ModelWorkbenchProps) {
  const split = useSplitRatios(config, onChange);

  if (!preview) {
    return (
      <div className="workbench-page">
        <div className="workbench-empty"><Database size={38} /><h1>Chưa có dữ liệu làm việc</h1><p>Hãy tải CSV hoặc XLSX và hoàn tất ánh xạ cột trước khi cấu hình mô hình.</p><button className="primary-button" type="button" onClick={onGoData}>Đi tới Nguồn & dữ liệu</button></div>
      </div>
    );
  }

  // Kết quả chỉ hiện sau khi bấm chạy trên chính tệp đang mở. Run của
  // dataset khác không được mô tả dữ liệu hiện tại.
  const run = incomingRun && incomingRun.datasetId === preview.datasetId ? incomingRun : null;

  const mappedFields = new Set(Object.values(mapping).filter(Boolean));
  const selectedVariables = new Set(config.selectedVariables ?? []);
  const variableAvailable = (key: string) => key === "brent_wti_spread"
    ? mappedFields.has("brent_close") && mappedFields.has("wti_close")
    : mappedFields.has(key as WorkbenchField);
  const toggleVariable = (key: string) => {
    const next = new Set(selectedVariables);
    if (next.has(key)) next.delete(key); else next.add(key);
    onChange({ ...config, selectedVariables: [...next] });
  };
  const setTarget = (target: "brent" | "wti") => {
    const nextVariables = new Set(selectedVariables);
    nextVariables.delete(`${target}_close`);
    const previousTarget = `${config.target}_close`;
    if (previousTarget !== `${target}_close` && variableAvailable(previousTarget)) nextVariables.add(previousTarget);
    onChange({ ...config, target, selectedVariables: [...nextVariables] });
  };

  return (
    <div className="workbench-page">
      <header className="workbench-heading">
        <div><h1>Thiết lập huấn luyện & kiểm tra</h1><p>Chọn giá mục tiêu, biến đầu vào và tỷ lệ thời gian; cả ba mô hình luôn chạy trực tiếp.</p></div>
      </header>

      <WorkflowProgress state={workflowState} />

      <div className="run-summary-strip">
        <span><Database size={18} />Dữ liệu <strong>{preview.quality.validRows || preview.rowCount} phiên hợp lệ</strong></span>
        <span><CalendarDays size={18} />Cutoff <strong>{preview.dateRange.to ?? "—"}</strong></span>
        <span><Settings2 size={18} />Cấu hình <strong>CFG-{preview.datasetId.slice(0, 8).toUpperCase()}</strong></span>
      </div>

      <div className="model-config-grid">
        <section className="workbench-panel config-form-panel">
          <h2>Thiết lập dự báo</h2>
          <div className="config-form-row"><span>Biến mục tiêu</span><div className="choice-group two"><button disabled={!mappedFields.has("brent_close")} className={config.target === "brent" ? "selected" : ""} onClick={() => setTarget("brent")}>Giá Brent</button><button disabled={!mappedFields.has("wti_close")} className={config.target === "wti" ? "selected" : ""} onClick={() => setTarget("wti")}>Giá WTI</button></div></div>
          <div className="config-form-row"><span>Số phiên dự báo</span><div className="choice-group three">{([1, 3, 5] as const).map((value) => <button key={value} className={config.horizon === value ? "selected" : ""} onClick={() => onChange({ ...config, horizon: value })}>{value}</button>)}</div></div>
          <div className="config-form-row"><label htmlFor="signal-threshold">Ngưỡng tín hiệu</label><div className="threshold-field"><input id="signal-threshold" type="number" min="0.5" max="0.8" step="0.01" value={config.signalThreshold} onChange={(event) => onChange({ ...config, signalThreshold: Math.min(0.8, Math.max(0.5, Number(event.target.value))) })} /><span>xác suất tăng</span></div></div>
          <div className="config-form-row"><span>Bộ mô hình</span><div className="fixed-model-set"><strong>Logistic Regression · XGBoost · LightGBM</strong><small>Backend chạy đủ cả ba và xếp hạng bằng metric; Gemini chỉ đọc kết quả và đề xuất, không sửa phép tính.</small></div></div>

          <div className="config-form-row holdout-config-row">
            <span>Chia dữ liệu theo thời gian</span>
            <div className="threshold-field">
              <label htmlFor="train-ratio">Tập train (%)</label>
              <input id="train-ratio" type="text" inputMode="decimal" {...split.trainField} />
              <label htmlFor="validation-ratio">Tập xác thực (%)</label>
              <input id="validation-ratio" type="text" inputMode="decimal" {...split.validationField} />
              <span id="split-help"><strong>{split.preview?.train ?? "—"}% train</strong> / <strong>{split.preview?.validation ?? "—"}% xác thực</strong> / <strong>{split.preview?.test ?? "—"}% kiểm tra</strong> — cắt theo đúng trình tự thời gian trước khi chuẩn hóa; tập kiểm tra là phần còn lại và không tham gia fit lẫn chọn mô hình.</span>
              {split.error && <small className="field-error" role="alert">{split.error}</small>}
            </div>
          </div>

          <div className="feature-section">
            <div className="variable-section-heading"><div><h2>Nhân tố liên thị trường</h2><p>Chỉ các cột đã ánh xạ trong tệp mới chọn được. Nhóm động học giá, xu hướng và biến động luôn được tính đầy đủ.</p></div><strong>{selectedVariables.size} nhân tố</strong></div>
            <div className="variable-choice-grid">
              {VARIABLE_ROWS.map((row) => {
                const available = variableAvailable(row.key);
                const isTarget = row.key === `${config.target}_close`;
                const disabled = !available || isTarget;
                const checked = !disabled && selectedVariables.has(row.key);
                return <label className={`variable-choice${checked ? " selected" : ""}${disabled ? " disabled" : ""}`} key={row.key}><input type="checkbox" checked={checked} disabled={disabled} onChange={() => toggleVariable(row.key)} /><span><strong>{row.label}</strong><small>{isTarget ? "Đang là biến mục tiêu" : available ? row.detail : "Chưa có cột dữ liệu"}</small></span></label>;
              })}
            </div>
            <div className="fixed-feature-note"><strong>Đặc trưng cố định từ giá mục tiêu</strong><span>ret và ret_lag 1/2/3/5/10/15/20 · p_over_ma5, p_over_ma20, ma5_over_ma20 · mom5/20/60 · vol5/20/60 · rsi14, macd, macd_hist</span></div>
          </div>
        </section>

        <aside className="workbench-panel selection-panel">
          <h2>Quy tắc lựa chọn</h2>
          <ol className="ranking-list"><li><span>1</span><strong>Directional Accuracy</strong><em>Chính</em></li><li><span>2</span><strong>F1-score</strong></li><li><span>3</span><strong>AUC-ROC</strong></li><li><span>4</span><strong>Accuracy</strong></li></ol>
          <div className="preserve-note"><Info size={19} /><p>Walk-forward dùng khoảng cách loại trừ bằng horizon. Holdout cuối chuỗi cũng loại các dòng sát ranh giới để nhãn train không nhìn sang vùng test.</p></div>
          <h2>Ba mô hình sẽ chạy</h2>
          <div className="model-list"><div><BarChart3 size={19} />Logistic Regression</div><div><Bot size={19} />XGBoost</div><div><Leaf size={19} />LightGBM</div></div>
        </aside>
      </div>

      {error && <div className="workbench-error config-error" role="alert">{error}</div>}

      {run && (
        <section className="run-results" aria-labelledby="run-results-title">
          <div className="run-results-heading"><div><CheckCircle2 size={22} /><div><h2 id="run-results-title">Huấn luyện hoàn tất</h2><ComparisonNotes run={run} /></div></div></div>
          <div className="result-tables-grid">
            <div className="workbench-panel"><h3>Hiệu suất trên tập xác thực</h3><p className="panel-note">Đây là điểm dùng để tinh chỉnh siêu tham số và ngưỡng cắt. Ba mô hình không được xếp hạng với nhau.</p><TableFrame label="Hiệu suất ba mô hình trên tập xác thực"><table><thead><tr><th>Mô hình</th><th>Directional Accuracy</th><th>F1</th><th>AUC</th><th>Accuracy</th></tr></thead><tbody>{run.metrics.map((metric) => <tr key={metric.modelName}><td>{classifierLabel(metric.modelName)}</td><td>{formatMetricPercent(metric.directionalAccuracy)}</td><td>{formatMetricPercent(metric.f1)}</td><td>{formatMetricPercent(metric.auc)}</td><td>{formatMetricPercent(metric.accuracy)}</td></tr>)}</tbody></table></TableFrame></div>
          </div>
          {run.warnings.length > 0 && <div className="result-warning">{run.warnings.join(" · ")}</div>}
          <div className="export-row"><span>Run ID: <code>{run.runId}</code> · Cutoff: {run.dataCutoffTime}</span><div><a href={workbenchExportUrl(run.runId, "csv")} className="secondary-button"><Download size={15} />CSV</a><a href={workbenchExportUrl(run.runId, "json")} className="secondary-button"><Download size={15} />JSON</a><a href={workbenchExportUrl(run.runId, "html")} className="secondary-button" target="_blank" rel="noreferrer"><Download size={15} />HTML/PDF</a></div></div>
        </section>
      )}

      {run && <FeatureAudit run={run} />}

      {run?.holdout && <section className="workbench-panel holdout-panel" aria-labelledby="holdout-results-title"><div className="holdout-heading"><div><h3 id="holdout-results-title">Kết quả trên tập kiểm tra</h3><p>Chia theo thời gian: train {Math.round(run.holdout.trainRatio * 100)}% ({run.holdout.trainOnlyRows} dòng) · xác thực {Math.round(run.holdout.validationRatio * 100)}% ({run.holdout.validationRows} dòng) · kiểm tra {Math.round(run.holdout.testRatio * 100)}% ({run.holdout.testRows} dòng). Mô hình được fit lại trên train + xác thực rồi chấm trên tập kiểm tra.</p></div>{(() => { const selected = run.holdout.metrics.find((metric) => metric.modelName === run.displayModel) ?? run.holdout.metrics[0]; const score = selected?.directionalAccuracy ?? selected?.accuracy; return score != null ? <strong className={score >= 0.9 ? "holdout-pass" : "holdout-warn"}>{score >= 0.9 ? "Đạt >90% hướng" : "Chưa đạt 90%"} · {formatMetricPercent(score)}</strong> : null; })()}</div><TableFrame label="Kết quả ba mô hình trên tập kiểm tra"><table><thead><tr><th>Mô hình</th><th>Directional accuracy test</th><th>F1</th><th>Accuracy</th><th>Dòng test</th></tr></thead><tbody>{run.holdout.metrics.map((metric) => <tr key={`holdout-${metric.modelName}`}><td>{classifierLabel(metric.modelName)}</td><td>{formatMetricPercent(metric.directionalAccuracy)}</td><td>{formatMetricPercent(metric.f1)}</td><td>{formatMetricPercent(metric.accuracy)}</td><td>{metric.observations}</td></tr>)}</tbody></table></TableFrame><p className="holdout-note">Điểm trên là độ chính xác phân loại tăng / không tăng, không phải sai số giá USD. Tập kiểm tra không tham gia fit lẫn tinh chỉnh. Ba mô hình được liệt kê song song và không xếp hạng: chênh lệch giữa chúng nằm trong khoảng nhiễu của cỡ mẫu kiểm tra.</p></section>}

      <footer className="workbench-commandbar">
        <p><Info size={17} />Mỗi lần chạy tạo một cấu hình có thể tái lập.</p>
        <div><button className="secondary-button" type="button" onClick={onReset}><RotateCcw size={17} />Khôi phục mặc định</button><button className="primary-button command-primary" type="button" disabled={busy} onClick={() => onTrain(split.commit())}>{busy ? <LoaderCircle className="spin" size={17} /> : <Play size={17} />}{busy ? "Đang chạy 3 mô hình..." : "Chạy cả 3 mô hình"}</button></div>
      </footer>
    </div>
  );
}
