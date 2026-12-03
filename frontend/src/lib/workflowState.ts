/**
 * How far the workbench session has got, derived from what it holds.
 *
 * Both the step bar and the badge in the shell read from here, so a screen can
 * never disagree with another about which step the user is on.
 */

import type { WorkflowProgressState } from "../components/workbench/WorkflowProgress";
import type { ProductWorkflowStatus } from "../components/AppShell";
import type { WorkbenchField, WorkbenchPreview, WorkbenchRun } from "../types/api";

/** A dataset is only usable once this many rows survive validation. */
const MIN_VALID_ROWS = 90;

export function isMappingReady(mapping: Record<string, WorkbenchField | "">): boolean {
  const mapped = Object.values(mapping).filter((value): value is WorkbenchField => Boolean(value));
  return mapped.includes("date")
    && (mapped.includes("brent_close") || mapped.includes("wti_close"))
    // A canonical field may be claimed by one source column only.
    && new Set(mapped).size === mapped.length;
}

export interface WorkflowInput {
  preview: WorkbenchPreview | null;
  mapping: Record<string, WorkbenchField | "">;
  qualityReviewed: boolean;
  run: WorkbenchRun | null;
  activeRunId: string | null;
}

export function deriveWorkflowState({
  preview,
  mapping,
  qualityReviewed,
  run,
  activeRunId,
}: WorkflowInput): WorkflowProgressState {
  const qualityPassed = Boolean(
    preview && qualityReviewed && preview.quality.validRows >= MIN_VALID_ROWS && preview.quality.invalidDates === 0,
  );
  // A run only counts once it belongs to the dataset currently loaded.
  const runReady = Boolean(run && (!preview || run.datasetId === preview.datasetId));
  return {
    hasData: Boolean(preview),
    mappingReady: isMappingReady(mapping),
    qualityPassed,
    runReady,
    active: Boolean(runReady && run && activeRunId === run.runId),
  };
}

export function deriveWorkflowStatus(
  state: WorkflowProgressState,
  { training, failed }: { training: boolean; failed: boolean },
): ProductWorkflowStatus {
  if (training) return "training";
  if (failed) return "error";
  if (state.active) return "operational";
  if (state.runReady) return "awaiting";
  if (state.qualityPassed) return "verified";
  return "intake";
}
