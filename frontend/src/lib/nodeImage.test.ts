import { describe, expect, it } from "vitest";
import { applyTextTransform, downloadNodeImage, isTransparent, paintNode, slug } from "./nodeImage";

describe("slug", () => {
  it("bỏ dấu tiếng Việt và mọi ký tự phân cách khỏi tên tệp", () => {
    expect(slug("a.1. Thống kê mô tả các biến giá và biến thị trường"))
      .toBe("a-1-thong-ke-mo-ta-cac-bien-gia-va-bien-thi-truong");
    expect(slug("Đối chiếu từng dòng tập kiểm tra — XGBoost (dòng 1–50)"))
      .toBe("doi-chieu-tung-dong-tap-kiem-tra-xgboost-dong-1-50");
    expect(slug("c.1. Hiệu suất mô hình tại T+5")).toBe("c-1-hieu-suat-mo-hinh-tai-t-5");
  });
});

describe("isTransparent", () => {
  it("chỉ coi là trong suốt khi alpha bằng 0", () => {
    expect(isTransparent("rgba(0, 0, 0, 0)")).toBe(true);
    expect(isTransparent("transparent")).toBe(true);
    expect(isTransparent("")).toBe(true);
    expect(isTransparent("rgb(237, 244, 255)")).toBe(false);
    expect(isTransparent("rgba(42, 168, 118, 0.22)")).toBe(false);
    // Ký pháp dấu gạch chéo của CSS Color 4 cũng phải đọc đúng phần alpha.
    expect(isTransparent("rgb(0 0 0 / 0)")).toBe(true);
    expect(isTransparent("rgb(0 0 0 / 0.5)")).toBe(false);
  });
});

describe("applyTextTransform", () => {
  it("viết hoa như CSS vì canvas chỉ vẽ đúng chuỗi được đưa vào", () => {
    expect(applyTextTransform("Kết quả mô hình", "uppercase")).toBe("KẾT QUẢ MÔ HÌNH");
    expect(applyTextTransform("Confusion Matrix", "lowercase")).toBe("confusion matrix");
    expect(applyTextTransform("hệ số hồi quy", "capitalize")).toBe("Hệ Số Hồi Quy");
    expect(applyTextTransform("giữ nguyên", "none")).toBe("giữ nguyên");
  });
});

describe("paintNode", () => {
  it("không dựng ảnh khi khối chưa có kích thước trên màn hình", async () => {
    // jsdom không bố cục nên mọi getBoundingClientRect đều bằng 0: đúng tình
    // huống của một mục đang thu gọn, và hàm phải trả về null thay vì ném lỗi.
    const table = document.createElement("table");
    document.body.appendChild(table);
    expect(await paintNode(table, { label: "bảng trống" })).toBeNull();
    expect(await downloadNodeImage(table, { label: "bảng trống" })).toBe(false);
    expect(await downloadNodeImage(null, { label: "bảng trống" })).toBe(false);
    table.remove();
  });
});
