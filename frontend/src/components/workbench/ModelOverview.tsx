import { ArrowRight, CheckCircle2, Database, ShieldCheck, TrendingDown, TrendingUp } from "lucide-react";
import type { WorkbenchRun } from "../../types/api";
import { CLASSIFIERS, CLASSIFIER_LABELS, type ClassifierName } from "../../lib/classifiers";
import { formatMetricPercent } from "../../lib/format";
import { TableFrame } from "../TableFrame";

function price(value: number) {
  return new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value);
}

export function ModelOverview({ run, activeModel, onConfigure }: { run: WorkbenchRun | null; activeModel?: ClassifierName; onConfigure: () => void }) {
  if (!run) {
    return (
      <section className="workbench-panel overview-model-empty" aria-labelledby="model-overview-title">
        <Database size={30} aria-hidden="true" />
        <div>
          <h2 id="model-overview-title">Chưa có run của ba mô hình</h2>
          <p>Tải dữ liệu, chọn biến rồi chạy Logistic Regression, XGBoost và LightGBM để đồng bộ Tổng quan.</p>
        </div>
        <button type="button" className="primary-button" onClick={onConfigure}>Thiết lập mô hình</button>
      </section>
    );
  }

  const firstForecast = run.forecasts.find((forecast) => forecast.horizon === 1) ?? run.forecasts[0];
  const comparisonRows = run.holdout?.comparisonRows ?? [];
  const recentEvidence = comparisonRows.slice(-8).reverse();

  return (
    <section className="model-overview" aria-labelledby="model-overview-title">
      <header className="active-run-banner">
        <div>
          <span className="eyebrow">RUN ĐANG DÙNG CHUNG</span>
          <h2 id="model-overview-title">Ba mô hình tính trực tiếp trên cùng một bộ dữ liệu</h2>
          <p>
            {run.filename} · mục tiêu {run.config.target.toUpperCase()} · cutoff {run.dataCutoffTime} · {run.featureColumns.length} đặc trưng · Run <code>{run.runId.slice(0, 8)}</code>
          </p>
        </div>
        <div className="run-integrity"><ShieldCheck size={18} />AI Agent chỉ đọc, so sánh và đề xuất; ba mô hình vẫn tự tính kết quả</div>
      </header>

      <div className="three-model-grid">
        {CLASSIFIERS.map((modelName) => {
          const metric = run.holdout?.metrics.find((item) => item.modelName === modelName)
            ?? run.metrics.find((item) => item.modelName === modelName);
          const probability = firstForecast?.modelProbabilities[modelName];
          const direction = probability != null && probability >= run.config.signalThreshold ? "up" : "down";
          const Icon = direction === "up" ? TrendingUp : TrendingDown;
          return (
            <article className="model-score-card" key={modelName}>
              <div className="model-card-heading">
                <span>{CLASSIFIER_LABELS[modelName]}</span>
              </div>
              <div className={`model-direction ${direction}`}><Icon size={20} />T+1 {direction === "up" ? "Tăng" : "Không tăng"}</div>
              <strong>{formatMetricPercent(probability)} <small>xác suất tăng</small></strong>
              <dl>
                <div><dt>Đúng hướng test</dt><dd>{formatMetricPercent(metric?.directionalAccuracy)}</dd></div>
                <div><dt>F1-score</dt><dd>{formatMetricPercent(metric?.f1)}</dd></div>
              </dl>
            </article>
          );
        })}
      </div>

      <div className="overview-evidence-grid">
        <section className="workbench-panel model-matrix-panel" aria-labelledby="five-session-matrix-title">
          <div className="section-heading-inline">
            <div><h3 id="five-session-matrix-title">Ma trận dự báo 5 phiên</h3><p>Mỗi ô là xác suất tăng do chính mô hình tính.</p></div>
          </div>
          <TableFrame className="model-matrix-scroll" label="Ma trận dự báo 5 phiên của ba mô hình">
            <table className="model-forecast-matrix">
              <thead><tr><th>Mô hình</th>{run.forecasts.map((item) => <th key={item.horizon}>T+{item.horizon}<small>{item.forecastDate}</small></th>)}</tr></thead>
              <tbody>{CLASSIFIERS.map((modelName) => <tr key={modelName}><th>{CLASSIFIER_LABELS[modelName]}</th>{run.forecasts.map((item) => {
                const probability = item.modelProbabilities[modelName];
                const direction = probability >= run.config.signalThreshold ? "up" : "down";
                return <td key={`${modelName}-${item.horizon}`}><span className={`matrix-signal ${direction}`}>{direction === "up" ? "Tăng" : "Không tăng"}</span><strong>{formatMetricPercent(probability)}</strong></td>;
              })}</tr>)}</tbody>
            </table>
          </TableFrame>
        </section>

        <section className="workbench-panel overview-holdout-panel" aria-labelledby="overview-holdout-title">
          <div className="section-heading-inline">
            <div><h3 id="overview-holdout-title">Bằng chứng {Math.round((run.holdout?.trainRatio ?? .7) * 100)}/{Math.round((run.holdout?.validationRatio ?? .15) * 100)}/{Math.round((run.holdout?.testRatio ?? .15) * 100)}</h3><p>Tập kiểm tra được giữ ngoài cả bước fit lẫn bước chọn mô hình.</p></div>
            {run.holdout?.allTestRowsEvaluated && <span className="evidence-complete"><CheckCircle2 size={15} />Đủ {run.holdout.evidenceRowCount} dòng</span>}
          </div>
          <div className="holdout-mini-table" role="table" aria-label="Các dòng test gần nhất">
            {recentEvidence.map((row) => {
              const prediction = row.models[activeModel ?? run.displayModel];
              return <div role="row" key={`${row.targetDate}-${row.rowNumber}`}><span>{row.targetDate}</span><strong>{price(row.actualPrice)}</strong><em className={prediction?.correct ? "correct" : "incorrect"}>{prediction?.correct ? "Khớp" : "Sai"}</em></div>;
            })}
          </div>
          <button type="button" className="text-button" onClick={onConfigure}>Mở cấu hình và backtest <ArrowRight size={15} /></button>
        </section>
      </div>
    </section>
  );
}
