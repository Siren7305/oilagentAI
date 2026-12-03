// Upload preview and data-quality payloads.

import type {
  WorkbenchPreview,
} from "../types/api";
import { array, nullableText, number, record, text } from "./coerce";
import { requestJson } from "./http";

export function normalizeQuality(value: unknown, rowCount = 0) {
  const root = record(value);
  const missingByColumn = record(root.missing_by_column ?? root.missingByColumn);
  const missingCells = Object.values(missingByColumn).reduce<number>(
    (total, item) => total + (number(item) ?? 0),
    0,
  );
  const duplicateDates = number(root.duplicate_dates ?? root.duplicateDates) ?? 0;
  const invalidDates = number(root.invalid_dates ?? root.invalidDates) ?? 0;
  return {
    rows: number(root.rows ?? root.row_count ?? root.rowCount) ?? rowCount,
    validRows: number(root.valid_rows ?? root.validRows) ?? Math.max(0, rowCount - duplicateDates - invalidDates),
    missingCells: number(root.missing_cells ?? root.missingCells) ?? missingCells,
    duplicateDates,
    invalidDates,
    warnings: array(root.warnings).map((item) => text(item)).filter(Boolean),
  };
}

export function normalizeWorkbenchPreview(value: unknown, fallbackFilename = "dataset"): WorkbenchPreview {
  const root = record(value);
  const dateRange = record(root.date_range ?? root.dateRange);
  const suggested = record(root.suggested_mapping ?? root.suggestedMapping);
  const sourceToCanonical = Object.fromEntries(
    Object.entries(suggested).map(([canonical, source]) => [text(source), canonical]),
  );
  const rowCount = number(root.row_count ?? root.rowCount) ?? 0;
  return {
    datasetId: text(root.dataset_id ?? root.datasetId),
    filename: text(root.filename, fallbackFilename),
    rowCount,
    columns: array(root.columns).map((item) => text(item)).filter(Boolean),
    suggestedMapping: sourceToCanonical as WorkbenchPreview["suggestedMapping"],
    preview: array(root.preview).map((item) => record(item)),
    quality: normalizeQuality(root.quality, rowCount),
    dateRange: {
      from: nullableText(dateRange.from),
      to: nullableText(dateRange.to),
    },
  };
}

export async function previewWorkbenchFile(file: File): Promise<WorkbenchPreview> {
  const body = new FormData();
  body.set("file", file);
  return normalizeWorkbenchPreview(
    await requestJson("/api/v1/workbench/preview", { method: "POST", body }),
    file.name,
  );
}
