// Per-model metric rows.

import type {
  WorkbenchMetric,
} from "../types/api";
import { boolean, number, record, text } from "./coerce";

export function normalizeWorkbenchMetric(value: unknown): WorkbenchMetric {
  const row = record(value);
  return {
    modelName: text(row.model_name ?? row.modelName),
    accuracy: number(row.accuracy),
    f1: number(row.f1 ?? row.f1_score ?? row.f1Score),
    auc: number(row.auc ?? row.auc_roc ?? row.aucRoc ?? row.roc_auc ?? row.rocAuc),
    directionalAccuracy: number(row.directional_accuracy ?? row.directionalAccuracy),
    precision: number(row.precision),
    recall: number(row.recall),
    specificity: number(row.specificity),
    balancedAccuracy: number(row.balanced_accuracy ?? row.balancedAccuracy),
    observations: number(row.observations) ?? 0,
  };
}
