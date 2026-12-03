import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { activeWorkbenchPayload, dashboardPayload } from "./test/fixtures";
import { jsonResponse, respondWith, setupAppTest } from "./test/appHarness";

vi.mock("echarts", () => ({
  init: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
}));

describe("Phiên làm việc workbench", () => {
  setupAppTest();

  it("hydrate run và cho AI Agent đọc biến/đặc trưng nhưng chưa tự gọi hoặc tự chạy", async () => {
    const user = userEvent.setup();
    render(<App />);
    expect((await screen.findAllByText("run-ml-2")).length).toBeGreaterThan(0);
    expect(screen.getByText(/AI Agent chỉ đọc, so sánh và đề xuất/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /AI Agent n8n \/ Đa mô hình/ }));
    expect(screen.getByRole("heading", { name: "AI Agent n8n / Đa mô hình", level: 1 })).toBeInTheDocument();
    expect(screen.getByText("Dấu vết biến & đặc trưng")).toBeInTheDocument();
    expect(screen.getByText("WTI Close")).toBeInTheDocument();
    expect(screen.getAllByText("momentum_5").length).toBeGreaterThan(0);
    expect(vi.mocked(globalThis.fetch).mock.calls.filter(([url]) => String(url) === "/api/v1/chat")).toHaveLength(0);
  });

  it("khôi phục dataset, mapping và cấu hình train/test của active run sau reload", async () => {
    const user = userEvent.setup();
    const persistedRun = {
      ...structuredClone(activeWorkbenchPayload),
      mapping: { date: "Date", brent_close: "Brent Close", wti_close: "WTI Close" },
      config: {
        ...structuredClone(activeWorkbenchPayload.config),
        train_ratio: 0.72,
        validation_ratio: 0.18,
        test_ratio: 0.1,
      },
      dataset_summary: {
        dataset_id: activeWorkbenchPayload.dataset_id,
        filename: "persisted-market.csv",
        row_count: 424,
        columns: ["Date", "Brent Close", "WTI Close"],
        suggested_mapping: { date: "Date", brent_close: "Brent Close", wti_close: "WTI Close" },
        preview: [{ Date: "2026-08-01", "Brent Close": 70.1, "WTI Close": 67.9 }],
        quality: { rows: 424, valid_rows: 424, missing_cells: 0, duplicate_dates: 0, invalid_dates: 0, warnings: [] },
        date_range: { from: "2025-01-01", to: "2026-08-01" },
      },
    };
    respondWith((url) => url.includes("/api/v1/workbench/active")
      ? jsonResponse(persistedRun)
      : jsonResponse(dashboardPayload));

    render(<App />);
    expect((await screen.findAllByText("run-ml-2")).length).toBeGreaterThan(0);
    await user.click(screen.getByRole("button", { name: /Nguồn & dữ liệu/ }));
    expect(screen.getByText("persisted-market.csv")).toBeInTheDocument();
    expect(screen.getByLabelText("Trường chuẩn cho Date")).toHaveValue("date");
    expect(screen.getByLabelText("Trường chuẩn cho WTI Close")).toHaveValue("wti_close");

    await user.click(screen.getByRole("button", { name: /Cấu hình mô hình/ }));
    expect(screen.getByLabelText("Tập train (%)")).toHaveValue("72");
    expect(screen.getByLabelText("Tập xác thực (%)")).toHaveValue("18");
    expect(screen.getByText(/72% train/)).toBeInTheDocument();
    expect(screen.getByText(/18% xác thực/)).toBeInTheDocument();
    expect(screen.getByText(/10% kiểm tra/)).toBeInTheDocument();
  });

  it("mở lại với run mới nhất chưa publish thì vẫn giữ bước xác nhận", async () => {
    const user = userEvent.setup();
    render(<App />);
    expect((await screen.findAllByText("run-ml-2")).length).toBeGreaterThan(0);
    expect(screen.getByText("Chờ xác nhận")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Huấn luyện & backtest/ }));
    expect(screen.getByRole("heading", { name: /Bước 4 · Xác nhận \/ publish/ })).toBeInTheDocument();
    expect(screen.queryByText("Run này đang được dùng trên Tổng quan.")).not.toBeInTheDocument();
  });

  it("mở lại với run đã publish thì không hỏi xác nhận lại", async () => {
    const user = userEvent.setup();
    respondWith((url) => url.includes("/api/v1/workbench/active")
      ? jsonResponse({
        ...structuredClone(activeWorkbenchPayload),
        publication: {
          status: "active",
          target: "brent",
          run_id: activeWorkbenchPayload.run_id,
          selected_model: "xgboost",
          published_at: "2026-07-04T02:00:00+00:00",
        },
      })
      : jsonResponse(dashboardPayload));

    render(<App />);
    expect((await screen.findAllByText("run-ml-2")).length).toBeGreaterThan(0);
    expect(screen.getByText("Đang vận hành")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Huấn luyện & backtest/ }));
    expect(screen.getByText("Run này đang được dùng trên Tổng quan.")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /Bước 4 · Xác nhận \/ publish/ })).not.toBeInTheDocument();
  });

  it("cho phép tải tệp, ánh xạ và đi tới cấu hình mô hình", async () => {
    const user = userEvent.setup();
    respondWith((url) => {
      if (url.includes("/api/v1/workbench/active")) return jsonResponse(activeWorkbenchPayload);
      if (url.includes("/api/v1/workbench/preview")) return jsonResponse({
        dataset_id: "dataset-2026",
        filename: "market.csv",
        row_count: 2086,
        columns: ["Date", "Brent Close", "WTI Close"],
        suggested_mapping: {
          date: "Date",
          brent_close: "Brent Close",
          wti_close: "WTI Close",
        },
        preview: [{ Date: "2026-05-01", "Brent Close": 63.12, "WTI Close": 59.87 }],
        quality: { rows: 2086, valid_rows: 2086, missing_cells: 0, duplicate_dates: 0, invalid_dates: 0, warnings: [] },
        date_range: { from: "2018-01-02", to: "2026-05-01" },
      });
      return jsonResponse(dashboardPayload);
    });

    render(<App />);
    await screen.findByRole("heading", { name: "Brent: mô hình xu hướng 5 phiên" });
    await user.click(screen.getByRole("button", { name: /Nguồn & dữ liệu/ }));
    expect(screen.getByRole("heading", { name: "Nguồn & dữ liệu" })).toBeInTheDocument();

    const file = new File(["Date,Brent Close,WTI Close\n2026-05-01,63.12,59.87"], "market.csv", { type: "text/csv" });
    await user.upload(screen.getByLabelText("Chọn tệp dữ liệu"), file);
    expect(await screen.findByText("2.086 dòng · 3 cột")).toBeInTheDocument();
    expect(screen.getByLabelText("Trường chuẩn cho Date")).toHaveValue("date");
    expect(screen.getByLabelText("Trường chuẩn cho Brent Close")).toHaveValue("brent_close");

    await user.click(screen.getByRole("button", { name: "Kiểm tra dữ liệu" }));
    expect(screen.getByRole("heading", { name: "Chất lượng dữ liệu" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Tiếp tục cấu hình mô hình" }));
    expect(screen.getByRole("heading", { name: "Thiết lập huấn luyện & kiểm tra" })).toBeInTheDocument();
    expect(screen.getAllByText("Logistic Regression").length).toBeGreaterThan(0);
    expect(screen.getAllByText("XGBoost").length).toBeGreaterThan(0);
    expect(screen.getAllByText("LightGBM").length).toBeGreaterThan(0);
    expect(screen.getByText("Nhân tố liên thị trường")).toBeInTheDocument();
    expect(screen.getAllByText("USD Index").length).toBeGreaterThan(0);

    const trainRatio = screen.getByLabelText("Tập train (%)");
    const validationRatio = screen.getByLabelText("Tập xác thực (%)");
    await user.clear(trainRatio);
    expect(trainRatio).toHaveValue("");
    expect(screen.getByText(/—% train/)).toBeInTheDocument();
    await user.type(trainRatio, "60");
    fireEvent.blur(trainRatio);
    expect(trainRatio).toHaveValue("60");
    await user.clear(validationRatio);
    await user.type(validationRatio, "20");
    fireEvent.blur(validationRatio);
    expect(validationRatio).toHaveValue("20");
    // The remaining share is the test partition and is shown, not entered.
    expect(screen.getByText(/20% kiểm tra/)).toBeInTheDocument();

    // Asking for more than 95% between train and validation leaves the test
    // partition below its floor, so validation is trimmed back.
    await user.clear(trainRatio);
    await user.type(trainRatio, "90");
    fireEvent.blur(trainRatio);
    expect(trainRatio).toHaveValue("90");
    expect(validationRatio).toHaveValue("5");
    expect(screen.getByRole("alert")).toHaveTextContent("Đã điều chỉnh");
  });

  it("khôi phục mặc định xoá sạch phiên làm việc chứ không giữ lại tệp đã tải", async () => {
    const user = userEvent.setup();
    const persistedRun = {
      ...structuredClone(activeWorkbenchPayload),
      mapping: { date: "Date", brent_close: "Brent Close" },
      dataset_summary: {
        dataset_id: activeWorkbenchPayload.dataset_id,
        filename: "test.csv",
        row_count: 424,
        columns: ["Date", "Brent Close"],
        suggested_mapping: { date: "Date", brent_close: "Brent Close" },
        preview: [{ Date: "2026-08-01", "Brent Close": 70.1 }],
        quality: { rows: 424, valid_rows: 424, missing_cells: 0, duplicate_dates: 0, invalid_dates: 0, warnings: [] },
        date_range: { from: "2025-01-01", to: "2026-08-01" },
      },
    };
    respondWith((url) => url.includes("/api/v1/workbench/active")
      ? jsonResponse(persistedRun)
      : jsonResponse(dashboardPayload));

    render(<App />);
    expect((await screen.findAllByText("run-ml-2")).length).toBeGreaterThan(0);
    await user.click(screen.getByRole("button", { name: /Cấu hình mô hình/ }));
    expect(screen.getByText("Nhân tố liên thị trường")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Khôi phục mặc định/ }));

    // Reset lands on the intake page with no file loaded.
    expect(await screen.findByRole("button", { name: "Chọn CSV hoặc XLSX" })).toBeInTheDocument();
    expect(screen.queryByText("test.csv")).not.toBeInTheDocument();
    // The uploaded file is gone from every workbench page, not just this one.
    await user.click(screen.getByRole("button", { name: /Cấu hình mô hình/ }));
    expect(screen.getByText("Chưa có dữ liệu làm việc")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Huấn luyện & backtest/ }));
    expect(screen.getByText("Chưa có lần chạy mô hình")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Dự báo 5 phiên/ }));
    expect(screen.getByText("Chưa có lần chạy mô hình")).toBeInTheDocument();
  });

  it("huấn luyện trên tệp vừa tải, không quay về dataset của run đã publish", async () => {
    const user = userEvent.setup();
    const publishedRun = {
      ...structuredClone(activeWorkbenchPayload),
      mapping: { date: "Date", brent_close: "Brent Close" },
      dataset_summary: {
        dataset_id: "dataset-cu",
        filename: "du-lieu-cu.csv",
        row_count: 2194,
        columns: ["Date", "Brent Close"],
        suggested_mapping: { date: "Date", brent_close: "Brent Close" },
        preview: [{ Date: "2026-08-01", "Brent Close": 70.1 }],
        quality: { rows: 2194, valid_rows: 2194, missing_cells: 0, duplicate_dates: 0, invalid_dates: 0, warnings: [] },
        date_range: { from: "2018-01-02", to: "2026-08-01" },
      },
    };
    const uploaded = {
      dataset_id: "dataset-moi",
      filename: "du-lieu-moi.xlsx",
      row_count: 2194,
      columns: ["Date", "Brent Close"],
      suggested_mapping: { date: "Date", brent_close: "Brent Close" },
      preview: [{ Date: "2026-05-29", "Brent Close": 92.88 }],
      quality: { rows: 2194, valid_rows: 2194, missing_cells: 0, duplicate_dates: 0, invalid_dates: 0, warnings: [] },
      date_range: { from: "2018-01-02", to: "2026-05-29" },
    };
    respondWith((url) => {
      if (url.includes("/api/v1/workbench/active")) return jsonResponse(publishedRun);
      if (url.includes("/api/v1/workbench/preview")) return jsonResponse(uploaded);
      if (url.includes("/api/v1/workbench/train")) {
        return jsonResponse({ ...structuredClone(activeWorkbenchPayload), dataset_id: "dataset-moi", filename: "du-lieu-moi.xlsx" });
      }
      return jsonResponse(dashboardPayload);
    });
    const callsTo = (path: string) => vi.mocked(globalThis.fetch).mock.calls.filter(([url]) => String(url).includes(path));

    render(<App />);
    expect((await screen.findAllByText("run-ml-2")).length).toBeGreaterThan(0);
    await user.click(screen.getByRole("button", { name: /Cấu hình mô hình/ }));
    await user.click(screen.getByRole("button", { name: /Khôi phục mặc định/ }));
    const restoreCalls = callsTo("/api/v1/workbench/active").length;

    // Tải tệp mới sau khi khôi phục mặc định: cờ "đã xoá phiên" tắt đi nên
    // effect khôi phục run đã publish chạy lại, và nó không được ghi đè tệp
    // vừa tải — nếu ghi đè thì lần huấn luyện sau chạy trên dữ liệu cũ.
    const file = new File(["Date,Brent Close\n2026-05-29,92.88"], "du-lieu-moi.xlsx");
    await user.upload(screen.getByLabelText("Chọn tệp dữ liệu"), file);
    expect(await screen.findByText("du-lieu-moi.xlsx")).toBeInTheDocument();
    await waitFor(() => expect(callsTo("/api/v1/workbench/active").length).toBeGreaterThan(restoreCalls));
    expect(screen.getByText("du-lieu-moi.xlsx")).toBeInTheDocument();
    expect(screen.queryByText("du-lieu-cu.csv")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Cấu hình mô hình/ }));
    await user.click(screen.getByRole("button", { name: /Chạy cả 3 mô hình/ }));
    await waitFor(() => expect(callsTo("/api/v1/workbench/train")).toHaveLength(1));
    expect(JSON.parse(String(callsTo("/api/v1/workbench/train")[0][1]?.body))).toMatchObject({ dataset_id: "dataset-moi" });
  });

  it("ô Trường chuẩn liệt kê đủ cột chuẩn, gồm cả OVX", async () => {
    const user = userEvent.setup();
    const persistedRun = {
      ...structuredClone(activeWorkbenchPayload),
      mapping: { date: "Date", brent_close: "Brent", ovx_close: "OVXCLS" },
      dataset_summary: {
        dataset_id: activeWorkbenchPayload.dataset_id,
        filename: "with-ovx.csv",
        row_count: 300,
        columns: ["Date", "Brent", "OVXCLS"],
        suggested_mapping: { date: "Date", brent_close: "Brent", ovx_close: "OVXCLS" },
        preview: [{ Date: "2026-08-01", Brent: 70.1, OVXCLS: 33.4 }],
        quality: { rows: 300, valid_rows: 300, missing_cells: 0, duplicate_dates: 0, invalid_dates: 0, warnings: [] },
        date_range: { from: "2025-01-01", to: "2026-08-01" },
      },
    };
    respondWith((url) => url.includes("/api/v1/workbench/active")
      ? jsonResponse(persistedRun)
      : jsonResponse(dashboardPayload));

    render(<App />);
    expect((await screen.findAllByText("run-ml-2")).length).toBeGreaterThan(0);
    await user.click(screen.getByRole("button", { name: /Nguồn & dữ liệu/ }));

    // The OVX column is auto-filled from the suggested mapping...
    const select = screen.getByLabelText("Trường chuẩn cho OVXCLS");
    expect(select).toHaveValue("ovx_close");
    // ...and OVX is selectable by hand, which needs a matching <option>.
    expect(screen.getAllByRole("option", { name: "OVX (biến động dầu)" }).length).toBeGreaterThan(0);
  });
});
