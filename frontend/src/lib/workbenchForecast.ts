// Forecast rows, backtest evidence, split summary and the run itself.

import type {
  WorkbenchBacktestRow,
  WorkbenchForecast,
  WorkbenchModelPrice,
  WorkbenchRun,
  WorkbenchSplitSummary,
} from "../types/api";
import { array, boolean, nullableText, number, record, text } from "./coerce";
import { normalizeDiagnostics } from "./workbenchDiagnostics";
import { normalizeFeatureManifest } from "./workbenchManifest";
import { normalizeFeatureAnalysis, normalizeRawAnalysis } from "./workbenchStatistics";
import { normalizeWorkbenchPreview } from "./workbenchDataset";
import { normalizeWorkbenchMetric } from "./workbenchRunShape";

export function normalizeModelPrice(value: unknown): WorkbenchModelPrice {
  const row = record(value);
  const explicitPct = number(row.predicted_return_pct ?? row.predictedReturnPct ?? row.expected_return_pct ?? row.expectedReturnPct);
  const fractionalReturn = number(row.predicted_return ?? row.predictedReturn ?? row.expected_return ?? row.expectedReturn);
  return {
    probabilityUp: number(row.probability_up ?? row.probabilityUp),
    predictedPrice: number(row.predicted_price ?? row.predictedPrice),
    expectedReturnPct: explicitPct ?? (fractionalReturn == null ? null : fractionalReturn * 100),
    lower80: number(row.lower_80 ?? row.lower80),
    upper80: number(row.upper_80 ?? row.upper80),
    method: text(row.method, "train-return-conditional"),
  };
}

export function normalizeWorkbenchForecast(value: unknown): WorkbenchForecast {
  const row = record(value);
  const direction = text(row.predicted_direction ?? row.predictedDirection ?? row.direction) === "down" ? "down" : "up";
  const probabilities = record(row.model_probabilities ?? row.modelProbabilities);
  const prices = record(row.model_prices ?? row.modelPrices);
  return {
    horizon: number(row.horizon) ?? 0,
    forecastDate: text(row.forecast_date ?? row.forecastDate ?? row.target_date ?? row.targetDate),
    modelName: text(row.model_name ?? row.modelName),
    predictedDirection: direction,
    probabilityUp: number(row.probability_up ?? row.probabilityUp) ?? 0,
    confidence: number(row.confidence) ?? 0,
    modelProbabilities: Object.fromEntries(
      Object.entries(probabilities)
        .map(([name, value]) => [name, number(value)])
        .filter((entry): entry is [string, number] => entry[1] != null),
    ),
    originPrice: number(row.origin_price ?? row.originPrice),
    predictedPrice: number(row.predicted_price ?? row.predictedPrice),
    lower80: number(row.lower_80 ?? row.lower80),
    upper80: number(row.upper_80 ?? row.upper80),
    modelPrices: Object.fromEntries(Object.entries(prices).map(([name, price]) => [name, normalizeModelPrice(price)])),
  };
}

export function normalizeBacktestRow(value: unknown): WorkbenchBacktestRow {
  const row = record(value);
  const rawModels = record(row.models ?? row.predictions);
  const models = Object.fromEntries(Object.entries(rawModels).map(([name, value]) => {
    const prediction = record(value);
    return [name, {
      probabilityUp: number(prediction.probability_up ?? prediction.probabilityUp) ?? 0,
      predictedDirection: text(prediction.predicted_direction ?? prediction.predictedDirection) === "down" ? "down" as const : "up" as const,
      correct: boolean(prediction.correct),
    }];
  }));
  return {
    rowNumber: number(row.row_number ?? row.rowNumber) ?? 0,
    horizon: number(row.horizon) ?? 1,
    originDate: text(row.origin_date ?? row.originDate),
    targetDate: text(row.target_date ?? row.targetDate),
    originPrice: number(row.origin_price ?? row.originPrice) ?? 0,
    actualPrice: number(row.actual_price ?? row.actualPrice) ?? 0,
    actualChangePct: number(row.actual_change_pct ?? row.actualChangePct) ?? 0,
    actualDirection: text(row.actual_direction ?? row.actualDirection) === "down" ? "down" : "up",
    models,
  };
}

export function normalizeWorkbenchSplit(value: unknown): WorkbenchSplitSummary | null {
  const split = record(value);
  if (Object.keys(split).length === 0) return null;
  const trainRatio = number(split.train_ratio ?? split.trainRatio) ?? 0.7;
  const validationRatio = number(split.validation_ratio ?? split.validationRatio) ?? 0.15;
  const testRatio =
    number(split.test_ratio ?? split.testRatio) ?? Math.max(0, 1 - trainRatio - validationRatio);
  const metrics = array(split.metrics ?? split.model_summary ?? split.modelSummary)
    .map((item) => normalizeWorkbenchMetric(item))
    .filter((item) => item.modelName);
  return {
    trainRows: number(split.train_rows ?? split.trainRows) ?? 0,
    testRows: number(split.test_rows ?? split.testRows) ?? 0,
    trainOnlyRows: number(split.train_only_rows ?? split.trainOnlyRows) ?? 0,
    validationRows: number(split.validation_rows ?? split.validationRows) ?? 0,
    trainPartitionRows: number(split.train_partition_rows ?? split.trainPartitionRows) ?? 0,
    purgedRows: number(split.purged_rows ?? split.purgedRows) ?? 0,
    trainRatio,
    validationRatio,
    testRatio,
    targetField: text(split.target_field ?? split.targetField),
    comparisonHorizon: number(split.comparison_horizon ?? split.comparisonHorizon) ?? 1,
    trainFrom: nullableText(split.train_from ?? split.trainFrom),
    trainTo: nullableText(split.train_to ?? split.trainTo),
    trainOnlyFrom: nullableText(split.train_only_from ?? split.trainOnlyFrom),
    trainOnlyTo: nullableText(split.train_only_to ?? split.trainOnlyTo),
    validationFrom: nullableText(split.validation_from ?? split.validationFrom),
    validationTo: nullableText(split.validation_to ?? split.validationTo),
    testFrom: nullableText(split.test_from ?? split.testFrom),
    testTo: nullableText(split.test_to ?? split.testTo),
    evidenceRowCount: number(split.evidence_row_count ?? split.evidenceRowCount) ?? 0,
    allTestRowsEvaluated: boolean(split.all_test_rows_evaluated ?? split.allTestRowsEvaluated),
    metrics,
    comparisonRows: array(split.comparison_rows ?? split.comparisonRows).map(normalizeBacktestRow),
  };
}

export function normalizeWorkbenchRun(value: unknown): WorkbenchRun {
  const root = record(value);
  const config = record(root.config);
  const groups = record(config.feature_groups ?? config.featureGroups);
  const target = text(config.target) === "wti" ? "wti" : "brent";
  const horizons = array(config.horizons).map((item) => number(item) ?? 0);
  const rawHorizon = number(config.horizon) ?? Math.max(1, ...horizons);
  const rawWindow = number(config.evaluation_window ?? config.evaluationWindow) ?? 40;
  // Legacy keys are still read so runs saved before the champion was removed
  // still open; none of them implies a ranking any more.
  const displayModel = text(
    root.display_model ?? root.displayModel ?? root.selected_model ?? root.selectedModel
      ?? root.champion_model ?? root.championModel,
    "logistic_regression",
  );
  const summaryRows = array(root.model_summary ?? root.modelSummary ?? root.metrics);
  const splitPayload = root.train_test_split ?? root.trainTestSplit ?? root.holdout
    ?? (root.holdout_metrics ? {
      train_rows: root.train_rows,
      test_rows: root.test_rows,
      train_ratio: root.train_ratio,
      validation_ratio: root.validation_ratio,
      test_ratio: root.test_ratio,
      metrics: root.holdout_metrics,
    } : null);
  const holdout = normalizeWorkbenchSplit(splitPayload);
  const trainRatio = number(config.train_ratio ?? config.trainRatio) ?? 0.7;
  const validationRatio = number(config.validation_ratio ?? config.validationRatio) ?? 0.15;
  const testRatio =
    number(config.test_ratio ?? config.testRatio) ?? Math.max(0, 1 - trainRatio - validationRatio);
  const selectedVariables = array(config.enabled_features ?? config.enabledFeatures ?? config.selected_variables ?? config.selectedVariables)
    .map((item) => text(item)).filter(Boolean);
  const featureColumns = array(root.feature_columns ?? root.featureColumns).map((item) => text(item)).filter(Boolean);
  const diagnostics = normalizeDiagnostics(root.diagnostics ?? root.analysis);
  const status = text(root.status, "completed");
  const datasetSummaryPayload = root.dataset_summary ?? root.datasetSummary;
  const datasetSummaryRoot = record(datasetSummaryPayload);
  const datasetSummary = Object.keys(datasetSummaryRoot).length > 0
    ? normalizeWorkbenchPreview(datasetSummaryRoot, text(root.filename, "dataset"))
    : null;
  // Only a published run carries this block. A run restored because it is the
  // newest one trained has no publication yet, and must not look operational.
  const publication = record(root.publication);
  const published = text(publication.status) === "active";
  const canonicalMapping = record(root.mapping);
  const sourceMapping = Object.fromEntries(
    Object.entries(canonicalMapping)
      .map(([canonical, source]) => [text(source), canonical])
      .filter(([source]) => Boolean(source)),
  ) as WorkbenchRun["sourceMapping"];
  return {
    runId: text(root.run_id ?? root.runId),
    datasetId: text(root.dataset_id ?? root.datasetId, datasetSummary?.datasetId ?? ""),
    filename: text(root.filename, datasetSummary?.filename ?? "Dữ liệu đã tải lên"),
    status,
    dataCutoffTime: text(root.data_cutoff_time ?? root.dataCutoffTime ?? root.cutoff),
    displayModel,
    comparisonPoints: array(root.comparison_points ?? root.comparisonPoints)
      .map((item) => {
        const point = record(item);
        return { label: text(point.label), text: text(point.text) };
      })
      .filter((point) => point.label && point.text),
    comparisonSummary: text(
      root.comparison_summary ?? root.comparisonSummary ?? root.selection_reason ?? root.selectionReason,
      "Ba mô hình được báo cáo song song và không được xếp hạng với nhau. "
      + "Hãy đối chiếu bảng hiệu suất theo từng chỉ tiêu: mô hình nên đọc phụ thuộc vào mục đích sử dụng.",
    ),
    config: {
      target,
      horizon: (rawHorizon === 1 || rawHorizon === 3 ? rawHorizon : 5),
      evaluationWindow: (rawWindow === 20 || rawWindow === 60 ? rawWindow : 40),
      trainRatio,
      validationRatio,
      testRatio,
      signalThreshold: number(config.probability_threshold ?? config.probabilityThreshold ?? config.signal_threshold ?? config.signalThreshold) ?? 0.5,
      selectionMode: config.model_override || text(config.selection_mode ?? config.selectionMode) === "manual" ? "manual" : "auto",
      selectedModel: nullableText(config.model_override ?? config.modelOverride ?? config.selected_model ?? config.selectedModel) ?? undefined,
      selectedVariables,
      featureGroups: {
        price: groups.price !== false,
        technical: groups.technical !== false,
        spread: groups.spread !== false,
        market: groups.market !== false,
      },
    },
    datasetSummary,
    sourceMapping,
    metrics: summaryRows.map((item) => normalizeWorkbenchMetric(item)),
    holdout,
    forecasts: array(root.forecasts).map((item) => normalizeWorkbenchForecast(item)),
    warnings: array(root.warnings).map((item) => text(item)).filter(Boolean),
    diagnostics,
    featureColumns,
    priceHistory: array(root.price_history ?? root.priceHistory).map((item) => {
      const point = record(item);
      return {
        date: text(point.date ?? point.trade_date ?? point.tradeDate),
        price: number(point.price ?? point.actual ?? point.value) ?? Number.NaN,
      };
    }).filter((point) => point.date && Number.isFinite(point.price)),
    featureManifest: normalizeFeatureManifest(
      root.feature_manifest ?? root.featureManifest,
      featureColumns,
      selectedVariables,
      holdout?.targetField ?? `${target}_close`,
      diagnostics,
    ),
    rawAnalysis: normalizeRawAnalysis(root.raw_variable_analysis ?? root.rawVariableAnalysis),
    featureAnalysis: normalizeFeatureAnalysis(root.feature_analysis ?? root.featureAnalysis),
    isActive: published || boolean(root.is_active ?? root.isActive) || ["active", "published", "operational"].includes(status.toLowerCase()),
    activatedAt: nullableText(publication.published_at ?? publication.publishedAt ?? root.activated_at ?? root.activatedAt ?? root.published_at ?? root.publishedAt),
  };
}
