/**
 * The three classifiers every workbench screen reads, in the order they are
 * always listed. Colours stay with the chart that owns them: the diagnostic
 * charts share a palette with the printed report, while the forecast chart
 * uses its own.
 */

export const CLASSIFIERS = ["logistic_regression", "xgboost", "lightgbm"] as const;

export type ClassifierName = (typeof CLASSIFIERS)[number];

export const CLASSIFIER_LABELS: Record<string, string> = {
  logistic_regression: "Logistic Regression",
  xgboost: "XGBoost",
  lightgbm: "LightGBM",
};

export function classifierLabel(value: string | null | undefined): string {
  return value == null ? "—" : CLASSIFIER_LABELS[value] ?? value;
}
