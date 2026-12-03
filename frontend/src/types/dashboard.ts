// Dashboard, market and replay payloads.
export type DashboardMode = "replay" | "live";

export type Benchmark = "brent" | "wti";

export type TrendDirection = "up" | "down" | "flat";

export interface TrendSuggestion {
  direction: TrendDirection | null;
  matchingSessions: number;
  upSessions: number;
  downSessions: number;
  flatSessions: number;
  agreementPercent: number;
}

export interface DashboardFilters {
  mode: DashboardMode;
  benchmark: Benchmark;
  from: string;
  to: string;
}

export interface DashboardMeta {
  mode: DashboardMode;
  benchmark: Benchmark;
  benchmarkLabel: string;
  currency: string;
  unit: string;
  source: string;
  updatedAt: string | null;
  asOfDate: string | null;
  batchId: string | null;
  dataFreshness: string | null;
}

export interface DashboardKpis {
  latestActual: number | null;
  ensembleForecast: number | null;
  forecastChangePercent: number | null;
  bestModel: string | null;
  bestModelMae: number | null;
}

export interface SeriesPoint {
  tradeDate: string;
  actual: number | null;
  wti: number | null;
  comparison: number | null;
  ridge: number | null;
  histGradientBoosting: number | null;
  mlp: number | null;
  ensemble: number | null;
  lower80: number | null;
  upper80: number | null;
  forecastChange: number | null;
  forecastChangePercent: number | null;
  forecastDirection: TrendDirection | null;
  isForecast: boolean;
}

export interface TimelineItem {
  session: number;
  targetDate: string;
  status: string;
  actual: number | null;
  ensemble: number | null;
  change: number | null;
  changePercent: number | null;
  direction: TrendDirection | null;
  error: number | null;
}

export interface ForecastSummary {
  horizon: number;
  startDate: string;
  endDate: string;
  startPrice: number | null;
  endPrice: number | null;
  change: number | null;
  changePercent: number | null;
  direction: TrendDirection | null;
  flatThresholdPercent: number;
  lower80: number | null;
  upper80: number | null;
  trendSuggestion: TrendSuggestion | null;
}

export interface ModelMetric {
  modelName: string;
  window: string;
  mae: number | null;
  rmse: number | null;
  directionalAccuracy: number | null;
  skillVsNaive: number | null;
  observations: number;
}

export interface LatestRun {
  id: string;
  batchId: string;
  status: string;
  asOfDate: string;
  targetDate: string;
  datasetHash: string;
  featureVersion: string;
  modelVersion: string;
}

export interface DashboardData {
  meta: DashboardMeta;
  kpis: DashboardKpis;
  series: SeriesPoint[];
  timeline: TimelineItem[];
  metrics: ModelMetric[];
  forecastSummary: ForecastSummary | null;
  latestRun: LatestRun | null;
}

export interface ReplayResponse {
  batchId: string | null;
  status: string;
  message: string | null;
}

export interface LiveRefreshResponse {
  status: string;
  benchmark: Benchmark;
  refreshedAt: string | null;
  latestDates: Record<string, string | null>;
  ingestedRows: number;
  forecasts: Array<{ benchmark: Benchmark; runId: string | null; asOfDate: string | null; horizon: number }>;
  message: string | null;
}

export type FeatureDisplayGroup = "log_return_ma" | "momentum_volatility_technical" | "macro";
