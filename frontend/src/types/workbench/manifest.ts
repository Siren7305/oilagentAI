// Feature lineage: what was mapped in, what was generated, what was left out.

export interface WorkbenchMappedVariable {
  source: string;
  field: string;
}

export interface WorkbenchFeatureImportance {
  feature: string;
  importance: number;
  share: number | null;
  modelName: string | null;
  horizon: number | null;
}

export interface WorkbenchFeatureDefinition {
  name: string;
  group: string;
  sourceFields: string[];
  lookbackSessions: number | null;
  formula: string;
  description: string;
}

export interface WorkbenchExcludedVariable {
  canonicalField: string;
  featureName: string;
  label: string;
  reason: string;
}

export interface WorkbenchFeatureManifest {
  targetField: string;
  mappedVariables: WorkbenchMappedVariable[];
  selectedVariables: string[];
  engineeredFeatureCount: number;
  engineeredFeatures: string[];
  featureDefinitions: WorkbenchFeatureDefinition[];
  excludedVariables: WorkbenchExcludedVariable[];
  topImportance: WorkbenchFeatureImportance[];
}
