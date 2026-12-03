import { describe, expect, it } from "vitest";
import { normalizeFeatureAnalysis } from "./workbenchStatistics";

const payload = {
  computed_on: "features_before_winsorization_and_scaling",
  normality_hypothesis: {
    h0: "Biến đặc trưng tuân theo phân phối chuẩn",
    h1: "Biến đặc trưng không tuân theo phân phối chuẩn",
  },
  vif_thresholds: { safe: 5.0, severe: 10.0 },
  variables: [
    {
      name: "ret",
      group: "log_return_ma",
      count: 2194,
      min: -0.28, max: 0.19, mean: 0.0001, median: 0.0004, std: 0.0247,
      skewness: -0.71, kurtosis: 22.4, vif: 1.9,
      kde: { x: [0, 1], y: [0.2, 0.8] },
      normality: {
        kolmogorov_smirnov: { statistic: 0.0631, df: 2194, p_value: 4.82e-8, parameters_estimated_from_sample: true },
        shapiro_wilk: { statistic: 0.9322, df: 2194, p_value: 1.82e-30, truncated: false },
      },
    },
  ],
  correlation: { labels: ["ret"], values: [[1]] },
  collinear_features: [],
  collinear_correlation: null,
};

describe("normalizeFeatureAnalysis", () => {
  it("đọc phần kiểm định chuẩn và giả thuyết của biến đặc trưng", () => {
    const analysis = normalizeFeatureAnalysis(payload);
    expect(analysis?.hypothesis.h0).toBe("Biến đặc trưng tuân theo phân phối chuẩn");
    const ret = analysis?.variables[0];
    expect(ret?.kolmogorovSmirnov).toEqual({ statistic: 0.0631, df: 2194, pValue: 4.82e-8, truncated: false });
    expect(ret?.shapiroWilk).toEqual({ statistic: 0.9322, df: 2194, pValue: 1.82e-30, truncated: false });
  });

  it("run cũ chưa có phần kiểm định thì trả ô trống chứ không hỏng", () => {
    // Bản ghi lưu trước khi backend tính kiểm định cho biến đặc trưng.
    const older = { ...payload, normality_hypothesis: undefined, variables: [{ ...payload.variables[0], normality: undefined }] };
    const analysis = normalizeFeatureAnalysis(older);
    const ret = analysis?.variables[0];
    expect(ret?.name).toBe("ret");
    expect(ret?.kolmogorovSmirnov).toEqual({ statistic: null, df: 0, pValue: null, truncated: false });
    expect(ret?.shapiroWilk.pValue).toBeNull();
    // Vẫn có sẵn câu H0/H1 để mục b.3 không hiện dòng trống.
    expect(analysis?.hypothesis.h1).toBe("Biến đặc trưng không tuân theo phân phối chuẩn");
  });
});
