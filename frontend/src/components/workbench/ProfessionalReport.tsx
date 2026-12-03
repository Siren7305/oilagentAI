import { CheckCircle2, Download, ExternalLink, FileOutput, LoaderCircle, Rocket, ShieldCheck } from "lucide-react";
import { workbenchExportUrl } from "../../lib/api";
import type { WorkbenchRun } from "../../types/api";
import { BlockFrame } from "../TableFrame";
import { FeatureManifestPanel } from "./FeatureManifestPanel";
import { WorkflowProgress, type WorkflowProgressState } from "./WorkflowProgress";

function modelLabel(value: string) {
  return ({ logistic_regression: "Logistic Regression", xgboost: "XGBoost", lightgbm: "LightGBM" } as Record<string, string>)[value] ?? value;
}

export function ProfessionalReport({
  run,
  workflowState,
  activationBusy,
  activationError,
  onActivate,
}: {
  run: WorkbenchRun;
  workflowState: WorkflowProgressState;
  activationBusy: boolean;
  activationError: string | null;
  onActivate: (runId: string) => void;
}) {
  const split = run.holdout;
  return (
    <div className="summary-page professional-report-page">
      <header className="workbench-heading report-heading">
        <div><h1>Báo cáo & xuất</h1><p>Hồ sơ tái lập đầy đủ của dữ liệu, biến, backtest, dự báo và quyết định publish.</p></div>
        <span className={`report-state ${workflowState.active ? "active" : "awaiting"}`}>{workflowState.active ? <CheckCircle2 size={16} /> : <ShieldCheck size={16} />}{workflowState.active ? "Đang vận hành" : "Chờ xác nhận"}</span>
      </header>
      <WorkflowProgress state={workflowState} />

      <section className="workbench-panel report-executive-summary" aria-labelledby="executive-summary-title">
        <div>
          <span className="report-document-icon"><FileOutput size={24} aria-hidden="true" /></span>
          <div><h2 id="executive-summary-title">Tóm tắt điều hành</h2><p>Ba mô hình được huấn luyện trên cùng dữ liệu và cutoff, được báo cáo song song và không xếp hạng với nhau.</p></div>
        </div>
        <div className="report-actions">
          <a className="primary-button" href={workbenchExportUrl(run.runId, "html")} target="_blank" rel="noreferrer"><ExternalLink size={16} />Mở báo cáo / Lưu PDF</a>
          <a className="secondary-button" href={workbenchExportUrl(run.runId, "csv")}><Download size={15} />CSV</a>
          <a className="secondary-button" href={workbenchExportUrl(run.runId, "json")}><Download size={15} />JSON</a>
        </div>
      </section>

      <section className="workbench-panel report-audit" aria-labelledby="report-audit-title">
        <h2 id="report-audit-title">Dấu vết kiểm toán</h2>
        <BlockFrame label={`Dấu vết kiểm toán run ${run.runId}`}>
          <dl>
            <div><dt>Run ID</dt><dd><code>{run.runId}</code></dd></div>
            <div><dt>Dataset</dt><dd>{run.filename}<small><code>{run.datasetId}</code></small></dd></div>
            <div><dt>Mục tiêu / cutoff</dt><dd>{run.config.target.toUpperCase()} · {run.dataCutoffTime}</dd></div>
            <div><dt>Mô hình đang hiển thị</dt><dd>{modelLabel(run.displayModel)}</dd></div>
            <div><dt>Phân chia theo thời gian</dt><dd>{split ? `${Math.round(split.trainRatio * 100)}% train / ${Math.round(split.validationRatio * 100)}% xác thực / ${Math.round(split.testRatio * 100)}% kiểm tra` : "Chưa có kết quả chia tập"}</dd></div>
            <div><dt>Chống leakage</dt><dd>{split ? `${split.purgedRows} dòng biên đã purge` : "—"}</dd></div>
            <div><dt>Bằng chứng test</dt><dd>{split ? `${split.evidenceRowCount}/${split.testRows} dòng T+${split.comparisonHorizon}` : "—"}</dd></div>
            <div><dt>Trạng thái</dt><dd>{workflowState.active ? "Đã publish lên Tổng quan" : run.status}</dd></div>
          </dl>
        </BlockFrame>
      </section>

      <FeatureManifestPanel run={run} />

      {!workflowState.active && (
        <section className="workbench-panel publish-confirmation" aria-labelledby="publish-confirmation-title">
          <div><Rocket size={22} aria-hidden="true" /><div><h2 id="publish-confirmation-title">Xác nhận đưa run vào vận hành</h2><p>Thao tác này đặt run làm nguồn chính thức cho Tổng quan. Dataset, cutoff và cấu hình đã lưu sẽ được giữ nguyên.</p></div></div>
          <button className="primary-button" type="button" disabled={activationBusy} onClick={() => onActivate(run.runId)}>{activationBusy ? <LoaderCircle className="spin" size={17} /> : <Rocket size={17} />}{activationBusy ? "Đang publish..." : "Xác nhận & đưa lên Tổng quan"}</button>
        </section>
      )}
      {activationError && <div className="workbench-error" role="alert">{activationError}</div>}

      <p className="report-disclaimer">Báo cáo phục vụ đánh giá mô hình và truy vết vận hành; không phải khuyến nghị đầu tư hay cam kết lợi nhuận.</p>
    </div>
  );
}

