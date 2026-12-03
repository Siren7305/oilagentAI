// Dashboard, replay and market-refresh endpoints.

import type {
  Benchmark,
  DashboardData,
  DashboardFilters,
  LiveRefreshResponse,
  ReplayResponse,
} from "../types/api";
import { array, nullableText, number, record, text } from "./coerce";
import { requestJson } from "./http";
import { normalizeDashboard } from "./normalizeDashboard";

export async function getDashboard(filters: DashboardFilters, signal?: AbortSignal): Promise<DashboardData> {
  const params = new URLSearchParams({
    mode: filters.mode,
    benchmark: filters.benchmark,
  });
  if (filters.from) params.set("from", filters.from);
  if (filters.to) params.set("to", filters.to);
  return normalizeDashboard(await requestJson(`/api/v1/dashboard?${params.toString()}`, { signal }));
}

export async function startReplay(): Promise<ReplayResponse> {
  const root = record(await requestJson("/api/v1/replay", { method: "POST", body: "{}" }));
  return {
    batchId: nullableText(root.batch_id ?? root.batchId),
    status: text(root.status, "queued"),
    message: nullableText(root.message),
  };
}

export async function refreshMarketData(benchmarks: Benchmark[] = ["brent"], lookbackDays = 7): Promise<LiveRefreshResponse> {
  const root = record(await requestJson("/api/v1/market/refresh", {
    method: "POST",
    body: JSON.stringify({ benchmarks, lookback_days: lookbackDays, run_forecast: true }),
  }));
  const forecasts = array(root.forecasts).map((item) => {
    const forecast = record(item);
    const benchmark = text(forecast.benchmark, "brent");
    return {
      benchmark: (benchmark === "wti" ? "wti" : "brent") as Benchmark,
      runId: nullableText(forecast.run_id ?? forecast.runId),
      asOfDate: nullableText(forecast.as_of_date ?? forecast.asOfDate),
      horizon: number(forecast.horizon) ?? 5,
    };
  });
  const ingest = record(root.ingest);
  const latestDates = record(root.latest_dates ?? root.latestDates);
  return {
    status: text(root.status, "completed"),
    benchmark: benchmarks[0] ?? "brent",
    refreshedAt: nullableText(root.fetched_at ?? root.fetchedAt),
    latestDates: Object.fromEntries(Object.entries(latestDates).map(([key, value]) => [key, nullableText(value)])),
    ingestedRows: number(ingest.rows ?? ingest.new_rows ?? ingest.newRows ?? ingest.ingested_rows ?? ingest.ingestedRows) ?? 0,
    forecasts,
    message: nullableText(root.message ?? root.detail),
  };
}
