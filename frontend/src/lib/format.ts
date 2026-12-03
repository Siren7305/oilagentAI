const numberFormatter = new Intl.NumberFormat("vi-VN", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const compactFormatter = new Intl.NumberFormat("vi-VN", {
  maximumFractionDigits: 1,
});

export function formatPrice(value: number | null | undefined): string {
  return value == null || !Number.isFinite(value) ? "-" : numberFormatter.format(value);
}

export function formatPercent(value: number | null | undefined, signed = false): string {
  if (value == null || !Number.isFinite(value)) return "-";
  const sign = signed && value > 0 ? "+" : "";
  return `${sign}${compactFormatter.format(value)}%`;
}

export function formatDate(value: string | null | undefined, includeTime = false): string {
  if (!value) return "-";
  const date = new Date(includeTime ? value : `${value.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    ...(includeTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  }).format(date);
}

export function formatShortDate(value: string | null | undefined): string {
  if (!value) return "-";
  const date = new Date(`${value.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit" }).format(date);
}

export function modelLabel(value: string | null | undefined): string {
  if (!value) return "-";
  const labels: Record<string, string> = {
    ridge: "Ridge",
    hist_gradient_boosting: "Gradient Boosting",
    histgradientboosting: "Gradient Boosting",
    gradient_boosting: "Gradient Boosting",
    mlp: "MLP",
    mlpregressor: "MLP",
    naive: "Naive",
    ensemble: "Tổng hợp",
  };
  return labels[value.toLowerCase().replaceAll(" ", "_")] ?? value;
}

export function trendLabel(value: "up" | "down" | "flat" | null | undefined): string {
  if (value === "up") return "Xu hướng tăng";
  if (value === "down") return "Xu hướng giảm";
  if (value === "flat") return "Đi ngang";
  return "Chưa đủ dữ liệu";
}

/**
 * Metric formatting for the workbench screens: a ratio in 0..1 read as a
 * percentage, or a plain number. Both write an em dash when the value is
 * missing, which is how every table on those pages marks "not computed".
 */
export function formatMetricPercent(value: number | null | undefined, digits = 1): string {
  return value == null
    ? "—"
    : new Intl.NumberFormat("vi-VN", { style: "percent", maximumFractionDigits: digits }).format(value);
}

export function formatMetricNumber(value: number | null | undefined, digits = 4): string {
  return value == null
    ? "—"
    : new Intl.NumberFormat("vi-VN", { maximumFractionDigits: digits }).format(value);
}
