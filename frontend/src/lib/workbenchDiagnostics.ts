// Per-horizon model diagnostics: confusion matrix, curves, tuning grid.

import type {
  WorkbenchClassRow,
  WorkbenchClassificationReport,
  WorkbenchDiagnosticHorizon,
  WorkbenchDiagnostics,
  WorkbenchThreshold,
  WorkbenchTuning,
  WorkbenchTuningEntry,
} from "../types/api";
import { array, boolean, number, record, text } from "./coerce";

export function normalizeClassRow(value: unknown): Omit<WorkbenchClassRow, "label" | "name"> {
  const row = record(value);
  return {
    precision: number(row.precision),
    recall: number(row.recall),
    f1Score: number(row.f1_score ?? row.f1Score),
    support: number(row.support) ?? 0,
  };
}

export function normalizeClassificationReport(value: unknown): WorkbenchClassificationReport | null {
  const root = record(value);
  const classes = array(root.classes);
  if (classes.length === 0) return null;
  return {
    classes: classes.map((entry) => {
      const row = record(entry);
      return {
        label: number(row.label) ?? 0,
        name: text(row.name),
        ...normalizeClassRow(row),
      };
    }),
    macroAvg: normalizeClassRow(root.macro_avg ?? root.macroAvg),
    weightedAvg: normalizeClassRow(root.weighted_avg ?? root.weightedAvg),
  };
}

export function normalizeTuning(value: unknown): Record<string, WorkbenchTuning> {
  const root = record(value);
  // Every knob is kept. Logistic tunes C only, XGBoost adds learning_rate and
  // LightGBM adds num_leaves, so dropping a point for a missing field would
  // hide whole branches of the grid the backend actually searched.
  const entry = (raw: unknown): WorkbenchTuningEntry | null => {
    const row = record(raw);
    if (Object.keys(row).length === 0) return null;
    const parsed: WorkbenchTuningEntry = {
      nEstimators: number(row.n_estimators ?? row.nEstimators),
      maxDepth: number(row.max_depth ?? row.maxDepth),
      learningRate: number(row.learning_rate ?? row.learningRate),
      numLeaves: number(row.num_leaves ?? row.numLeaves),
      c: number(row.C ?? row.c),
      rocAuc: number(row.roc_auc ?? row.rocAuc),
    };
    const hasKnob =
      parsed.nEstimators != null || parsed.maxDepth != null ||
      parsed.learningRate != null || parsed.numLeaves != null || parsed.c != null;
    return hasKnob ? parsed : null;
  };
  const result: Record<string, WorkbenchTuning> = {};
  for (const [modelName, raw] of Object.entries(root)) {
    const tuning = record(raw);
    const grid = array(tuning.grid).map(entry).filter((item): item is WorkbenchTuningEntry => item !== null);
    if (grid.length === 0) continue;
    result[modelName] = { grid, best: entry(tuning.best), applied: entry(tuning.applied) };
  }
  return result;
}

export function normalizeThresholds(value: unknown): Record<string, WorkbenchThreshold> {
  const root = record(value);
  const result: Record<string, WorkbenchThreshold> = {};
  for (const [modelName, raw] of Object.entries(root)) {
    const row = record(raw);
    const threshold = number(row.threshold);
    if (threshold == null) continue;
    result[modelName] = {
      threshold,
      balancedAccuracy: number(row.balanced_accuracy ?? row.balancedAccuracy),
      searched: boolean(row.searched),
    };
  }
  return result;
}

export function normalizeDiagnostics(value: unknown): WorkbenchDiagnostics | null {
  const root = record(value);
  const horizons = array(root.horizons ?? root.by_horizon ?? root.byHorizon).map((item): WorkbenchDiagnosticHorizon => {
    const row = record(item);
    const correlationRoot = record(row.correlation);
    const correlation = Array.isArray(correlationRoot.matrix)
      ? {
          features: array(correlationRoot.features).map((feature) => text(feature)).filter(Boolean),
          matrix: array(correlationRoot.matrix).map((line) => array(line).map((cell) => number(cell) ?? 0)),
        }
      : null;
    return {
      horizon: number(row.horizon) ?? 1,
      rows: number(row.rows) ?? 0,
      featureNames: array(row.feature_names ?? row.featureNames).map((feature) => text(feature)).filter(Boolean),
      classBalance: array(row.class_balance ?? row.classBalance).map((entry) => {
        const balance = record(entry);
        return { label: text(balance.label), value: number(balance.value) ?? 0 };
      }).filter((entry) => entry.label),
      correlation,
      distributions: array(row.distributions).map((entry) => {
        const distribution = record(entry);
        return {
          feature: text(distribution.feature),
          bins: array(distribution.bins).map((bin) => number(bin) ?? 0),
          counts: array(distribution.counts).map((count) => number(count) ?? 0),
          min: number(distribution.min) ?? 0,
          max: number(distribution.max) ?? 0,
          mean: number(distribution.mean) ?? 0,
          std: number(distribution.std) ?? 0,
        };
      }).filter((entry) => entry.feature),
      models: array(row.models).map((entry) => {
        const model = record(entry);
        const cm = record(model.confusion_matrix ?? model.confusionMatrix);
        return {
          modelName: text(model.model_name ?? model.modelName),
          horizon: number(model.horizon) ?? (number(row.horizon) ?? 1),
          directionalAccuracy: number(model.directional_accuracy ?? model.directionalAccuracy),
          f1: number(model.f1 ?? model.f1_score ?? model.f1Score),
          precision: number(model.precision),
          recall: number(model.recall),
          specificity: number(model.specificity),
          balancedAccuracy: number(model.balanced_accuracy ?? model.balancedAccuracy),
          auc: number(model.roc_auc ?? model.rocAuc ?? model.auc),
          accuracy: number(model.accuracy),
          observations: number(model.observations) ?? 0,
          confusionMatrix: Object.keys(cm).length > 0 ? {
            tn: number(cm.tn) ?? 0,
            fp: number(cm.fp) ?? 0,
            fn: number(cm.fn) ?? 0,
            tp: number(cm.tp) ?? 0,
          } : null,
          rocCurve: array(model.roc_curve ?? model.rocCurve).map((point) => {
            const roc = record(point);
            return { fpr: number(roc.fpr) ?? 0, tpr: number(roc.tpr) ?? 0, threshold: number(roc.threshold) ?? undefined };
          }),
          featureImportance: array(model.feature_importance ?? model.featureImportance).map((feature) => {
            const importance = record(feature);
            return {
              feature: text(importance.feature),
              importance: number(importance.importance) ?? 0,
              share: number(importance.share) ?? 0,
            };
          }).filter((feature) => feature.feature),
          kappa: number(model.kappa),
          classificationReport: normalizeClassificationReport(model.classification_report ?? model.classificationReport),
          coefficients: array(model.coefficients).map((entry) => {
            const coefficient = record(entry);
            return {
              feature: text(coefficient.feature),
              coefficient: number(coefficient.coefficient),
              stdError: number(coefficient.std_error ?? coefficient.stdError),
              zValue: number(coefficient.z_value ?? coefficient.zValue),
              pValue: number(coefficient.p_value ?? coefficient.pValue),
              oddsRatio: number(coefficient.odds_ratio ?? coefficient.oddsRatio),
            };
          }).filter((entry) => entry.feature),
        };
      }).filter((model) => model.modelName),
      targetName: text(row.target_name ?? row.targetName, `y(t) — T+${number(row.horizon) ?? 1}`),
      tuning: normalizeTuning(row.tuning),
      thresholds: normalizeThresholds(row.thresholds),
    };
  });
  return horizons.length > 0 ? { horizons } : null;
}
