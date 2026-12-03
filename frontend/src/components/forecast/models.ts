/**
 * Which price a model contributes to the forecast chart.
 *
 * Runs saved before per-model prices existed carry only the published model's
 * numbers at the top level, so those are reshaped into the same record rather
 * than leaving the published line empty.
 */

import { CLASSIFIERS, type ClassifierName } from "../../lib/classifiers";
import type { WorkbenchForecast, WorkbenchModelPrice, WorkbenchRun } from "../../types/api";

/** "auto" means "use the run's default display model", not "the best model". */
export type ForecastModelChoice = "auto" | ClassifierName;

export const FORECAST_MODELS: ClassifierName[] = [...CLASSIFIERS];

/** Palette of the forecast chart alone; the diagnostic charts use their own. */
export const FORECAST_MODEL_COLORS: Record<ClassifierName, string> = {
  logistic_regression: "#f07b16",
  xgboost: "#1595a3",
  lightgbm: "#7457c8",
};

export const DEFAULT_MODEL: ClassifierName = "logistic_regression";

export function selectedPrice(
  forecast: WorkbenchForecast,
  model: string,
  displayModel: string,
): WorkbenchModelPrice | null {
  if (forecast.modelPrices[model]) return forecast.modelPrices[model];
  if (model !== displayModel || forecast.predictedPrice == null) return null;
  return {
    probabilityUp: forecast.probabilityUp,
    predictedPrice: forecast.predictedPrice,
    expectedReturnPct: null,
    lower80: forecast.lower80,
    upper80: forecast.upper80,
    method: "selected-model-projection",
  };
}

/** The model a run shows by default. A display choice, never a ranking. */
export function displayModelOf(run: WorkbenchRun | null | undefined): ClassifierName {
  return FORECAST_MODELS.includes(run?.displayModel as ClassifierName)
    ? (run!.displayModel as ClassifierName)
    : DEFAULT_MODEL;
}

export function hasWorkbenchPriceProjection(run: WorkbenchRun | null | undefined): run is WorkbenchRun {
  if (!run || run.priceHistory.length === 0) return false;
  const model = displayModelOf(run);
  return run.forecasts.some((forecast) => selectedPrice(forecast, model, run.displayModel)?.predictedPrice != null);
}
