// One completed run, as the UI reads it.

import type { WorkbenchFeatureAnalysis, WorkbenchRawAnalysis } from "./analysis";
import type { WorkbenchConfig } from "./config";
import type { WorkbenchField, WorkbenchPreview } from "./dataset";
import type { WorkbenchDiagnostics, WorkbenchMetric } from "./diagnostics";
import type { WorkbenchForecast, WorkbenchPriceHistoryPoint } from "./forecast";
import type { WorkbenchFeatureManifest } from "./manifest";
import type { WorkbenchSplitSummary } from "./split";

export interface WorkbenchRun {
  runId: string;
  datasetId: string;
  filename: string;
  status: string;
  dataCutoffTime: string;
  /** The model shown by default. A neutral display choice, never a ranking. */
  displayModel: string;
  /** Prose describing how the three models differ. It names no overall winner. */
  comparisonSummary: string;
  /** The same content as short labelled lines, for readable layout. */
  comparisonPoints: { label: string; text: string }[];
  config: WorkbenchConfig;
  /** Persisted upload summary used to restore the self-service workbench after reload. */
  datasetSummary: WorkbenchPreview | null;
  /** Source-column to canonical-field mapping restored from the run. */
  sourceMapping: Record<string, WorkbenchField | "">;
  metrics: WorkbenchMetric[];
  /** Chronological train/test holdout metrics (the test segment is never fit). */
  holdout: WorkbenchSplitSummary | null;
  forecasts: WorkbenchForecast[];
  warnings: string[];
  diagnostics?: WorkbenchDiagnostics | null;
  featureColumns: string[];
  priceHistory: WorkbenchPriceHistoryPoint[];
  featureManifest: WorkbenchFeatureManifest;
  /** Descriptive statistics, histograms and normality tests of the raw inputs. */
  rawAnalysis: WorkbenchRawAnalysis | null;
  /** Descriptive statistics, KDE, correlation and VIF of the engineered features. */
  featureAnalysis: WorkbenchFeatureAnalysis | null;
  isActive: boolean;
  activatedAt: string | null;
}
