// Exploratory analysis of the raw inputs and of the generated features.

import type { FeatureDisplayGroup } from "../dashboard";

export interface WorkbenchNormalityTest {
  statistic: number | null;
  df: number;
  pValue: number | null;
  /** Shapiro-Wilk only: the sample was capped at 5000 rows. */
  truncated?: boolean;
}

export interface WorkbenchRawVariable {
  symbol: string;
  label: string;
  isTarget: boolean;
  count: number;
  mean: number | null;
  std: number | null;
  min: number | null;
  median: number | null;
  max: number | null;
  skewness: number | null;
  kurtosis: number | null;
  histogram: { counts: number[]; binEdges: number[] };
  kolmogorovSmirnov: WorkbenchNormalityTest;
  shapiroWilk: WorkbenchNormalityTest;
}

export interface WorkbenchRawAnalysis {
  variables: WorkbenchRawVariable[];
  hypothesis: { h0: string; h1: string };
}

export interface WorkbenchFeatureStat {
  name: string;
  group: FeatureDisplayGroup;
  count: number;
  min: number | null;
  max: number | null;
  mean: number | null;
  median: number | null;
  std: number | null;
  skewness: number | null;
  kurtosis: number | null;
  vif: number | null;
  kde: { x: number[]; y: number[] } | null;
  kolmogorovSmirnov: WorkbenchNormalityTest;
  shapiroWilk: WorkbenchNormalityTest;
}

export interface WorkbenchCorrelation {
  labels: string[];
  values: (number | null)[][];
}

export interface WorkbenchFeatureAnalysis {
  variables: WorkbenchFeatureStat[];
  hypothesis: { h0: string; h1: string };
  correlation: WorkbenchCorrelation;
  collinearFeatures: string[];
  collinearCorrelation: WorkbenchCorrelation | null;
  vifThresholds: { safe: number; severe: number };
}
