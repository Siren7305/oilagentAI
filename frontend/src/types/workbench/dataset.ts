// The uploaded file: its canonical fields, its preview and its quality report.

export type WorkbenchField =
  | "date"
  | "brent_close"
  | "wti_close"
  | "dxy_close"
  | "gold_close"
  | "vix_close"
  | "ovx_close"
  | "sp500_close"
  | "us10y_yield"
  | "brent_high"
  | "brent_low"
  | "wti_high"
  | "wti_low";

export interface WorkbenchQuality {
  rows: number;
  validRows: number;
  missingCells: number;
  duplicateDates: number;
  invalidDates: number;
  warnings: string[];
}

export interface WorkbenchPreview {
  datasetId: string;
  filename: string;
  rowCount: number;
  columns: string[];
  suggestedMapping: Record<string, WorkbenchField | "">;
  preview: Record<string, unknown>[];
  quality: WorkbenchQuality;
  dateRange: { from: string | null; to: string | null };
}
