import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { BlockFrame, TableFrame } from "./TableFrame";

describe("TableFrame", () => {
  it("giữ nguyên bảng trong hộp cuộn và thêm nút tải ảnh riêng cho bảng đó", () => {
    const { container } = render(
      <TableFrame label="c.1. Hiệu suất mô hình tại T+5" className="table-scroll backtest-table-scroll">
        <table><tbody><tr><td>0,8821</td></tr></tbody></table>
      </TableFrame>,
    );
    const scroll = container.querySelector(".table-scroll");
    expect(scroll).toHaveClass("backtest-table-scroll");
    expect(scroll?.querySelector("table")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Tải ảnh PNG: c.1. Hiệu suất mô hình tại T+5" })).toBeInTheDocument();
  });

  it("báo lại bằng một dòng chữ khi trình duyệt không dựng được ảnh", async () => {
    const user = userEvent.setup();
    // jsdom không có canvas lẫn bố cục, đúng trường hợp trình duyệt từ chối
    // vẽ: nút phải nói ra chuyện đó chứ không im lặng hay ném lỗi.
    render(
      <TableFrame label="a.1. Thống kê mô tả">
        <table><tbody><tr><td>2086</td></tr></tbody></table>
      </TableFrame>,
    );
    await user.click(screen.getByRole("button", { name: /Tải ảnh PNG/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("không tạo được ảnh");
  });
});

describe("BlockFrame", () => {
  it("bọc cả khối kết quả để ma trận nhầm lẫn và báo cáo phân loại vào chung một ảnh", () => {
    const { container } = render(
      <BlockFrame label="Kết quả tổng hợp XGBoost tại T+5">
        <div className="result-block">
          <div className="confusion-grid" />
          <table className="report-table"><tbody><tr><td>0,8828</td></tr></tbody></table>
        </div>
      </BlockFrame>,
    );
    const block = container.querySelector(".result-block");
    expect(block?.querySelector(".confusion-grid")).toBeInTheDocument();
    expect(block?.querySelector("table.report-table")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Kết quả tổng hợp XGBoost tại T\+5/ })).toBeInTheDocument();
  });
});
