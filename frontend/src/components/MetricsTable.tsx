import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { useMemo, useState } from "react";
import { formatPercent, formatPrice, modelLabel } from "../lib/format";
import type { ModelMetric } from "../types/api";

type SortKey = "modelName" | "mae" | "rmse" | "directionalAccuracy" | "skillVsNaive";
type SortDirection = "asc" | "desc";

const columns: Array<{ key: SortKey; label: string }> = [
  { key: "modelName", label: "Mô hình" },
  { key: "mae", label: "MAE (USD/thùng)" },
  { key: "rmse", label: "RMSE (USD/thùng)" },
  { key: "directionalAccuracy", label: "Đúng hướng (%)" },
  { key: "skillVsNaive", label: "So với naive (%)" },
];

function sortableValue(item: ModelMetric, key: SortKey): string | number {
  const value = item[key];
  if (typeof value === "number") return value;
  if (value == null) return Number.POSITIVE_INFINITY;
  return value.toLowerCase();
}

export function MetricsTable({ metrics }: { metrics: ModelMetric[] }) {
  const [sortKey, setSortKey] = useState<SortKey>("mae");
  const [sortDirection, setSortDirection] = useState<SortDirection>("asc");
  const sorted = useMemo(() => [...metrics].sort((left, right) => {
    const a = sortableValue(left, sortKey);
    const b = sortableValue(right, sortKey);
    const comparison = typeof a === "number" && typeof b === "number"
      ? a - b
      : String(a).localeCompare(String(b), "vi");
    return sortDirection === "asc" ? comparison : -comparison;
  }), [metrics, sortDirection, sortKey]);

  const windows = useMemo(() => {
    const labels: Record<string, string> = {
      validation: "Validation dài hạn (expanding-window, 5 fold × 60 phiên)",
      replay_5: "Replay 5 phiên (29/06-03/07/2026)",
      live_settled: "Live đã có giá thực tế",
    };
    return Array.from(new Set(sorted.map((item) => item.window))).map((window) => ({
      window,
      label: labels[window] ?? window,
      rows: sorted.filter((item) => item.window === window),
    }));
  }, [sorted]);

  const selectSort = (key: SortKey) => {
    if (key === sortKey) setSortDirection((current) => current === "asc" ? "desc" : "asc");
    else {
      setSortKey(key);
      setSortDirection("asc");
    }
  };

  return (
    <section className="metrics-section" id="hiệu-suất-mô-hình">
      <h2>Hiệu suất mô hình <span>(đánh giá theo từng cửa sổ)</span></h2>
      {metrics.length === 0 ? (
        <div className="table-empty" role="status">
          Chưa có kết quả validation. Bảng sẽ xuất hiện sau khi pipeline hoàn tất.
        </div>
      ) : (
        <div className="metric-windows">
          {windows.map((group) => (
            <div className="metric-window" key={group.window}>
              <h3>{group.label}</h3>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      {columns.map((column) => {
                        const active = column.key === sortKey;
                        const Icon = !active ? ArrowUpDown : sortDirection === "asc" ? ArrowUp : ArrowDown;
                        return (
                          <th key={column.key} aria-sort={active ? (sortDirection === "asc" ? "ascending" : "descending") : "none"}>
                            <button type="button" onClick={() => selectSort(column.key)}>
                              {column.label}<Icon size={13} aria-hidden="true" />
                            </button>
                          </th>
                        );
                      })}
                    </tr>
                  </thead>
                  <tbody>
                    {group.rows.map((item) => {
                      const baseline = item.modelName.toLowerCase() === "naive";
                      return (
                        <tr key={`${item.modelName}-${item.window}`} className={baseline ? "baseline-row" : ""}>
                          <td>
                            <span className="model-name">{modelLabel(item.modelName)}</span>
                          </td>
                          <td>{formatPrice(item.mae)}</td>
                          <td>{formatPrice(item.rmse)}</td>
                          <td>{formatPercent(item.directionalAccuracy)}</td>
                          <td className={item.skillVsNaive == null ? "" : item.skillVsNaive >= 0 ? "positive-text" : "negative-text"}>
                            {formatPercent(item.skillVsNaive, true)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      )}
      <p className="table-note">Ghi chú: “So với naive” dương là tốt hơn. Kết quả validation và replay 5 phiên được đánh giá riêng.</p>
    </section>
  );
}
