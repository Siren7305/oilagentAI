import type { WorkbenchRun } from "../../types/api";
import { TableFrame } from "../TableFrame";

const FEATURE_GROUP_LABELS: Record<string, string> = {
  price_dynamics: "Nhóm 1 — Động học giá",
  trend: "Nhóm 2 — Xu hướng",
  volatility: "Nhóm 3 — Biến động",
  oscillator: "Nhóm 3 — Chỉ báo kỹ thuật",
  cross_market: "Nhóm 4 — Liên thị trường",
  other: "Khác",
};

export function FeatureAudit({ run }: { run: WorkbenchRun }) {
  const manifest = run.featureManifest;
  const definitions = manifest.featureDefinitions;
  if (definitions.length === 0 && manifest.excludedVariables.length === 0) return null;
  const groups = new Map<string, typeof definitions>();
  for (const definition of definitions) {
    const key = FEATURE_GROUP_LABELS[definition.group] ?? definition.group;
    groups.set(key, [...(groups.get(key) ?? []), definition]);
  }
  return (
    <section className="workbench-panel feature-audit" aria-labelledby="feature-audit-title">
      <div className="holdout-heading">
        <div>
          <h3 id="feature-audit-title">Biến đã tạo và biến bị loại</h3>
          <p>{manifest.engineeredFeatureCount} biến đặc trưng được đưa vào mô hình, dựng từ giá mục tiêu {manifest.targetField} và các cột đã ánh xạ.</p>
        </div>
        <strong>{manifest.engineeredFeatureCount} biến</strong>
      </div>

      <TableFrame label="Biến đặc trưng đã tạo và công thức">
        <table>
          <thead><tr><th>Nhóm</th><th>Biến</th><th>Công thức</th><th>Nguồn</th><th>Độ trễ (phiên)</th></tr></thead>
          <tbody>
            {[...groups.entries()].map(([group, items]) => items.map((item, index) => (
              <tr key={item.name}>
                {index === 0 && <td rowSpan={items.length}>{group}</td>}
                <td><code>{item.name}</code></td>
                <td>{item.formula}</td>
                <td>{item.sourceFields.join(", ") || "—"}</td>
                <td>{item.lookbackSessions == null ? "—" : item.lookbackSessions}</td>
              </tr>
            )))}
          </tbody>
        </table>
      </TableFrame>

      {manifest.excludedVariables.length > 0 && (
        <>
          <h4>Biến ứng viên bị loại</h4>
          <TableFrame label="Biến ứng viên bị loại và lý do">
            <table>
              <thead><tr><th>Cột dữ liệu</th><th>Biến lẽ ra tạo ra</th><th>Lý do bị loại</th></tr></thead>
              <tbody>
                {manifest.excludedVariables.map((item) => (
                  <tr key={item.canonicalField}>
                    <td><code>{item.canonicalField}</code></td>
                    <td><code>{item.featureName}</code></td>
                    <td>{item.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableFrame>
        </>
      )}

    </section>
  );
}
