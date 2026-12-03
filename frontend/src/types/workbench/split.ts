// The chronological train/validation/test split and its backtest evidence.

import type { WorkbenchMetric } from "./diagnostics";

export interface WorkbenchSplitSummary {
  /** Rows fitted for the test report: train + validation. */
  trainRows: number;
  testRows: number;
  /** Rows in the training partition alone. */
  trainOnlyRows: number;
  validationRows: number;
  trainPartitionRows: number;
  purgedRows: number;
  trainRatio: number;
  validationRatio: number;
  testRatio: number;
  targetField: string;
  comparisonHorizon: number;
  trainFrom: string | null;
  trainTo: string | null;
  trainOnlyFrom: string | null;
  trainOnlyTo: string | null;
  validationFrom: string | null;
  validationTo: string | null;
  testFrom: string | null;
  testTo: string | null;
  evidenceRowCount: number;
  allTestRowsEvaluated: boolean;
  metrics: WorkbenchMetric[];
  comparisonRows: WorkbenchBacktestRow[];
}

export interface WorkbenchBacktestPrediction {
  probabilityUp: number;
  predictedDirection: "up" | "down";
  correct: boolean;
}

export interface WorkbenchBacktestRow {
  rowNumber: number;
  horizon: number;
  originDate: string;
  targetDate: string;
  originPrice: number;
  actualPrice: number;
  actualChangePct: number;
  actualDirection: "up" | "down";
  models: Record<string, WorkbenchBacktestPrediction>;
}
