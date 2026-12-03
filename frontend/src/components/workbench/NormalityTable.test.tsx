import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { NormalityTable } from "./NormalityTable";

const hypothesis = {
  h0: "Biến đặc trưng tuân theo phân phối chuẩn",
  h1: "Biến đặc trưng không tuân theo phân phối chuẩn",
};

function cells(name: string) {
  const row = screen.getByText(name).closest("tr");
  return Array.from(row?.querySelectorAll("td") ?? []).map((cell) => cell.textContent);
}

describe("NormalityTable", () => {
  it("kết luận theo p-value và giữ quy ước < 0,001", () => {
    render(
      <NormalityTable
        label="b.3. Kết quả kiểm định phân phối chuẩn của các biến đặc trưng"
        hypothesis={hypothesis}
        digits={4}
        rows={[
          {
            name: "ret",
            kolmogorovSmirnov: { statistic: 0.0631, df: 2194, pValue: 0.0000000482 },
            shapiroWilk: { statistic: 0.9322, df: 2194, pValue: 0.0000000000018, truncated: false },
          },
          {
            name: "ma5_over_ma20",
            kolmogorovSmirnov: { statistic: 0.0117, df: 2194, pValue: 0.92 },
            shapiroWilk: { statistic: 0.9993, df: 2194, pValue: 0.561 },
          },
          // Run cũ chưa lưu phần kiểm định: mọi ô để trống, không kết luận.
          {
            name: "macd_hist",
            kolmogorovSmirnov: { statistic: null, df: 0, pValue: null },
            shapiroWilk: { statistic: null, df: 0, pValue: null },
          },
        ]}
      />,
    );
    expect(cells("ret")).toEqual(["ret", "0,0631", "2194", "< 0,001", "0,9322", "2194", "< 0,001", "Bác bỏ H0 — không chuẩn"]);
    expect(cells("ma5_over_ma20")).toEqual(["ma5_over_ma20", "0,0117", "2194", "0,92", "0,9993", "2194", "0,561", "Chưa bác bỏ H0"]);
    expect(cells("macd_hist")).toEqual(["macd_hist", "—", "0", "—", "—", "0", "—", "—"]);
  });

  it("run cũ chưa có số liệu thì báo phải chạy lại thay vì dựng bảng rỗng", () => {
    render(
      <NormalityTable
        label="b.3. Kết quả kiểm định phân phối chuẩn của các biến đặc trưng"
        hypothesis={hypothesis}
        rows={[
          { name: "ret", kolmogorovSmirnov: { statistic: null, df: 0, pValue: null }, shapiroWilk: { statistic: null, df: 0, pValue: null } },
          { name: "macd", kolmogorovSmirnov: { statistic: null, df: 0, pValue: null }, shapiroWilk: { statistic: null, df: 0, pValue: null } },
        ]}
      />,
    );
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Tải ảnh PNG/ })).not.toBeInTheDocument();
    expect(screen.getByText(/Chạy lại huấn luyện/)).toBeInTheDocument();
  });

  it("in hai giả thuyết và cho tải bảng về dạng ảnh", () => {
    render(
      <NormalityTable
        label="b.3. Kết quả kiểm định phân phối chuẩn của các biến đặc trưng"
        hypothesis={hypothesis}
        rows={[{
          name: "ret",
          kolmogorovSmirnov: { statistic: 0.06, df: 10, pValue: 0.2 },
          shapiroWilk: { statistic: 0.99, df: 10, pValue: 0.3 },
        }]}
        note={<>Ghi chú Lilliefors.</>}
      />,
    );
    expect(screen.getByText(/Biến đặc trưng tuân theo phân phối chuẩn/)).toBeInTheDocument();
    expect(screen.getByText(/Biến đặc trưng không tuân theo phân phối chuẩn/)).toBeInTheDocument();
    expect(screen.getByText("Ghi chú Lilliefors.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Tải ảnh PNG: b\.3\./ })).toBeInTheDocument();
    // Hai cụm tiêu đề kiểm định nằm chung một hàng đầu bảng.
    const head = screen.getByRole("table").querySelector("thead");
    expect(within(head as HTMLElement).getByText("Kolmogorov–Smirnov")).toBeInTheDocument();
    expect(within(head as HTMLElement).getByText("Shapiro–Wilk")).toBeInTheDocument();
  });
});
