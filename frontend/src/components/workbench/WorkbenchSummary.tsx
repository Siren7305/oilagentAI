import { Bot, CheckCircle2, ChevronLeft, ChevronRight, Database, Info, LoaderCircle, Rocket, ShieldCheck, TrendingDown, TrendingUp } from "lucide-react";
import { lazy, Suspense, useState } from "react";
import type { ReactNode } from "react";
import type { WorkbenchPreview, WorkbenchRun } from "../../types/api";
import { classifierLabel } from "../../lib/classifiers";
import { formatMetricPercent } from "../../lib/format";
import type { AppView } from "../AppShell";
import { WorkflowProgress, type WorkflowProgressState } from "./WorkflowProgress";
import { ProfessionalReport } from "./ProfessionalReport";
import { RawDataAnalysis } from "./RawDataAnalysis";
import { FeatureAnalysisReport } from "./FeatureAnalysisReport";
import { HorizonAnalysis } from "./HorizonAnalysis";
import { BlockFrame, TableFrame } from "../TableFrame";
import { ComparisonNotes } from "./ComparisonNotes";

const ForecastChart = lazy(() => import("../ForecastChart"));

interface WorkbenchSummaryProps {
  view: Extract<AppView, "quality" | "training" | "forecast" | "assistant" | "logs">;
  preview: WorkbenchPreview | null;
  run: WorkbenchRun | null;
  onGoData: () => void;
  onGoConfig: () => void;
  workflowState: WorkflowProgressState;
  activationBusy: boolean;
  activationError: string | null;
  onActivate: (runId: string) => void;
}

export function WorkbenchSummary({ view, preview, run, onGoData, onGoConfig, workflowState, activationBusy, activationError, onActivate }: WorkbenchSummaryProps) {
  if (view === "quality") {
    if (!preview) return <Empty title="Chưa có dữ liệu để đánh giá" detail="Tải CSV hoặc XLSX để nhận báo cáo chất lượng trước khi huấn luyện." action="Nhập dữ liệu" onAction={onGoData} />;
    const items = [
      { label: "Dòng dữ liệu", value: preview.rowCount, ok: preview.rowCount >= 90 },
      { label: "Dòng hợp lệ", value: preview.quality.validRows, ok: preview.quality.validRows >= 90 },
      { label: "Ô thiếu", value: preview.quality.missingCells, ok: preview.quality.missingCells === 0 },
      { label: "Ngày trùng", value: preview.quality.duplicateDates, ok: preview.quality.duplicateDates === 0 },
      { label: "Ngày không hợp lệ", value: preview.quality.invalidDates, ok: preview.quality.invalidDates === 0 },
    ];
    return <div className="summary-page"><PageHeading title="Chất lượng dữ liệu" detail="Kiểm tra khả năng huấn luyện của bản dữ liệu làm việc hiện tại." /><WorkflowProgress state={workflowState} /><BlockFrame className="quality-score-grid" label={`Chất lượng dữ liệu đầu vào · ${preview.filename}`}>{items.map((item) => <article key={item.label}><span>{item.label}</span><strong>{new Intl.NumberFormat("vi-VN").format(item.value)}</strong><em className={item.ok ? "ok" : "warn"}>{item.ok ? <CheckCircle2 size={16} /> : <Info size={16} />}{item.ok ? "Đạt" : "Cần xem"}</em></article>)}</BlockFrame><section className="workbench-panel quality-detail"><h2>Kết luận kiểm tra</h2><div className="preserve-note"><ShieldCheck size={20} /><p>{preview.quality.validRows >= 90 ? "Dữ liệu đạt ngưỡng 90 phiên đầu vào để bắt đầu backtest. Sau khi tạo lag/chỉ báo, từng horizon vẫn phải còn tối thiểu 60 quan sát." : "Dữ liệu dưới 90 phiên hợp lệ nên backend sẽ không huấn luyện; hãy bổ sung lịch sử trước khi chạy."}</p></div>{preview.quality.warnings.length > 0 ? <ul>{preview.quality.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul> : <p>Không phát hiện cảnh báo cấu trúc nghiêm trọng.</p>}<button className="primary-button" onClick={onGoConfig}>Tiếp tục cấu hình mô hình</button></section></div>;
  }

  if (!run) return <Empty title="Chưa có lần chạy mô hình" detail="Hoàn tất cấu hình và huấn luyện để xem dự báo, hiệu suất và nhật ký." action="Cấu hình mô hình" onAction={onGoConfig} />;

  if (view === "assistant") {
    return <div className="summary-page"><PageHeading title="Giải thích kết quả" detail="Đọc lại kết quả do ba mô hình tính; không gọi Gemini để phân tích hay chọn mô hình." /><section className="workbench-panel deterministic-agent"><div className="assistant-avatar"><Bot size={20} /></div><div><h2>Giải thích lần chạy {run.runId}</h2><ComparisonNotes run={run} /><p>Biểu đồ đang hiển thị <strong>{classifierLabel(run.displayModel)}</strong>, trên dữ liệu tới <strong>{run.dataCutoffTime}</strong>. Dự báo gồm {run.config.horizon} phiên.</p>{run.warnings.length > 0 && <p className="agent-warning">Cảnh báo dữ liệu: {run.warnings.join(" · ")}</p>}<small>Đây là phần diễn giải xác định từ dữ liệu đã lưu. Không có AI sinh nội dung tham gia huấn luyện, chấm metric hoặc tạo dự báo.</small></div></section></div>;
  }

  if (view === "logs") {
    return <ProfessionalReport run={run} workflowState={workflowState} activationBusy={activationBusy} activationError={activationError} onActivate={onActivate} />;
  }

  if (view === "training") {
    return <div className="summary-page"><PageHeading title="Huấn luyện & backtest" detail={`Cả ba mô hình chạy trên cùng biến, cùng cutoff; tập kiểm tra cuối chuỗi ${Math.round((run.config.testRatio ?? 0.15) * 100)}% không tham gia fit lẫn chọn mô hình.`} source={<RunSource run={run} />} /><WorkflowProgress state={workflowState} />{run.holdout && <BacktestEvidence key={run.runId} run={run} />}{run.rawAnalysis && <RawDataAnalysis analysis={run.rawAnalysis} />}{run.featureAnalysis && <FeatureAnalysisReport analysis={run.featureAnalysis} />}{run.diagnostics && <HorizonAnalysis run={run} />}<section className="workbench-panel training-report"><div className="run-results-heading"><div><CheckCircle2 size={22} /><div><h2>Đã chạy đủ ba mô hình</h2><ComparisonNotes run={run} /></div></div></div></section><PublishGate run={run} workflowState={workflowState} activationBusy={activationBusy} activationError={activationError} onActivate={onActivate} /></div>;
  }

  if (view === "forecast") {
    return <div className="summary-page"><PageHeading title="Dự báo giá 5 phiên" detail={`Giá, xác suất hướng và khoảng dự báo 80% do Logistic Regression, XGBoost và LightGBM tính từ cutoff ${run.dataCutoffTime}.`} /><section className="workbench-panel chart-panel"><div className="panel-header"><h2>Giá thực tế & dự báo 5 phiên trên biểu đồ</h2></div><Suspense fallback={<div className="chart-loading" role="status">Đang tải biểu đồ...</div>}><ForecastChart data={null} run={run} /></Suspense></section><ForecastCards run={run} /><p className="forecast-disclaimer">Giá dự báo được suy ra từ xác suất hướng và phân phối return chỉ trên tập train; không phải cam kết lợi nhuận hay khuyến nghị đầu tư.</p></div>;
  }

  return <div className="summary-page"><PageHeading title="Huấn luyện & backtest" detail={`So sánh ba mô hình trên cùng bộ biến, cùng cutoff và cùng cách chia dữ liệu theo thời gian.`} /><section className="workbench-panel training-report"><div className="run-results-heading"><div><CheckCircle2 size={22} /><div><h2>Hoàn tất</h2><ComparisonNotes run={run} /></div></div></div><div className="table-scroll"><table><thead><tr><th>Mô hình</th><th>Directional Accuracy</th><th>F1-score</th><th>AUC-ROC</th><th>Accuracy</th><th>Quan sát</th></tr></thead><tbody>{run.metrics.map((metric) => <tr key={metric.modelName}><td>{classifierLabel(metric.modelName)}</td><td>{formatMetricPercent(metric.directionalAccuracy)}</td><td>{formatMetricPercent(metric.f1)}</td><td>{formatMetricPercent(metric.auc)}</td><td>{formatMetricPercent(metric.accuracy)}</td><td>{metric.observations}</td></tr>)}</tbody></table></div></section></div>;
}

function BacktestEvidence({ run }: { run: WorkbenchRun }) {
  const holdout = run.holdout!;
  const [modelName, setModelName] = useState(run.displayModel);
  const [page, setPage] = useState(0);
  const pageSize = 50;
  const rows = holdout.comparisonRows;
  const pageCount = Math.max(1, Math.ceil(rows.length / pageSize));
  const visible = rows.slice(page * pageSize, (page + 1) * pageSize);
  const metric = holdout.metrics.find((item) => item.modelName === modelName);
  const score = metric?.directionalAccuracy ?? metric?.accuracy ?? null;
  const firstRow = rows.length ? page * pageSize + 1 : 0;
  const lastRow = Math.min(rows.length, (page + 1) * pageSize);

  return (
    <section className="workbench-panel holdout-panel detailed-backtest" aria-labelledby="summary-holdout-title">
      <div className="holdout-heading">
        <div>
          <h2 id="summary-holdout-title">Chia {Math.round(holdout.trainRatio * 100)}/{Math.round(holdout.validationRatio * 100)}/{Math.round(holdout.testRatio * 100)} theo thời gian</h2>
          <p>
            Tập train {holdout.trainOnlyFrom ?? "—"} → {holdout.trainOnlyTo ?? "—"}: {holdout.trainOnlyRows} dòng. Tập xác thực {holdout.validationFrom ?? "—"} → {holdout.validationTo ?? "—"}: {holdout.validationRows} dòng, dùng để chọn mô hình. Tập kiểm tra {holdout.testFrom ?? "—"} → {holdout.testTo ?? "—"}: {holdout.testRows} dòng, không tham gia fit lẫn chọn mô hình. Loại {holdout.purgedRows} dòng biên chống rò rỉ; báo cáo kiểm tra fit lại trên {holdout.trainRows} dòng train + xác thực.
          </p>
        </div>
        {score != null && <strong className={score >= 0.9 ? "holdout-pass" : "holdout-warn"}>{score >= 0.9 ? "Đạt >90% hướng" : "Kết quả thực tế"} · {formatMetricPercent(score)}</strong>}
      </div>

      <div className="split-rail" aria-label="Phân chia dữ liệu theo thời gian">
        <div style={{ width: `${holdout.trainRatio * 100}%` }}><strong>{Math.round(holdout.trainRatio * 100)}% TRAIN</strong><span>fit mô hình</span></div>
        <div style={{ width: `${holdout.validationRatio * 100}%` }}><strong>{Math.round(holdout.validationRatio * 100)}% XÁC THỰC</strong><span>chọn mô hình</span></div>
        <div style={{ width: `${holdout.testRatio * 100}%` }}><strong>{Math.round(holdout.testRatio * 100)}% KIỂM TRA</strong><span>chỉ đối chiếu</span></div>
      </div>

      <div className="backtest-toolbar">
        <label>Mô hình đang đối chiếu<select value={modelName} onChange={(event) => { setModelName(event.target.value); setPage(0); }}><option value="logistic_regression">Logistic Regression</option><option value="xgboost">XGBoost</option><option value="lightgbm">LightGBM</option></select></label>
        <div>{holdout.allTestRowsEvaluated ? <span className="evidence-complete"><CheckCircle2 size={15} />Đã tính đủ {holdout.evidenceRowCount}/{holdout.testRows} dòng test T+{holdout.comparisonHorizon}</span> : <span className="holdout-warn">Thiếu bằng chứng từng dòng</span>}</div>
      </div>

      <TableFrame
        className="table-scroll backtest-table-scroll"
        label={`Đối chiếu từng dòng tập kiểm tra — ${classifierLabel(modelName)} (dòng ${firstRow}–${lastRow})`}
      >
        <table className="backtest-table"><thead><tr><th>#</th><th>Ngày gốc</th><th>Ngày test</th><th>Giá gốc</th><th>Giá thực tế</th><th>Thay đổi</th><th>Hướng thực tế</th><th>Xác suất tăng</th><th>Mô hình dự báo</th><th>Đối chiếu</th></tr></thead><tbody>{visible.map((row) => {
          const prediction = row.models[modelName];
          return <tr key={`${row.rowNumber}-${modelName}`}><td>{row.rowNumber}</td><td>{row.originDate}</td><td>{row.targetDate}</td><td>{row.originPrice.toFixed(2)}</td><td>{row.actualPrice.toFixed(2)}</td><td className={row.actualChangePct >= 0 ? "positive-text" : "negative-text"}>{row.actualChangePct >= 0 ? "+" : ""}{row.actualChangePct.toFixed(2)}%</td><td>{row.actualDirection === "up" ? "Tăng" : "Giảm"}</td><td>{prediction ? formatMetricPercent(prediction.probabilityUp) : "—"}</td><td>{prediction ? (prediction.predictedDirection === "up" ? "Tăng" : "Giảm") : "—"}</td><td><span className={prediction?.correct ? "evidence-result correct" : "evidence-result incorrect"}>{prediction?.correct ? "Khớp" : "Sai"}</span></td></tr>;
        })}</tbody></table>
      </TableFrame>

      <div className="backtest-pagination"><span>Hiển thị {firstRow}–{lastRow} / {rows.length} dòng test</span><div><button type="button" className="icon-button" aria-label="Trang trước" disabled={page === 0} onClick={() => setPage((value) => Math.max(0, value - 1))}><ChevronLeft size={17} /></button><strong>{page + 1}/{pageCount}</strong><button type="button" className="icon-button" aria-label="Trang sau" disabled={page + 1 >= pageCount} onClick={() => setPage((value) => Math.min(pageCount - 1, value + 1))}><ChevronRight size={17} /></button></div></div>
      <p className="holdout-note">“Khớp” nghĩa là hướng dự báo của classifier trùng với hướng giá thực tế từ ngày gốc đến ngày test. Đây không phải độ khớp giá tuyệt đối theo USD.</p>
    </section>
  );
}

function PublishGate({ run, workflowState, activationBusy, activationError, onActivate }: {
  run: WorkbenchRun;
  workflowState: WorkflowProgressState;
  activationBusy: boolean;
  activationError: string | null;
  onActivate: (runId: string) => void;
}) {
  if (workflowState.active) {
    return <div className="publish-complete" role="status"><CheckCircle2 size={18} />Run này đang được dùng trên Tổng quan.</div>;
  }
  return (
    <section className="workbench-panel publish-confirmation" aria-labelledby="training-publish-title">
      <div><Rocket size={22} aria-hidden="true" /><div><h2 id="training-publish-title">Bước 4 · Xác nhận / publish</h2><p>Kiểm tra metric và bằng chứng 80/20 phía trên trước khi đặt run này làm kết quả vận hành.</p></div></div>
      <button className="primary-button" type="button" disabled={activationBusy} onClick={() => onActivate(run.runId)}>{activationBusy ? <LoaderCircle className="spin" size={17} /> : <Rocket size={17} />}{activationBusy ? "Đang publish..." : "Xác nhận & đưa lên Tổng quan"}</button>
      {activationError && <p className="assistant-error" role="alert">{activationError}</p>}
    </section>
  );
}

function ForecastCards({ run }: { run: WorkbenchRun }) {
  const models = ["logistic_regression", "xgboost", "lightgbm"];
  return (
    <BlockFrame className="forecast-page-grid" label={`Dự báo giá ${run.forecasts.length} phiên của ba mô hình · cutoff ${run.dataCutoffTime}`}>
      {run.forecasts.map((item) => (
        <article key={item.horizon}>
          <span>T+{item.horizon}<small>{item.forecastDate}</small></span>
          <div className="forecast-three-models">
            {models.map((name) => {
              const probability = item.modelPrices[name]?.probabilityUp ?? item.modelProbabilities[name];
              const direction = (probability ?? 0) >= run.config.signalThreshold ? "up" : "down";
              const projection = item.modelPrices[name];
              return (
                <div key={name}>
                  <b>{classifierLabel(name)}</b>
                  <strong className={direction}>{direction === "up" ? <TrendingUp size={16} /> : <TrendingDown size={16} />}{projection?.predictedPrice == null ? "Chưa có giá" : `${projection.predictedPrice.toFixed(2)} USD`}</strong>
                  <em>{probability == null ? "—" : formatMetricPercent(probability)} xác suất tăng</em>
                  {projection?.lower80 != null && projection.upper80 != null && <small>80%: {projection.lower80.toFixed(2)} – {projection.upper80.toFixed(2)}</small>}
                </div>
              );
            })}
          </div>
        </article>
      ))}
    </BlockFrame>
  );
}

function PageHeading({ title, detail, source }: { title: string; detail: string; source?: ReactNode }) {
  return <header className="workbench-heading"><div><h1>{title}</h1><p>{detail}</p>{source}</div></header>;
}

/**
 * Tệp đã sinh ra các con số của run đang xem.
 *
 * Một run cũ có thể được nạp lại từ bản đã publish, nên phải nói rõ nguồn dữ
 * liệu ngay đầu trang: nếu không, số liệu của tệp cũ trông y như tệp vừa tải.
 */
function RunSource({ run }: { run: WorkbenchRun }) {
  return (
    <p className="run-source">
      <Database size={14} aria-hidden="true" />
      Số liệu dưới đây tính từ <strong>{run.filename}</strong>
      <span>dataset <code>{run.datasetId.slice(0, 8).toUpperCase()}</code></span>
      <span>dữ liệu tới {run.dataCutoffTime}</span>
    </p>
  );
}

function Empty({ title, detail, action, onAction }: { title: string; detail: string; action: string; onAction: () => void }) {
  return <div className="workbench-page"><div className="workbench-empty"><Database size={38} /><h1>{title}</h1><p>{detail}</p><button className="primary-button" onClick={onAction}>{action}</button></div></div>;
}
