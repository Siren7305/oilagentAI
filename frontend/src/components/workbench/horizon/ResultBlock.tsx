import { classifierLabel } from "../../../lib/classifiers";
import { formatMetricNumber, formatMetricPercent } from "../../../lib/format";
import type { WorkbenchDiagnosticModel, WorkbenchThreshold } from "../../../types/api";
import { BlockFrame } from "../../TableFrame";

export function ConfusionMatrix({ model }: { model: WorkbenchDiagnosticModel }) {
  const matrix = model.confusionMatrix;
  if (!matrix) return <p>Chưa đủ hai lớp để dựng ma trận nhầm lẫn.</p>;
  return (
    <div className="confusion-grid" aria-label={`Ma trận nhầm lẫn ${classifierLabel(model.modelName)}`}>
      <span />
      <span className="axis-label">Dự đoán 0</span>
      <span className="axis-label">Dự đoán 1</span>
      <span className="axis-label">Thực tế 0</span>
      <b className="cm-correct">{matrix.tn}</b>
      <b>{matrix.fp}</b>
      <span className="axis-label">Thực tế 1</span>
      <b>{matrix.fn}</b>
      <b className="cm-correct">{matrix.tp}</b>
    </div>
  );
}

export function ResultBlock({ model, threshold, label }: { model: WorkbenchDiagnosticModel; threshold: WorkbenchThreshold | null; label: string }) {
  const report = model.classificationReport;
  return (
    <BlockFrame label={label}>
      <div className="result-block">
        <header>
          <strong>KẾT QUẢ MÔ HÌNH {classifierLabel(model.modelName).toUpperCase()}</strong>
          <span>
            Tập kiểm tra · Threshold = {threshold ? formatMetricNumber(threshold.threshold) : "—"}
            {threshold?.searched ? " (tối ưu Balanced Accuracy trên tập xác thực)" : " (ngưỡng mặc định)"}
          </span>
        </header>
        <div className="result-block-body">
          <div>
            <h6>Confusion Matrix</h6>
            <ConfusionMatrix model={model} />
            <p className="result-accuracy">Accuracy: {formatMetricPercent(model.accuracy, 2)}</p>
          </div>
          <div>
            <h6>Classification Report</h6>
            {report ? (
              <div className="report-table-wrap">
                <table className="report-table">
                  <thead><tr><th></th><th>precision</th><th>recall</th><th>f1-score</th><th>support</th></tr></thead>
                  <tbody>
                    {report.classes.map((row) => (
                      <tr key={row.label}>
                        <td>{row.name}</td>
                        <td>{formatMetricNumber(row.precision)}</td>
                        <td>{formatMetricNumber(row.recall)}</td>
                        <td>{formatMetricNumber(row.f1Score)}</td>
                        <td>{row.support}</td>
                      </tr>
                    ))}
                    <tr className="report-divider"><td>macro avg</td><td>{formatMetricNumber(report.macroAvg.precision)}</td><td>{formatMetricNumber(report.macroAvg.recall)}</td><td>{formatMetricNumber(report.macroAvg.f1Score)}</td><td>{report.macroAvg.support}</td></tr>
                    <tr><td>weighted avg</td><td>{formatMetricNumber(report.weightedAvg.precision)}</td><td>{formatMetricNumber(report.weightedAvg.recall)}</td><td>{formatMetricNumber(report.weightedAvg.f1Score)}</td><td>{report.weightedAvg.support}</td></tr>
                  </tbody>
                </table>
              </div>
            ) : <p>Chưa có báo cáo phân loại.</p>}
            <dl className="result-scores">
              <div><dt>ROC AUC</dt><dd>{formatMetricNumber(model.auc)}</dd></div>
              <div><dt>Kappa</dt><dd>{formatMetricNumber(model.kappa)}</dd></div>
              <div><dt>Balanced Accuracy</dt><dd>{formatMetricNumber(model.balancedAccuracy)}</dd></div>
            </dl>
          </div>
        </div>
      </div>
    </BlockFrame>
  );
}
