import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { activeWorkbenchPayload, dashboardPayload } from "./test/fixtures";
import { jsonResponse, respondWith, setupAppTest } from "./test/appHarness";

vi.mock("echarts", () => ({
  init: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
}));

describe("AI Agent", () => {
  setupAppTest();

  it("render Markdown an toàn và lưu lịch sử chat qua lần làm mới", async () => {
    const user = userEvent.setup();
    respondWith((url) => {
      if (url.includes("/api/v1/workbench/active")) return jsonResponse(activeWorkbenchPayload);
      if (url === "/api/v1/chat") return jsonResponse({
        answer: "## Kết luận\n\n**XGBoost** đang *dẫn đầu*.\n\n- Đã đọc dữ liệu\n- Đã đọc đặc trưng\n\n> Chỉ để tham khảo.\n\n`run-01`\n\n<script>window.bad = true</script>",
        report: [],
        trace_id: "trace-markdown",
        runtime: { route: "n8n_gemini", provider: "google_gemini", verified: true, contract_version: "oil-agent-agent-v1", model: "gemini-3.6-flash" },
        citations: [],
        disclaimer: "Không phải tư vấn đầu tư.",
      });
      return jsonResponse(dashboardPayload);
    });

    render(<App />);
    await screen.findByRole("heading", { name: "AI Agent n8n / Đa mô hình" });
    await user.click(screen.getByRole("button", { name: "So sánh kết quả 3 mô hình" }));

    await screen.findByText(/Google Gemini thật qua n8n/);
    await waitFor(
      () => expect(screen.getAllByText("XGBoost", { selector: "strong" }).some((element) => element.closest(".assistant-markdown"))).toBe(true),
      { timeout: 5_000 },
    );
    expect(screen.getAllByText("dẫn đầu", { selector: "em" }).some((element) => element.closest(".assistant-markdown"))).toBe(true);
    expect(screen.getByText("Chỉ để tham khảo.", { selector: "blockquote *" })).toBeInTheDocument();
    expect(screen.getByText("run-01", { selector: "code" })).toBeInTheDocument();
    expect(screen.getByText(/Google Gemini thật qua n8n/)).toBeInTheDocument();
    expect(document.querySelector("script")).not.toBeInTheDocument();
    await waitFor(() => expect(window.localStorage.getItem("oil-agent-gemini-chat:v1")).toContain("So sánh kết quả 3 mô hình"));
    expect(window.sessionStorage.getItem("oil-agent-gemini-chat:v1")).toBeNull();
  });

  it("migrate lịch sử chat cũ từ sessionStorage sang localStorage", async () => {
    window.sessionStorage.setItem("oil-agent-gemini-chat:v1", JSON.stringify({
      version: 1,
      sessionId: "legacy-session",
      messages: [{ id: "legacy-message", role: "user", content: "Câu hỏi còn lại sau khi làm mới" }],
    }));
    render(<App />);
    expect(await screen.findByText("Câu hỏi còn lại sau khi làm mới")).toBeInTheDocument();
    await waitFor(() => expect(window.localStorage.getItem("oil-agent-gemini-chat:v1")).toContain("legacy-session"));
  });

  it("cấu hình và xác minh Gemini thật mà không lưu API key thô trên trình duyệt", async () => {
    const user = userEvent.setup();
    const integrationStatus = {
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
    respondWith((url) => {
      if (url.includes("/api/v1/workbench/active")) return jsonResponse(activeWorkbenchPayload);
      if (url === "/api/v1/integrations/ai") return jsonResponse({ providers: [integrationStatus] });
      if (url.includes("/api/v1/integrations/ai/google_gemini")) return jsonResponse(integrationStatus);
      return jsonResponse(dashboardPayload);
    });

    render(<App />);
    await screen.findByRole("heading", { name: "AI Agent n8n / Đa mô hình" });
    await user.click(screen.getByRole("button", { name: "Cấu hình API" }));
    expect(await screen.findByText("Đã xác minh Google Gemini thật qua n8n")).toBeInTheDocument();

    const keyInput = screen.getByLabelText("Google Gemini API key mới");
    await user.type(keyInput, "gemini-secret-browser-test");
    await user.click(screen.getByRole("button", { name: /Lưu, cài vào n8n & test/ }));
    await waitFor(() => expect(globalThis.fetch).toHaveBeenCalledWith(
      "/api/v1/integrations/ai/google_gemini",
      expect.objectContaining({ method: "PUT", body: JSON.stringify({ api_key: "gemini-secret-browser-test" }) }),
    ));
    expect(keyInput).toHaveValue("");
    expect(window.localStorage.getItem("oil-agent-gemini-chat:v1") ?? "").not.toContain("gemini-secret-browser-test");
    expect(window.sessionStorage.getItem("oil-agent-gemini-chat:v1") ?? "").not.toContain("gemini-secret-browser-test");

    await user.click(screen.getByRole("button", { name: /Test key đang lưu/ }));
    await waitFor(() => expect(globalThis.fetch).toHaveBeenCalledWith(
      "/api/v1/integrations/ai/google_gemini/test",
      expect.objectContaining({ method: "POST" }),
    ));
  });

  it("gửi Agent chỉ run/view id và xác nhận đề xuất trước khi cập nhật Tổng quan", async () => {
    const user = userEvent.setup();
    const appliedRun = structuredClone(activeWorkbenchPayload);
    appliedRun.run_id = "11111111-1111-4111-8111-111111111111";
    appliedRun.display_model = "lightgbm";
    respondWith((url) => {
      if (url.includes("/api/v1/workbench/active")) return jsonResponse(activeWorkbenchPayload);
      if (url === "/api/v1/chat") return jsonResponse({
        answer: "LightGBM cân bằng tốt giữa holdout và độ ổn định.",
        report: [{ title: "So sánh mô hình", content: "Đã đọc metric, biến đầu vào và đặc trưng của run." }],
        trace_id: "trace-agent-01",
        action: {
          action_id: "22222222-2222-4222-8222-222222222222",
          status: "awaiting_confirmation",
          source_run_id: activeWorkbenchPayload.run_id,
          model_name: "lightgbm",
          reason: "Cân bằng tốt trên holdout theo thời gian.",
          confirmation_required: true,
        },
        citations: [],
        disclaimer: "Không phải tư vấn đầu tư.",
      });
      if (url.includes("/api/v1/agent/actions/") && url.endsWith("/confirm")) return jsonResponse(appliedRun);
      return jsonResponse(dashboardPayload);
    });

    render(<App />);
    await screen.findByRole("heading", { name: "AI Agent n8n / Đa mô hình" });
    await user.click(screen.getByRole("button", { name: "Đề xuất mô hình để áp dụng" }));
    expect(await screen.findByText("Đề xuất có kiểm soát")).toBeInTheDocument();
    const chatCall = vi.mocked(globalThis.fetch).mock.calls.find(([url]) => String(url) === "/api/v1/chat");
    const chatBody = JSON.parse(String(chatCall?.[1]?.body));
    expect(chatBody.workbench_run_id).toBe(activeWorkbenchPayload.run_id);
    expect(chatBody.data_context).toEqual({ view_id: "run-01" });
    expect(chatBody.data_context).not.toHaveProperty("metrics");

    await user.click(screen.getByRole("button", { name: "Xác nhận áp dụng & chạy" }));
    await waitFor(() => expect(globalThis.fetch).toHaveBeenCalledWith(
      "/api/v1/agent/actions/22222222-2222-4222-8222-222222222222/confirm",
      expect.objectContaining({ method: "POST", body: JSON.stringify({ confirm: true }) }),
    ));
    expect((await screen.findAllByText("11111111")).length).toBeGreaterThan(0);
    expect(screen.getByText("Đang vận hành")).toBeInTheDocument();
  });

  it("gửi nguyên câu lệnh kịch bản khi bấm một hồ sơ rủi ro", async () => {
    const user = userEvent.setup();
    respondWith((url) => {
      if (url.includes("/api/v1/workbench/active")) return jsonResponse(activeWorkbenchPayload);
      if (url === "/api/v1/chat") return jsonResponse({
        answer: "Đề xuất Logistic Regression tại T+4.",
        citations: [],
        disclaimer: "Không phải tư vấn đầu tư.",
      });
      return jsonResponse(dashboardPayload);
    });

    render(<App />);
    await screen.findByRole("heading", { name: "AI Agent n8n / Đa mô hình" });
    await user.click(screen.getByRole("button", { name: /Phòng vệ rủi ro/ }));

    const chatCall = await waitFor(() => {
      const call = vi.mocked(globalThis.fetch).mock.calls.find(([url]) => String(url) === "/api/v1/chat");
      expect(call).toBeDefined();
      return call!;
    });
    // Mục đích và tầm dự báo phải đi kèm, nếu không trợ lý sẽ hỏi lại thay vì chốt.
    const question = JSON.parse(String(chatCall[1]?.body)).question;
    expect(question).toContain("phòng vệ rủi ro");
    expect(question).toContain("T+4");
  });
});
