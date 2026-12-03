import { describe, expect, it, vi } from "vitest";
import { activateWorkbenchRun, askGemini, confirmAgentAction, getAiIntegrations, getDashboard, getGeminiIntegration, normalizeDashboard, normalizeWorkbenchRun, startReplay, testAiIntegration, testGeminiIntegration, trainWorkbench, updateAiIntegration, updateGeminiIntegration } from "./api";
import { activeWorkbenchPayload, dashboardPayload } from "../test/fixtures";

describe("API adapters", () => {
  it("chuẩn hóa đầy đủ schema snake_case của dashboard", () => {
    const result = normalizeDashboard(dashboardPayload);
    expect(result.meta.benchmarkLabel).toBe("Brent");
    expect(result.kpis.ensembleForecast).toBe(68.15);
    expect(result.series[0].histGradientBoosting).toBe(67.9);
    expect(result.series[0].comparison).toBe(65.4);
    expect(result.timeline[0].targetDate).toBe("2026-06-29");
    expect(result.metrics[0]).toMatchObject({ modelName: "hist_gradient_boosting" });
    // Không mô hình nào được đánh dấu tốt nhất.
    expect(result.metrics.every((item) => !("isBest" in item))).toBe(true);
    expect(result.forecastSummary).toMatchObject({ horizon: 5, direction: "down", changePercent: -4.01 });
    expect(result.forecastSummary?.trendSuggestion).toEqual({
      direction: "down",
      matchingSessions: 3,
      upSessions: 1,
      downSessions: 3,
      flatSessions: 1,
      agreementPercent: 60,
    });
    expect(result.timeline[0]).toMatchObject({ direction: "up", changePercent: 0.42, error: 0.39 });
    expect(result.latestRun?.datasetHash).toBe("abc123");
  });

  it("gửi đúng query filter và giữ trạng thái rỗng", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({
      meta: { mode: "live", benchmark: "wti" },
      kpis: {}, series: [], timeline: [], metrics: [], latest_run: null,
    }), { status: 200, headers: { "Content-Type": "application/json" } }));

    const result = await getDashboard({ mode: "live", benchmark: "wti", from: "2026-01-01", to: "2026-01-31" });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/dashboard?mode=live&benchmark=wti&from=2026-01-01&to=2026-01-31",
      expect.objectContaining({ credentials: "same-origin" }),
    );
    expect(result.series).toEqual([]);
    expect(result.meta.benchmark).toBe("wti");
  });

  it("đổi metric tỷ lệ backend sang phần trăm kể cả skill nhỏ hơn -100%", () => {
    const payload = structuredClone(dashboardPayload);
    payload.metrics = [
      { model_name: "ridge", window: "validation", mae: 1, rmse: 1, directional_accuracy: 0.8, skill_vs_naive: 0.125, observations: 300 },
      { model_name: "mlp", window: "validation", mae: 1, rmse: 1, directional_accuracy: 0.5, skill_vs_naive: -2.9, observations: 300 },
    ];
    const result = normalizeDashboard(payload);
    expect(result.metrics[0]).toMatchObject({ directionalAccuracy: 80, skillVsNaive: 12.5 });
    expect(result.metrics[1]).toMatchObject({ directionalAccuracy: 50, skillVsNaive: -290 });
  });

  it("chuẩn hóa replay và phản hồi chat có citation", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(JSON.stringify({ batch_id: "batch-02", status: "queued" }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        answer: "Giá giảm theo dữ liệu mô hình.",
        report: [{ title: "Kết luận", content: "XGBoost dẫn đầu trên holdout." }],
        trace_id: "trace-2026",
        runtime: { route: "n8n_gemini", provider: "google_gemini", verified: true, contract_version: "oil-agent-agent-v1", model: "gemini-3.6-flash" },
        action: { action_id: "action-01", status: "awaiting_confirmation", source_run_id: "run-source", model_name: "xgboost", reason: "Điểm holdout cao nhất", confirmation_required: true },
        citations: [{ title: "Nguồn EIA", url: "https://www.eia.gov/" }],
        as_of: "2026-07-03",
        disclaimer: "Không phải tư vấn đầu tư.",
      }), { status: 200 }));

    expect(await startReplay()).toMatchObject({ batchId: "batch-02", status: "queued" });
    const response = await askGemini({ question: "Vì sao giá giảm?", mode: "replay", benchmark: "brent" });
    expect(response.citations[0].url).toBe("https://www.eia.gov/");
    expect(response.reportSections[0]).toEqual({ title: "Kết luận", content: "XGBoost dẫn đầu trên holdout." });
    expect(response.traceId).toBe("trace-2026");
    expect(response.runtime).toMatchObject({ route: "n8n_gemini", provider: "google_gemini", verified: true, contractVersion: "oil-agent-agent-v1" });
    expect(response.action).toMatchObject({ actionId: "action-01", status: "proposed", model: "xgboost", confirmationRequired: true });
    expect(JSON.parse(String(fetchMock.mock.calls[1][1]?.body))).toMatchObject({ question: "Vì sao giá giảm?", mode: "replay" });
  });

  it("ném ApiError với thông báo từ backend", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({ detail: "Nguồn EIA tạm thời không khả dụng" }), {
      status: 503,
      headers: { "Content-Type": "application/json" },
    }));
    await expect(getDashboard({ mode: "replay", benchmark: "brent", from: "", to: "" }))
      .rejects.toEqual(expect.objectContaining({ status: 503, message: "Nguồn EIA tạm thời không khả dụng" }));
  });

  it("gửi mapping/config đúng contract và chuẩn hóa kết quả workbench", async () => {
    const payload = {
      status: "completed",
      run_id: "run-01",
      dataset_id: "dataset-01",
      cutoff: "2026-07-31",
      display_model: "xgboost",
      display_model_is_default: false,
      model_ranking: null,
      config: {
        target: "brent",
        horizons: [1, 2, 3],
        evaluation_window: 20,
        train_ratio: 0.7,
        validation_ratio: 0.15,
        test_ratio: 0.15,
        probability_threshold: 0.6,
        enabled_features: ["wti_close"],
      },
      model_summary: [
        { model_name: "xgboost", directional_accuracy: 0.64, f1_score: 0.62, roc_auc: 0.67, accuracy: 0.64, observations: 60 },
      ],
      forecasts: [
        { horizon: 1, target_date: "2026-08-03", direction: "up", probability_up: 0.66, confidence: 0.32, model_name: "xgboost", model_probabilities: { logistic_regression: 0.55, xgboost: 0.66, lightgbm: 0.61 } },
      ],
      train_test_split: {
        train_rows: 160,
        test_rows: 40,
        train_ratio: 0.7,
        validation_ratio: 0.15,
        test_ratio: 0.15,
        train_partition_rows: 160,
        purged_rows: 1,
        target_field: "brent_close",
        comparison_horizon: 1,
        evidence_row_count: 1,
        all_test_rows_evaluated: true,
        comparison_rows: [{
          row_number: 1,
          horizon: 1,
          origin_date: "2026-07-30",
          target_date: "2026-07-31",
          origin_price: 70,
          actual_price: 71,
          actual_change_pct: 1.43,
          actual_direction: "up",
          models: { xgboost: { probability_up: 0.66, predicted_direction: "up", correct: true } },
        }],
        metrics: [
          { model_name: "xgboost", directional_accuracy: 0.95, f1_score: 0.94, accuracy: 0.95, observations: 40 },
        ],
      },
      warnings: [],
    };
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(payload), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }));

    const result = await trainWorkbench(
      "dataset-01",
      { Date: "date", Brent: "brent_close", WTI: "wti_close" },
      {
        target: "brent",
        horizon: 3,
        evaluationWindow: 20,
        trainRatio: 0.7,
        validationRatio: 0.15,
        testRatio: 0.15,
        signalThreshold: 0.6,
        selectionMode: "auto",
        selectedVariables: ["wti_close"],
        featureGroups: { price: true, technical: false, spread: true, market: false },
      },
    );
    const body = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(body.mapping).toEqual({ date: "Date", brent_close: "Brent", wti_close: "WTI" });
    expect(body.config).toMatchObject({
      horizons: [1, 2, 3],
      evaluation_window: 20,
      train_ratio: 0.7,
      validation_ratio: 0.15,
      probability_threshold: 0.6,
      model_override: null,
      enabled_features: ["wti_close"],
    });
    // The backend derives the test ratio, so the client must not send one.
    expect(body.config).not.toHaveProperty("test_ratio");
    // The fixed feature set is no longer negotiated by the client.
    expect(body.config).not.toHaveProperty("moving_average_windows");
    expect(body.config).not.toHaveProperty("use_rsi");
    expect(body.config).not.toHaveProperty("use_atr");
    expect(result).toMatchObject({
      displayModel: "xgboost",
      dataCutoffTime: "2026-07-31",
      config: { horizon: 3, evaluationWindow: 20, trainRatio: 0.7, validationRatio: 0.15, testRatio: 0.15, signalThreshold: 0.6 },
    });
    expect(result.metrics[0]).toMatchObject({ modelName: "xgboost", auc: 0.67 });
    expect(result.forecasts[0]).toMatchObject({ forecastDate: "2026-08-03", predictedDirection: "up", modelProbabilities: { logistic_regression: 0.55, xgboost: 0.66, lightgbm: 0.61 } });
    expect(result.holdout).toMatchObject({ trainRows: 160, testRows: 40, trainRatio: 0.7, validationRatio: 0.15, testRatio: 0.15, purgedRows: 1, evidenceRowCount: 1, allTestRowsEvaluated: true });
    expect(result.holdout?.metrics[0]).toMatchObject({ modelName: "xgboost", directionalAccuracy: 0.95 });
    expect(result.holdout?.comparisonRows[0]).toMatchObject({ originPrice: 70, actualPrice: 71, actualDirection: "up", models: { xgboost: { correct: true } } });
  });

  it("đọc horizon từ mảng horizons của backend", () => {
    const result = normalizeWorkbenchRun({
      run_id: "run-02",
      dataset_id: "dataset-02",
      display_model: "lightgbm",
      config: { target: "wti", horizons: [1], evaluation_window: 60, train_ratio: 0.8, validation_ratio: 0.12, test_ratio: 0.08 },
      model_summary: [],
      forecasts: [],
      warnings: [],
    });
    expect(result.config).toMatchObject({ target: "wti", horizon: 1, evaluationWindow: 60, trainRatio: 0.8, validationRatio: 0.12, testRatio: 0.08 });
  });

  it("chuẩn hóa giá từng mô hình, lịch sử giá và feature manifest có lineage", () => {
    const payload: Record<string, unknown> = structuredClone(activeWorkbenchPayload);
    payload.mapping = { date: "Date", brent_close: "Brent Close", wti_close: "WTI Close" };
    payload.dataset_summary = {
      dataset_id: payload.dataset_id,
      filename: "persisted-market.csv",
      row_count: 424,
      columns: ["Date", "Brent Close", "WTI Close"],
      suggested_mapping: { date: "Date", brent_close: "Brent Close", wti_close: "WTI Close" },
      preview: [{ Date: "2026-08-01", "Brent Close": 70.1, "WTI Close": 67.9 }],
      quality: { rows: 424, valid_rows: 424, missing_cells: 0, duplicate_dates: 0, invalid_dates: 0, warnings: [] },
      date_range: { from: "2025-01-01", to: "2026-08-01" },
    };
    const result = normalizeWorkbenchRun(payload);
    expect(result.priceHistory).toHaveLength(5);
    expect(result.forecasts[0].modelPrices.xgboost).toMatchObject({ expectedReturnPct: .6, lower80: 68.1 });
    expect(result.forecasts[0].modelPrices.xgboost.predictedPrice).toBeCloseTo(69.1, 6);
    expect(result.featureManifest).toMatchObject({
      targetField: "brent_close",
      engineeredFeatureCount: 4,
      selectedVariables: ["brent_close", "wti_close", "dxy_close"],
    });
    expect(result.featureManifest.mappedVariables).toContainEqual({ source: "WTI Close", field: "wti_close" });
    expect(result.featureManifest.topImportance[0]).toMatchObject({ feature: "momentum_5", modelName: "xgboost", horizon: 1 });
    expect(result.datasetSummary).toMatchObject({ filename: "persisted-market.csv", rowCount: 424, quality: { validRows: 424 } });
    expect(result.sourceMapping).toEqual({ Date: "date", "Brent Close": "brent_close", "WTI Close": "wti_close" });
  });

  it("xác nhận action với confirm=true và activate run qua endpoint công khai", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(JSON.stringify(activeWorkbenchPayload), { status: 200, headers: { "Content-Type": "application/json" } }))
      .mockResolvedValueOnce(new Response(JSON.stringify(activeWorkbenchPayload), { status: 200, headers: { "Content-Type": "application/json" } }));
    await confirmAgentAction("action-123");
    await activateWorkbenchRun("run-ml-2026");
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/agent/actions/action-123/confirm");
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual({ confirm: true });
    expect(fetchMock.mock.calls[1][0]).toBe("/api/v1/workbench/runs/run-ml-2026/activate");
  });

  it("đọc, cập nhật và kiểm tra Gemini credential mà chỉ nhận key đã che", async () => {
    const status = {
      provider: "google_gemini",
      route: "oil_agent_to_n8n_to_google_gemini",
      configured: true,
      status: "verified",
      api_key_hint: "••••••••1234",
      model: "gemini-3.6-flash",
      verified_at: "2026-08-08T07:30:00Z",
      last_error: null,
      can_configure: true,
    };
    const fetchMock = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(JSON.stringify(status), { status: 200, headers: { "Content-Type": "application/json" } }))
      .mockResolvedValueOnce(new Response(JSON.stringify(status), { status: 200, headers: { "Content-Type": "application/json" } }))
      .mockResolvedValueOnce(new Response(JSON.stringify(status), { status: 200, headers: { "Content-Type": "application/json" } }));

    expect(await getGeminiIntegration()).toMatchObject({ status: "verified", apiKeyHint: "••••••••1234", configured: true });
    await updateGeminiIntegration("gemini-secret-for-test");
    await testGeminiIntegration();

    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/integrations/gemini");
    expect(fetchMock.mock.calls[1][0]).toBe("/api/v1/integrations/gemini");
    expect(JSON.parse(String(fetchMock.mock.calls[1][1]?.body))).toEqual({ api_key: "gemini-secret-for-test" });
    expect(fetchMock.mock.calls[2][0]).toBe("/api/v1/integrations/gemini/test");
  });

  it("đọc danh sách và cài OpenAI/Groq vào đúng credential n8n", async () => {
    const providers = [
      { provider: "google_gemini", label: "Google Gemini", status: "verified", configured: true, model: "models/gemini-3.6-flash", route: "gemini", can_configure: true },
      { provider: "openai", label: "OpenAI", status: "verified", configured: true, model: "gpt-4.1-mini", route: "openai", can_configure: true },
      { provider: "groq", label: "Groq", status: "verified", configured: true, model: "openai/gpt-oss-120b", route: "groq", can_configure: true },
    ];
    const fetchMock = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(JSON.stringify({ providers }), { status: 200, headers: { "Content-Type": "application/json" } }))
      .mockResolvedValueOnce(new Response(JSON.stringify(providers[1]), { status: 200, headers: { "Content-Type": "application/json" } }))
      .mockResolvedValueOnce(new Response(JSON.stringify(providers[2]), { status: 200, headers: { "Content-Type": "application/json" } }));

    expect((await getAiIntegrations()).map((item) => item.provider)).toEqual(["google_gemini", "openai", "groq"]);
    await updateAiIntegration("openai", "openai-secret-for-test");
    await testAiIntegration("groq");

    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/integrations/ai");
    expect(fetchMock.mock.calls[1][0]).toBe("/api/v1/integrations/ai/openai");
    expect(JSON.parse(String(fetchMock.mock.calls[1][1]?.body))).toEqual({ api_key: "openai-secret-for-test" });
    expect(fetchMock.mock.calls[2][0]).toBe("/api/v1/integrations/ai/groq/test");
  });
});
