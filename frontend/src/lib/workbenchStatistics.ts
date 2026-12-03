// Exploratory analysis of the raw variables and of the generated features.

import type {
  FeatureDisplayGroup,
  WorkbenchCorrelation,
  WorkbenchFeatureAnalysis,
  WorkbenchNormalityTest,
  WorkbenchRawAnalysis,
  WorkbenchRawVariable,
} from "../types/api";
import { array, boolean, number, record, text } from "./coerce";

export function normalizeNormalityTest(value: unknown): WorkbenchNormalityTest {
  const row = record(value);
  return {
    statistic: number(row.statistic),
    df: number(row.df) ?? 0,
    pValue: number(row.p_value ?? row.pValue),
    truncated: boolean(row.truncated),
  };
}

const CRUDE_PRICE = /^(brent|wti)_(close|high|low)$/;

/**
 * Bỏ giá của benchmark dầu không phải mục tiêu.
 *
 * WTI chỉ dùng để tính `brent_wti_spread` nên không thuộc phần mô tả dữ liệu
 * gốc; backend đã lọc từ nguồn, lọc thêm ở đây để những lần chạy lưu trước đó
 * cũng hiển thị đúng.
 */
function withoutSpreadOnlyCrude(rows: WorkbenchRawVariable[]): WorkbenchRawVariable[] {
  const target = rows.find((row) => row.isTarget && CRUDE_PRICE.test(row.symbol));
  if (!target) return rows;
  const benchmark = target.symbol.split("_")[0];
  return rows.filter((row) => !CRUDE_PRICE.test(row.symbol) || row.symbol.startsWith(`${benchmark}_`));
}

export function normalizeRawAnalysis(value: unknown): WorkbenchRawAnalysis | null {
  const root = record(value);
  const rows = array(root.variables);
  if (rows.length === 0) return null;
  const hypothesis = record(root.normality_hypothesis ?? root.normalityHypothesis);
  return {
    hypothesis: {
      h0: text(hypothesis.h0, "Dữ liệu tuân theo phân phối chuẩn"),
      h1: text(hypothesis.h1, "Dữ liệu không tuân theo phân phối chuẩn"),
    },
    variables: withoutSpreadOnlyCrude(rows.map((item) => {
      const row = record(item);
      const histogram = record(row.histogram);
      const normality = record(row.normality);
      return {
        symbol: text(row.symbol),
        label: text(row.label),
        isTarget: boolean(row.is_target ?? row.isTarget),
        count: number(row.count) ?? 0,
        mean: number(row.mean),
        std: number(row.std),
        min: number(row.min),
        median: number(row.median),
        max: number(row.max),
        skewness: number(row.skewness),
        kurtosis: number(row.kurtosis),
        histogram: {
          counts: array(histogram.counts).map((entry) => number(entry) ?? 0),
          binEdges: array(histogram.bin_edges ?? histogram.binEdges).map((entry) => number(entry) ?? 0),
        },
        kolmogorovSmirnov: normalizeNormalityTest(normality.kolmogorov_smirnov ?? normality.kolmogorovSmirnov),
        shapiroWilk: normalizeNormalityTest(normality.shapiro_wilk ?? normality.shapiroWilk),
      };
    }).filter((row) => row.symbol)),
  };
}

export function normalizeCorrelation(value: unknown): WorkbenchCorrelation {
  const root = record(value);
  return {
    labels: array(root.labels).map((item) => text(item)).filter(Boolean),
    values: array(root.values).map((row) => array(row).map((cell) => number(cell))),
  };
}

export function normalizeFeatureAnalysis(value: unknown): WorkbenchFeatureAnalysis | null {
  const root = record(value);
  const rows = array(root.variables);
  if (rows.length === 0) return null;
  const thresholds = record(root.vif_thresholds ?? root.vifThresholds);
  const collinearCorrelation = root.collinear_correlation ?? root.collinearCorrelation;
  const hypothesis = record(root.normality_hypothesis ?? root.normalityHypothesis);
  return {
    hypothesis: {
      h0: text(hypothesis.h0, "Biến đặc trưng tuân theo phân phối chuẩn"),
      h1: text(hypothesis.h1, "Biến đặc trưng không tuân theo phân phối chuẩn"),
    },
    vifThresholds: {
      safe: number(thresholds.safe) ?? 5,
      severe: number(thresholds.severe) ?? 10,
    },
    variables: rows.map((item) => {
      const row = record(item);
      const kde = record(row.kde);
      const xs = array(kde.x).map((entry) => number(entry) ?? 0);
      const ys = array(kde.y).map((entry) => number(entry) ?? 0);
      const group = text(row.group, "macro");
      // Run cũ chưa có phần kiểm định; normalizeNormalityTest trả về ô trống
      // nên bảng b.3 hiện dấu "—" thay vì vỡ.
      const normality = record(row.normality);
      return {
        name: text(row.name),
        group: (group === "log_return_ma" || group === "momentum_volatility_technical" ? group : "macro") as FeatureDisplayGroup,
        count: number(row.count) ?? 0,
        min: number(row.min),
        max: number(row.max),
        mean: number(row.mean),
        median: number(row.median),
        std: number(row.std),
        skewness: number(row.skewness),
        kurtosis: number(row.kurtosis),
        vif: number(row.vif),
        kde: xs.length > 0 && xs.length === ys.length ? { x: xs, y: ys } : null,
        kolmogorovSmirnov: normalizeNormalityTest(normality.kolmogorov_smirnov ?? normality.kolmogorovSmirnov),
        shapiroWilk: normalizeNormalityTest(normality.shapiro_wilk ?? normality.shapiroWilk),
      };
    }).filter((row) => row.name),
    correlation: normalizeCorrelation(root.correlation),
    collinearFeatures: array(root.collinear_features ?? root.collinearFeatures).map((item) => text(item)).filter(Boolean),
    collinearCorrelation: collinearCorrelation ? normalizeCorrelation(collinearCorrelation) : null,
  };
}
