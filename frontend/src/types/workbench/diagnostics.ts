// Per-model, per-horizon evidence: metrics, curves, coefficients, tuning grid.

export interface WorkbenchMetric {
  modelName: string;
  accuracy: number | null;
  f1: number | null;
  auc: number | null;
  directionalAccuracy: number | null;
  precision?: number | null;
  recall?: number | null;
  specificity?: number | null;
  balancedAccuracy?: number | null;
  observations: number;
}

export interface WorkbenchDiagnosticModel {
  modelName: string;
  horizon: number;
  directionalAccuracy: number | null;
  f1: number | null;
  precision: number | null;
  recall: number | null;
  specificity: number | null;
  balancedAccuracy: number | null;
  auc: number | null;
  accuracy: number | null;
  observations: number;
  confusionMatrix: { tn: number; fp: number; fn: number; tp: number } | null;
  kappa: number | null;
  classificationReport: WorkbenchClassificationReport | null;
  rocCurve: Array<{ fpr: number; tpr: number; threshold?: number }>;
  featureImportance: Array<{ feature: string; importance: number; share: number }>;
  /** Logistic regression only; empty for the tree models. */
  coefficients: WorkbenchCoefficient[];
}

export interface WorkbenchClassRow {
  label: number;
  name: string;
  precision: number | null;
  recall: number | null;
  f1Score: number | null;
  support: number;
}

export interface WorkbenchClassificationReport {
  classes: WorkbenchClassRow[];
  macroAvg: Omit<WorkbenchClassRow, "label" | "name">;
  weightedAvg: Omit<WorkbenchClassRow, "label" | "name">;
}

export interface WorkbenchCoefficient {
  feature: string;
  coefficient: number | null;
  stdError: number | null;
  zValue: number | null;
  pValue: number | null;
  oddsRatio: number | null;
}

/** One grid point. Each model exposes a different subset, so every knob is nullable. */
export interface WorkbenchTuningEntry {
  nEstimators: number | null;
  maxDepth: number | null;
  learningRate: number | null;
  numLeaves: number | null;
  c: number | null;
  rocAuc: number | null;
}

export interface WorkbenchTuning {
  grid: WorkbenchTuningEntry[];
  best: WorkbenchTuningEntry | null;
  /** Configuration actually handed to every later fit for this horizon. */
  applied: WorkbenchTuningEntry | null;
}

/** Operating point searched on validation by Balanced Accuracy. */
export interface WorkbenchThreshold {
  threshold: number;
  balancedAccuracy: number | null;
  searched: boolean;
}

export interface WorkbenchDiagnosticHorizon {
  horizon: number;
  rows: number;
  featureNames: string[];
  classBalance: Array<{ label: string; value: number }>;
  correlation: { features: string[]; matrix: number[][] } | null;
  distributions: Array<{ feature: string; bins: number[]; counts: number[]; min: number; max: number; mean: number; std: number }>;
  models: WorkbenchDiagnosticModel[];
  targetName: string;
  /** Keyed by model name; every model is tuned on its own knobs. */
  tuning: Record<string, WorkbenchTuning>;
  /** Keyed by model name; the cut the reported metrics were scored at. */
  thresholds: Record<string, WorkbenchThreshold>;
}

export interface WorkbenchDiagnostics {
  horizons: WorkbenchDiagnosticHorizon[];
}
