/**
 * The workbench session: the dataset in hand, its mapping, its configuration
 * and the run those produced.
 *
 * It lives above the pages because Tổng quan, Huấn luyện and the assistant all
 * read the same run, and because publishing or applying a run has to move the
 * user to another page.
 */

import { useEffect, useRef, useState } from "react";
import type { AppView } from "../components/AppShell";
import type { ForecastModelChoice } from "../components/ForecastChart";
import { activateWorkbenchRun, getActiveWorkbench, trainWorkbench } from "../lib/api";
import type {
  Benchmark,
  WorkbenchConfig,
  WorkbenchField,
  WorkbenchPreview,
  WorkbenchRun,
} from "../types/api";

const WORKBENCH_CLEARED_KEY = "oil-agent.workbench-cleared";

export const DEFAULT_WORKBENCH_CONFIG: WorkbenchConfig = {
  target: "brent",
  horizon: 5,
  evaluationWindow: 40,
  trainRatio: 0.7,
  validationRatio: 0.15,
  testRatio: 0.15,
  signalThreshold: 0.5,
  selectionMode: "auto",
  featureGroups: { price: true, technical: true, spread: true, market: true },
  selectedVariables: [],
};

/** Canonical inputs offered to the model once the upload has been mapped. */
const SELECTABLE_VARIABLES: WorkbenchField[] = [
  "brent_close",
  "wti_close",
  "dxy_close",
  "gold_close",
  "vix_close",
  "ovx_close",
  "sp500_close",
  "us10y_yield",
];

function variablesFor(mapping: Record<string, WorkbenchField | "">, target: string): string[] {
  const available = new Set(Object.values(mapping).filter(Boolean));
  const variables: string[] = SELECTABLE_VARIABLES
    .filter((field) => field !== `${target}_close` && available.has(field));
  if (available.has("brent_close") && available.has("wti_close")) variables.push("brent_wti_spread");
  return variables;
}

interface SessionOptions {
  benchmark: Benchmark;
  onTargetChange: (target: Benchmark) => void;
  onNavigate: (view: AppView) => void;
}

export function useWorkbenchSession({ benchmark, onTargetChange, onNavigate }: SessionOptions) {
  const [preview, setPreview] = useState<WorkbenchPreview | null>(null);
  const [mapping, setMapping] = useState<Record<string, WorkbenchField | "">>({});
  const [config, setConfig] = useState(DEFAULT_WORKBENCH_CONFIG);
  const [run, setRun] = useState<WorkbenchRun | null>(null);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [qualityReviewed, setQualityReviewed] = useState(false);
  const [training, setTraining] = useState(false);
  const [trainingError, setTrainingError] = useState<string | null>(null);
  const [activationBusy, setActivationBusy] = useState(false);
  const [activationError, setActivationError] = useState<string | null>(null);
  const [chartModelChoice, setChartModelChoice] = useState<ForecastModelChoice>("auto");
  const [compareAllModels, setCompareAllModels] = useState(false);
  // "Khôi phục mặc định" clears the whole workbench session. The flag is kept
  // in sessionStorage so the cleared state survives a reload of this tab
  // instead of being immediately refilled from the published run.
  const [cleared, setCleared] = useState(
    () => typeof window !== "undefined" && window.sessionStorage.getItem(WORKBENCH_CLEARED_KEY) === "1",
  );
  // Dataset that the user put into this session on purpose: a fresh upload, or
  // a run applied from the publish/Agent flow. While it is set, the restore
  // effect below must not pull the published run's dataset back in — that
  // effect also fires on a benchmark switch and right after an upload clears
  // the reset flag, and the published run can be days older than the upload.
  const sessionDatasetId = useRef<string | null>(null);

  useEffect(() => {
    if (cleared) return;
    const controller = new AbortController();
    void getActiveWorkbench(benchmark, controller.signal)
      .then((restored) => {
        // Never replace the dataset the user is working on with the published
        // one; otherwise training silently runs on the older data.
        if (sessionDatasetId.current) return;
        setRun(restored);
        // The backend now hands back the newest run, published or not, so the
        // publish gate must follow the run's own publication flag.
        setActiveRunId(restored?.isActive ? restored.runId : null);
        setChartModelChoice("auto");
        if (restored) setConfig(restored.config);
        if (restored?.datasetSummary) {
          setPreview(restored.datasetSummary);
          setMapping(
            Object.keys(restored.sourceMapping).length > 0
              ? restored.sourceMapping
              : restored.datasetSummary.suggestedMapping,
          );
          setQualityReviewed(true);
        }
      })
      .catch((reason) => {
        if (!(reason instanceof DOMException && reason.name === "AbortError")) {
          setTrainingError("Không thể tải run mô hình gần nhất.");
        }
      });
    return () => controller.abort();
  }, [benchmark, cleared]);

  const applyPreview = (next: WorkbenchPreview, nextMapping: Record<string, WorkbenchField | "">) => {
    sessionDatasetId.current = next.datasetId;
    setPreview(next);
    setMapping(nextMapping);
    setCleared(false);
    if (typeof window !== "undefined") window.sessionStorage.removeItem(WORKBENCH_CLEARED_KEY);
    setQualityReviewed(false);
    setTrainingError(null);
    setActivationError(null);
    setConfig((current) => ({ ...current, selectedVariables: variablesFor(nextMapping, current.target) }));
  };

  const changeMapping = (next: Record<string, WorkbenchField | "">) => {
    setMapping(next);
    setQualityReviewed(false);
  };

  const reset = () => {
    // Return every workbench page to its empty state. Nothing is deleted on
    // the server: the previously published run stays published.
    sessionDatasetId.current = null;
    setPreview(null);
    setMapping({});
    setConfig(DEFAULT_WORKBENCH_CONFIG);
    setRun(null);
    setActiveRunId(null);
    setQualityReviewed(false);
    setTrainingError(null);
    setActivationError(null);
    setChartModelChoice("auto");
    setCompareAllModels(false);
    setCleared(true);
    if (typeof window !== "undefined") window.sessionStorage.setItem(WORKBENCH_CLEARED_KEY, "1");
    onNavigate("data");
  };

  const hydrateAppliedRun = (applied: WorkbenchRun) => {
    setRun(applied);
    setActiveRunId(applied.runId);
    setConfig(applied.config);
    if (applied.datasetSummary) {
      sessionDatasetId.current = applied.datasetSummary.datasetId;
      setPreview(applied.datasetSummary);
      setMapping(
        Object.keys(applied.sourceMapping).length > 0
          ? applied.sourceMapping
          : applied.datasetSummary.suggestedMapping,
      );
      setQualityReviewed(true);
    }
    setChartModelChoice("auto");
    setCompareAllModels(false);
    setActivationError(null);
    if (benchmark !== applied.config.target) onTargetChange(applied.config.target);
    onNavigate("overview");
  };

  const activate = async (runId: string) => {
    if (activationBusy) return;
    setActivationBusy(true);
    setActivationError(null);
    try {
      hydrateAppliedRun(await activateWorkbenchRun(runId));
    } catch (reason) {
      setActivationError(reason instanceof Error ? reason.message : "Không thể publish run lên Tổng quan.");
    } finally {
      setActivationBusy(false);
    }
  };

  const startTraining = async (configOverride?: WorkbenchConfig) => {
    if (!preview) return;
    setTraining(true);
    setTrainingError(null);
    try {
      const result = await trainWorkbench(preview.datasetId, mapping, configOverride ?? config);
      setRun(result);
      setActiveRunId(null);
      setChartModelChoice("auto");
      setCompareAllModels(false);
      if (benchmark !== result.config.target) onTargetChange(result.config.target);
      onNavigate("training");
    } catch (reason) {
      setTrainingError(reason instanceof Error ? reason.message : "Không thể huấn luyện mô hình.");
    } finally {
      setTraining(false);
    }
  };

  return {
    preview,
    mapping,
    config,
    run,
    activeRunId,
    qualityReviewed,
    training,
    trainingError,
    activationBusy,
    activationError,
    chartModelChoice,
    compareAllModels,
    setConfig,
    setChartModelChoice,
    setCompareAllModels,
    markQualityReviewed: () => setQualityReviewed(true),
    applyPreview,
    changeMapping,
    reset,
    hydrateAppliedRun,
    activate,
    startTraining,
  };
}
