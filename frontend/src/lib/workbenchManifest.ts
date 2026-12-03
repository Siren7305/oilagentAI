// Feature manifest: what was mapped, what was generated, what mattered most.

import type {
  WorkbenchDiagnostics,
  WorkbenchFeatureImportance,
  WorkbenchFeatureManifest,
  WorkbenchMappedVariable,
} from "../types/api";
import { array, nullableText, number, record, text } from "./coerce";

export function normalizeMappedVariables(value: unknown): WorkbenchMappedVariable[] {
  if (Array.isArray(value)) {
    return value.map((item) => {
      const row = record(item);
      return {
        source: text(row.source ?? row.source_column ?? row.sourceColumn),
        field: text(row.field ?? row.canonical_field ?? row.canonicalField ?? row.variable),
      };
    }).filter((item) => item.source || item.field);
  }
  return Object.entries(record(value)).map(([source, field]) => ({ source, field: text(field) })).filter((item) => item.field);
}

export function normalizeFeatureImportance(value: unknown): WorkbenchFeatureImportance[] {
  return array(value).flatMap((item) => {
    const row = record(item);
    const nested = array(row.features);
    if (nested.length > 0) {
      return nested.map((feature) => {
        const detail = record(feature);
        return {
          feature: text(detail.feature ?? detail.name),
          importance: number(detail.importance ?? detail.value) ?? 0,
          share: number(detail.share),
          modelName: nullableText(row.model_name ?? row.modelName),
          horizon: number(row.horizon),
        };
      }).filter((entry) => entry.feature);
    }
    return [{
      feature: text(row.feature ?? row.name),
      importance: number(row.importance ?? row.value) ?? 0,
      share: number(row.share),
      modelName: nullableText(row.model_name ?? row.modelName),
      horizon: number(row.horizon),
    }];
  }).filter((item) => item.feature);
}

export function normalizeFeatureManifest(
  value: unknown,
  featureColumns: string[],
  selectedVariables: string[],
  targetField: string,
  diagnostics: WorkbenchDiagnostics | null,
): WorkbenchFeatureManifest {
  const root = record(value);
  const engineeredFeatures = array(
    root.engineered_features ?? root.engineeredFeatures ?? root.generated_feature_columns ?? root.generatedFeatureColumns ?? root.feature_columns ?? root.featureColumns,
  ).map((item) => text(item)).filter(Boolean);
  const fallbackImportance = diagnostics?.horizons
    .flatMap((horizon) => horizon.models.flatMap((model) => model.featureImportance.map((item) => ({ ...item, modelName: model.modelName }))))
    .sort((left, right) => right.importance - left.importance)
    .slice(0, 12)
    .map((item) => ({ feature: item.feature, importance: item.importance, share: item.share, modelName: item.modelName, horizon: null })) ?? [];
  const topImportance = normalizeFeatureImportance(
    root.top_importances ?? root.topImportances ?? root.top_importance ?? root.topImportance ?? root.feature_importance ?? root.featureImportance,
  );
  const manifestSelected = array(root.selected_variables ?? root.selectedVariables ?? root.enabled_features ?? root.enabledFeatures)
    .map((item) => text(item)).filter(Boolean);
  const features = engineeredFeatures.length > 0 ? engineeredFeatures : featureColumns;
  return {
    targetField: text(root.target_field ?? root.targetField, targetField),
    mappedVariables: normalizeMappedVariables(root.mapped_variables ?? root.mappedVariables ?? root.source_mapping ?? root.sourceMapping ?? root.mapping),
    selectedVariables: manifestSelected.length > 0 ? manifestSelected : selectedVariables,
    engineeredFeatureCount: number(root.engineered_feature_count ?? root.engineeredFeatureCount ?? root.generated_feature_count ?? root.generatedFeatureCount ?? root.feature_count ?? root.featureCount) ?? features.length,
    engineeredFeatures: features,
    featureDefinitions: array(root.feature_definitions ?? root.featureDefinitions).map((item) => {
      const definition = record(item);
      return {
        name: text(definition.name),
        group: text(definition.group, "other"),
        sourceFields: array(definition.source_fields ?? definition.sourceFields).map((field) => text(field)).filter(Boolean),
        lookbackSessions: number(definition.lookback_sessions ?? definition.lookbackSessions),
        formula: text(definition.formula),
        description: text(definition.description),
      };
    }).filter((item) => item.name),
    excludedVariables: array(root.excluded_variables ?? root.excludedVariables).map((item) => {
      const excluded = record(item);
      return {
        canonicalField: text(excluded.canonical_field ?? excluded.canonicalField),
        featureName: text(excluded.feature_name ?? excluded.featureName),
        label: text(excluded.label),
        reason: text(excluded.reason),
      };
    }).filter((item) => item.canonicalField),
    topImportance: topImportance.length > 0 ? topImportance : fallbackImportance,
  };
}
