// Dashboard payload -> view model.

import type {
  Benchmark,
  DashboardData,
  DashboardMode,
} from "../types/api";
import { array, boolean, nullableText, number, percentRatio, record, text, trendDirection } from "./coerce";

export function normalizeDashboard(payload: unknown): DashboardData {
  const root = record(payload);
  const meta = record(root.meta);
  const kpis = record(root.kpis);
  const latestRunRaw = root.latest_run ?? root.latestRun;
  const latestRun = latestRunRaw ? record(latestRunRaw) : null;
  const forecastSummaryRaw = root.forecast_summary ?? root.forecastSummary;
  const forecastSummary = forecastSummaryRaw ? record(forecastSummaryRaw) : null;
  const trendSuggestionRaw = forecastSummary
    ? forecastSummary.trend_suggestion ?? forecastSummary.trendSuggestion
    : null;
  const trendSuggestion = trendSuggestionRaw ? record(trendSuggestionRaw) : null;
  const mode = text(meta.mode, "replay") as DashboardMode;
  const benchmark = text(meta.benchmark, "brent") as Benchmark;

  return {
    meta: {
      mode: mode === "live" ? "live" : "replay",
      benchmark: (benchmark === "wti" ? "wti" : "brent") as Benchmark,
      benchmarkLabel: text(meta.benchmark_label ?? meta.benchmarkLabel, benchmark === "wti" ? "WTI" : "Brent"),
      currency: text(meta.currency, "USD"),
      unit: text(meta.unit, "USD/thùng"),
      source: text(meta.source, "EIA Open Data"),
      updatedAt: nullableText(meta.updated_at ?? meta.updatedAt),
      asOfDate: nullableText(meta.as_of_date ?? meta.asOfDate),
      batchId: nullableText(meta.batch_id ?? meta.batchId),
      dataFreshness: nullableText(meta.data_freshness ?? meta.dataFreshness),
    },
    kpis: {
      latestActual: number(kpis.latest_actual ?? kpis.latestActual),
      ensembleForecast: number(kpis.ensemble_forecast ?? kpis.ensembleForecast),
      forecastChangePercent: number(kpis.forecast_change_percent ?? kpis.forecastChangePercent),
      bestModel: nullableText(kpis.best_model ?? kpis.bestModel),
      bestModelMae: number(kpis.best_model_mae ?? kpis.bestModelMae),
    },
    series: array(root.series).map((item) => {
      const row = record(item);
      return {
        tradeDate: text(row.trade_date ?? row.tradeDate),
        actual: number(row.actual),
        wti: number(row.wti),
        comparison: number(row.comparison ?? row.wti),
        ridge: number(row.ridge),
        histGradientBoosting: number(row.hist_gradient_boosting ?? row.histGradientBoosting),
        mlp: number(row.mlp),
        ensemble: number(row.ensemble),
        lower80: number(row.lower_80 ?? row.lower80),
        upper80: number(row.upper_80 ?? row.upper80),
        forecastChange: number(row.forecast_change ?? row.forecastChange),
        forecastChangePercent: number(row.forecast_change_percent ?? row.forecastChangePercent),
        forecastDirection: trendDirection(row.forecast_direction ?? row.forecastDirection),
        isForecast: boolean(row.is_forecast ?? row.isForecast),
      };
    }).filter((item) => item.tradeDate),
    timeline: array(root.timeline).map((item, index) => {
      const row = record(item);
      return {
        session: number(row.session) ?? index + 1,
        targetDate: text(row.target_date ?? row.targetDate),
        status: text(row.status, "pending"),
        actual: number(row.actual),
        ensemble: number(row.ensemble),
        change: number(row.change),
        changePercent: number(row.change_percent ?? row.changePercent),
        direction: trendDirection(row.direction),
        error: number(row.error),
      };
    }).filter((item) => item.targetDate),
    metrics: array(root.metrics).map((item) => {
      const row = record(item);
      return {
        modelName: text(row.model_name ?? row.modelName),
        window: text(row.window),
        mae: number(row.mae),
        rmse: number(row.rmse),
        directionalAccuracy: percentRatio(row.directional_accuracy ?? row.directionalAccuracy),
        skillVsNaive: percentRatio(row.skill_vs_naive ?? row.skillVsNaive),
        observations: number(row.observations) ?? 0,
      };
    }).filter((item) => item.modelName),
    forecastSummary: forecastSummary
      ? {
          horizon: number(forecastSummary.horizon) ?? 0,
          startDate: text(forecastSummary.start_date ?? forecastSummary.startDate),
          endDate: text(forecastSummary.end_date ?? forecastSummary.endDate),
          startPrice: number(forecastSummary.start_price ?? forecastSummary.startPrice),
          endPrice: number(forecastSummary.end_price ?? forecastSummary.endPrice),
          change: number(forecastSummary.change),
          changePercent: number(forecastSummary.change_percent ?? forecastSummary.changePercent),
          direction: trendDirection(forecastSummary.direction),
          flatThresholdPercent: number(
            forecastSummary.flat_threshold_percent ?? forecastSummary.flatThresholdPercent,
          ) ?? 0.2,
          lower80: number(forecastSummary.lower_80 ?? forecastSummary.lower80),
          upper80: number(forecastSummary.upper_80 ?? forecastSummary.upper80),
          trendSuggestion: trendSuggestion
            ? {
                direction: trendDirection(trendSuggestion.direction),
                matchingSessions: number(
                  trendSuggestion.matching_sessions ?? trendSuggestion.matchingSessions,
                ) ?? 0,
                upSessions: number(trendSuggestion.up_sessions ?? trendSuggestion.upSessions) ?? 0,
                downSessions: number(trendSuggestion.down_sessions ?? trendSuggestion.downSessions) ?? 0,
                flatSessions: number(trendSuggestion.flat_sessions ?? trendSuggestion.flatSessions) ?? 0,
                agreementPercent: number(
                  trendSuggestion.agreement_percent ?? trendSuggestion.agreementPercent,
                ) ?? 0,
              }
            : null,
        }
      : null,
    latestRun: latestRun
      ? {
          id: text(latestRun.id),
          batchId: text(latestRun.batch_id ?? latestRun.batchId),
          status: text(latestRun.status),
          asOfDate: text(latestRun.as_of_date ?? latestRun.asOfDate),
          targetDate: text(latestRun.target_date ?? latestRun.targetDate),
          datasetHash: text(latestRun.dataset_hash ?? latestRun.datasetHash),
          featureVersion: text(latestRun.feature_version ?? latestRun.featureVersion),
          modelVersion: text(latestRun.model_version ?? latestRun.modelVersion),
        }
      : null,
  };
}
