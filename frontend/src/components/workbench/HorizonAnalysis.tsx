import { BarChart, LineChart } from "echarts/charts";
import { GridComponent, LegendComponent, TitleComponent, TooltipComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useState } from "react";
import { CLASSIFIERS, classifierLabel } from "../../lib/classifiers";
import { formatMetricNumber, formatMetricPercent } from "../../lib/format";
import { CollapsibleSection, CollapsibleSubsection } from "./CollapsibleSection";
import { ImportanceChart } from "./horizon/ImportanceChart";
import { ResultBlock } from "./horizon/ResultBlock";
import { RocComparison } from "./horizon/RocComparison";
import { TuningChart } from "./horizon/TuningChart";
import { TableFrame } from "../TableFrame";
import type { WorkbenchDiagnosticModel, WorkbenchRun } from "../../types/api";

echarts.use([BarChart, LineChart, GridComponent, LegendComponent, TitleComponent, TooltipComponent, CanvasRenderer]);

/** Quy ước báo cáo: dưới 0,001 ghi là chặn trên chứ không ghi 0. */
function pValue(value: number | null) {
  if (value == null) return "—";
  return value < 0.001 ? "< 0,001" : formatMetricNumber(value);
}

const SUBSECTION_NUMBERS = ["c.2", "c.3", "c.4"];

export function HorizonAnalysis({ run }: { run: WorkbenchRun }) {
  const horizons = run.diagnostics?.horizons ?? [];
  const [selected, setSelected] = useState(horizons[0]?.horizon ?? 1);
  const horizon = horizons.find((item) => item.horizon === selected) ?? horizons[0];
  if (!horizon) return null;
  const byModel = new Map(horizon.models.map((item) => [item.modelName, item]));
  const ordered = CLASSIFIERS.map((name) => byModel.get(name)).filter((item): item is WorkbenchDiagnosticModel => Boolean(item));
  const balance = Object.fromEntries(horizon.classBalance.map((item) => [item.label, item.value]));

  return (
    <CollapsibleSection
      title="c. Kết quả mô hình theo từng phiên dự báo"
      detail="Hiệu suất, hồi quy logistic, tinh chỉnh tham số và mức đóng góp biến"
      badge={`T+${selected}`}
    >
      <div className="horizon-picker" role="group" aria-label="Chọn phiên dự báo">
        <span>Phiên dự báo:</span>
        {horizons.map((item) => (
          <button
            key={item.horizon}
            type="button"
            className={item.horizon === selected ? "selected" : ""}
            aria-pressed={item.horizon === selected}
            onClick={() => setSelected(item.horizon)}
          >
            T+{item.horizon}
          </button>
        ))}
      </div>

      <CollapsibleSubsection title={`c.1. Hiệu suất mô hình tại T+${selected}`}>
      <TableFrame label={`c.1. Hiệu suất mô hình tại T+${selected}`}>
        <table>
          <thead>
            <tr>
              <th>Mô hình</th><th>Directional Accuracy</th><th>F1-score</th><th>AUC-ROC</th><th>Accuracy</th>
              <th>Precision</th><th>Recall</th><th>Balanced Accuracy</th><th>Specificity</th>
            </tr>
          </thead>
          <tbody>
            {ordered.map((model) => (
              <tr key={model.modelName}>
                <td>{classifierLabel(model.modelName)}</td>
                <td>{formatMetricPercent(model.directionalAccuracy, 2)}</td>
                <td>{formatMetricPercent(model.f1, 2)}</td>
                <td>{formatMetricNumber(model.auc)}</td>
                <td>{formatMetricPercent(model.accuracy, 2)}</td>
                <td>{formatMetricPercent(model.precision, 2)}</td>
                <td>{formatMetricPercent(model.recall, 2)}</td>
                <td>{formatMetricPercent(model.balancedAccuracy, 2)}</td>
                <td>{formatMetricPercent(model.specificity, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableFrame>
      <p className="holdout-note">Chấm trên tập kiểm tra, là phần dữ liệu không tham gia fit lẫn chọn mô hình.</p>
      </CollapsibleSubsection>

      <CollapsibleSubsection title="c.1.2. Thống kê biến mục tiêu và cân bằng lớp">
      <TableFrame label={`c.1.2. Thống kê biến mục tiêu và cân bằng lớp tại T+${selected}`}>
        <table>
          <thead><tr><th>Biến</th><th>0 (không tăng)</th><th>1 (tăng)</th><th>Tổng</th><th>Tỷ lệ lớp 1</th></tr></thead>
          <tbody>
            <tr>
              <td><code>{horizon.targetName}</code></td>
              <td>{balance.down ?? 0}</td>
              <td>{balance.up ?? 0}</td>
              <td>{horizon.rows}</td>
              <td>{horizon.rows > 0 ? formatMetricPercent((balance.up ?? 0) / horizon.rows, 2) : "—"}</td>
            </tr>
          </tbody>
        </table>
      </TableFrame>
      </CollapsibleSubsection>

      {ordered.map((model, index) => {
        const tuning = horizon.tuning[model.modelName];
        const section = SUBSECTION_NUMBERS[index] ?? SUBSECTION_NUMBERS.at(-1);
        return (
          <CollapsibleSubsection
            key={model.modelName}
            title={`${section}. ${classifierLabel(model.modelName)}`}
            note={model.modelName === run.displayModel ? "đang hiển thị" : undefined}
          >

            {model.coefficients.length > 0 && (
              <>
                <h5>Kết quả hồi quy logistic</h5>
                <TableFrame label={`${classifierLabel(model.modelName)} — Kết quả hồi quy logistic tại T+${selected}`}>
                  <table>
                    <thead><tr><th>Biến</th><th>Hệ số</th><th>S.E</th><th>z</th><th>P_value</th><th>Odds Ratio</th></tr></thead>
                    <tbody>
                      {model.coefficients.map((row) => (
                        <tr key={row.feature} className={(row.pValue ?? 1) < 0.05 ? "best-row" : ""}>
                          <td><code>{row.feature}</code></td>
                          <td>{formatMetricNumber(row.coefficient)}</td>
                          <td>{formatMetricNumber(row.stdError)}</td>
                          <td>{formatMetricNumber(row.zValue)}</td>
                          <td>{pValue(row.pValue)}</td>
                          <td>{formatMetricNumber(row.oddsRatio)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </TableFrame>
                <p className="holdout-note">
                  Hệ số tính trên biến đã chuẩn hóa: một đơn vị là một độ lệch chuẩn của tập train, nên Odds Ratio đọc là
                  thay đổi tỷ số odds khi biến tăng một độ lệch chuẩn. Dòng in đậm có P_value &lt; 0,05.
                </p>
              </>
            )}

            <h5>Kết quả tổng hợp</h5>
            <ResultBlock
              model={model}
              threshold={horizon.thresholds[model.modelName] ?? null}
              label={`Kết quả tổng hợp ${classifierLabel(model.modelName)} tại T+${selected}`}
            />

            {tuning && tuning.grid.length > 0 && (
              <>
                <h5>Điều chỉnh tham số tối ưu</h5>
                <TuningChart tuning={tuning} modelName={model.modelName} />
                <p className="holdout-note">Mỗi cấu hình được chấm bằng AUC-ROC trên tập xác thực; tập kiểm tra không tham gia bước này.</p>
              </>
            )}

            <h5>Biến có mức đóng góp cao nhất</h5>
            <ImportanceChart model={model} />
          </CollapsibleSubsection>
        );
      })}

      <CollapsibleSubsection title={`d. So sánh đường ROC của ba mô hình tại T+${selected}`}>
        <RocComparison horizon={horizon} />
      </CollapsibleSubsection>
    </CollapsibleSection>
  );
}
