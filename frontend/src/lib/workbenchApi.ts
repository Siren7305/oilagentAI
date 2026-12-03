// Workbench endpoints.

import type {
  Benchmark,
  WorkbenchConfig,
  WorkbenchRun,
} from "../types/api";
import { record, text } from "./coerce";
import { requestJson } from "./http";
import { normalizeWorkbenchRun } from "./workbenchForecast";

export async function trainWorkbench(
  datasetId: string,
  mapping: Record<string, string>,
  config: WorkbenchConfig,
): Promise<WorkbenchRun> {
  const canonicalToSource = Object.fromEntries(
    Object.entries(mapping)
      .filter(([, canonical]) => canonical)
      .map(([source, canonical]) => [canonical, source]),
  );
  // Only the cross-market factors are selectable; the three target-derived
  // groups are fixed by the research specification and always computed.
  const enabledFeatures = config.selectedVariables
    ?? ["sp500_close", "vix_close", "ovx_close", "dxy_close", "us10y_yield", "gold_close", "brent_wti_spread"];
  return normalizeWorkbenchRun(await requestJson("/api/v1/workbench/train", {
    method: "POST",
    body: JSON.stringify({
      dataset_id: datasetId,
      mapping: canonicalToSource,
      config: {
        target: config.target,
        horizons: Array.from({ length: config.horizon }, (_, index) => index + 1),
        evaluation_window: config.evaluationWindow,
        train_ratio: config.trainRatio,
        validation_ratio: config.validationRatio,
        // The backend derives the test ratio from the other two, so it is not
        // sent; posting a stale value would only trip the sum validator.
        probability_threshold: config.signalThreshold,
        enabled_features: enabledFeatures,
        model_override: config.selectionMode === "manual" ? config.selectedModel : null,
      },
    }),
  }));
}

export async function getActiveWorkbench(target: Benchmark, signal?: AbortSignal): Promise<WorkbenchRun | null> {
  const payload = await requestJson(`/api/v1/workbench/active?target=${encodeURIComponent(target)}`, { signal });
  const root = record(payload);
  if (text(root.status) === "empty" || !text(root.run_id ?? root.runId)) return null;
  return normalizeWorkbenchRun(root);
}

export async function activateWorkbenchRun(runId: string): Promise<WorkbenchRun> {
  const payload = await requestJson(`/api/v1/workbench/runs/${encodeURIComponent(runId)}/activate`, {
    method: "POST",
    body: "{}",
  });
  const root = record(payload);
  return normalizeWorkbenchRun(root.run ?? root.workbench_run ?? root.workbenchRun ?? payload);
}

export async function confirmAgentAction(actionId: string): Promise<WorkbenchRun> {
  const payload = await requestJson(`/api/v1/agent/actions/${encodeURIComponent(actionId)}/confirm`, {
    method: "POST",
    body: JSON.stringify({ confirm: true }),
  });
  const root = record(payload);
  return normalizeWorkbenchRun(root.run ?? root.result_run ?? root.resultRun ?? payload);
}

export function workbenchExportUrl(runId: string, format: "json" | "csv" | "html"): string {
  return `/api/v1/workbench/runs/${encodeURIComponent(runId)}/export?format=${format}`;
}
