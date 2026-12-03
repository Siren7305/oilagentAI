import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { activeWorkbenchPayload, dashboardPayload } from "./test/fixtures";
import { jsonResponse, respondWith, setupAppTest } from "./test/appHarness";

vi.mock("echarts", () => ({
  init: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
}));

describe("Tổng quan", () => {
  setupAppTest();

  it("hiển thị dữ liệu API và đổi các filter thật", async () => {
    const user = userEvent.setup();
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Brent: mô hình xu hướng 5 phiên" })).toBeInTheDocument();
    expect((await screen.findAllByText("68,68")).length).toBeGreaterThan(0);
    expect(await screen.findByRole("heading", { name: "Ba mô hình tính trực tiếp trên cùng một bộ dữ liệu" })).toBeInTheDocument();
    expect(screen.getAllByText("Logistic Regression").length).toBeGreaterThan(0);
    expect(screen.getAllByText("XGBoost").length).toBeGreaterThan(0);
    expect(screen.getAllByText("LightGBM").length).toBeGreaterThan(0);
    expect(screen.getByRole("heading", { name: /giá thực tế & dự báo 5 phiên/i })).toBeInTheDocument();
    expect(await screen.findByLabelText("Mô hình hiển thị")).toHaveValue("auto");
    expect(await screen.findByRole("table", { name: /Giá dự báo 5 phiên/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "AI Agent n8n / Đa mô hình" })).toBeInTheDocument();
    expect(screen.queryByText("Gradient Boosting")).not.toBeInTheDocument();
    expect(screen.queryByText("Ridge")).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Từ ngày"), { target: { value: "2026-07-01" } });
    await waitFor(() => expect(globalThis.fetch).toHaveBeenCalledWith(
      expect.stringContaining("from=2026-07-01"),
      expect.any(Object),
    ));

    await user.click(screen.getByRole("button", { name: "Live" }));
    await waitFor(() => expect(globalThis.fetch).toHaveBeenCalledWith(
      expect.stringContaining("mode=live"),
      expect.any(Object),
    ));
    const liveCall = vi.mocked(globalThis.fetch).mock.calls.find(([url]) => String(url).includes("mode=live"));
    expect(String(liveCall?.[0])).not.toContain("from=2026-07-01&to=2026-07-03");
    expect(screen.getByLabelText("Từ ngày")).not.toHaveValue("2026-07-01");
    expect(screen.getByLabelText("Đến ngày")).not.toHaveValue("2026-07-03");
    expect(screen.getByRole("heading", { name: "Brent: mô hình xu hướng 5 phiên" })).toBeInTheDocument();

    // The benchmark selector was removed; the dashboard follows the active
    // workbench run's target instead of an explicit user choice.
    expect(screen.queryByLabelText("Chuẩn so sánh")).not.toBeInTheDocument();
  });

  it("hiển thị empty state khi backend chưa có dữ liệu", async () => {
    respondWith((url) => url.includes("/api/v1/workbench/active")
      ? jsonResponse({ status: "empty", target: "brent" })
      : jsonResponse({ meta: { mode: "replay", benchmark: "brent", benchmark_label: "Brent" }, kpis: {}, series: [], timeline: [], metrics: [], latest_run: null }));
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Chưa có dữ liệu dự báo" })).toBeInTheDocument();
    expect(screen.queryByText("71.59")).not.toBeInTheDocument();
  });

  it("vẫn đưa active workbench run và giá dự báo lên Tổng quan khi dashboard chưa có chuỗi EIA", async () => {
    respondWith((url) => url.includes("/api/v1/workbench/active")
      ? jsonResponse(activeWorkbenchPayload)
      : jsonResponse({ meta: { mode: "replay", benchmark: "brent", benchmark_label: "Brent", unit: "USD/thùng" }, kpis: {}, series: [], timeline: [], metrics: [], latest_run: null }));
    render(<App />);

    expect(await screen.findByRole("img", { name: /Biểu đồ giá thực tế và giá dự báo 5 phiên/i })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Chưa có dữ liệu dự báo" })).not.toBeInTheDocument();
    expect(screen.getByRole("table", { name: /Giá dự báo 5 phiên/i })).toBeInTheDocument();
    expect(screen.getAllByText("3 mô hình").length).toBeGreaterThan(0);
  });

  it("không tạo giá giả khi run thiếu price projection và giữ nguồn EIA rõ ràng", async () => {
    const noPrice: Record<string, unknown> = structuredClone(activeWorkbenchPayload);
    delete noPrice.price_history;
    for (const forecast of noPrice.forecasts as Array<Record<string, unknown>>) {
      delete forecast.model_prices;
      delete forecast.predicted_price;
      delete forecast.lower_80;
      delete forecast.upper_80;
    }
    respondWith((url) => url.includes("/api/v1/workbench/active")
      ? jsonResponse(noPrice)
      : jsonResponse(dashboardPayload));
    render(<App />);
    expect(await screen.findByRole("heading", { level: 2, name: /Brent: giá EIA tham chiếu/i })).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: /Giá dự báo 5 phiên/i })).not.toBeInTheDocument();
    expect(screen.getByText(/không tự dựng giá/i)).toBeInTheDocument();
  });
});
