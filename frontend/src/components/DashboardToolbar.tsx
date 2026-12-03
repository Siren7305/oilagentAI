import { CalendarDays, Radio, RotateCw } from "lucide-react";
import type { DashboardFilters, DashboardMode } from "../types/api";

interface DashboardToolbarProps {
  filters: DashboardFilters;
  onChange: (next: DashboardFilters) => void;
  onRefresh?: () => void;
  refreshing?: boolean;
}

export function DashboardToolbar({ filters, onChange, onRefresh, refreshing = false }: DashboardToolbarProps) {
  const changeMode = (mode: DashboardMode) => onChange({ ...filters, mode });

  return (
    <section className="toolbar" aria-label="Bộ lọc dashboard">
      <fieldset className="control-field mode-field">
        <legend>Chế độ</legend>
        <div className="segmented-control">
          <button
            type="button"
            className={filters.mode === "replay" ? "selected" : ""}
            aria-pressed={filters.mode === "replay"}
            onClick={() => changeMode("replay")}
          >
            <RotateCw size={16} aria-hidden="true" />
            Replay
          </button>
          <button
            type="button"
            className={filters.mode === "live" ? "selected" : ""}
            aria-pressed={filters.mode === "live"}
            onClick={() => changeMode("live")}
          >
            <Radio size={16} aria-hidden="true" />
            Live
          </button>
        </div>
      </fieldset>

      <fieldset className="control-field date-field">
        <legend>Khoảng thời gian</legend>
        <div className="date-range">
          <CalendarDays size={16} aria-hidden="true" />
          <label>
            <span className="sr-only">Từ ngày</span>
            <input
              type="date"
              value={filters.from}
              max={filters.to || undefined}
              onChange={(event) => onChange({ ...filters, from: event.target.value })}
            />
          </label>
          <span aria-hidden="true">-</span>
          <label>
            <span className="sr-only">Đến ngày</span>
            <input
              type="date"
              value={filters.to}
              min={filters.from || undefined}
              onChange={(event) => onChange({ ...filters, to: event.target.value })}
            />
          </label>
        </div>
      </fieldset>

      {filters.mode === "live" && onRefresh && (
        <button type="button" className="secondary-button live-refresh-button" onClick={onRefresh} disabled={refreshing}>
          <Radio size={15} aria-hidden="true" />
          {refreshing ? "Đang cập nhật..." : "Cập nhật EIA"}
        </button>
      )}
    </section>
  );
}
