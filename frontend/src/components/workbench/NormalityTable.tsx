import type { ReactNode } from "react";
import type { WorkbenchNormalityTest } from "../../types/api";
import { TableFrame } from "../TableFrame";

export interface NormalityRow {
  /** Ký hiệu biến, in ở cột đầu. */
  name: string;
  kolmogorovSmirnov: WorkbenchNormalityTest;
  shapiroWilk: WorkbenchNormalityTest;
}

interface NormalityTableProps {
  /** Tiêu đề của ảnh xuất ra và tên tệp tải về. */
  label: string;
  hypothesis: { h0: string; h1: string };
  rows: NormalityRow[];
  /** Số chữ số thập phân của statistic và p-value. */
  digits?: number;
  /** Ghi chú in dưới bảng. */
  note?: ReactNode;
}

/**
 * Bảng kiểm định phân phối chuẩn: Kolmogorov–Smirnov và Shapiro–Wilk cạnh
 * nhau, kèm kết luận ở mức 5%.
 *
 * Dữ liệu gốc (a.3) và biến đặc trưng (b.3) đọc cùng một cách, nên hai mục
 * dùng chung bảng này thay vì chép lại quy ước p-value và câu kết luận.
 */
export function NormalityTable({ label, hypothesis, rows, digits = 3, note }: NormalityTableProps) {
  // Payload kiểm định được tính lúc huấn luyện rồi lưu theo run, nên run cũ
  // hơn tính năng này không có số nào cả: nói thẳng ra thay vì trải một bảng
  // toàn dấu gạch trông như lỗi.
  const measured = rows.some((row) => row.kolmogorovSmirnov.pValue != null || row.shapiroWilk.pValue != null);
  const number = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: digits });
  const num = (value: number | null) => (value == null ? "—" : number.format(value));
  // Quy ước báo cáo: dưới 0,001 ghi thành cận trên chứ không làm tròn về 0.
  const pValue = (value: number | null) => (value == null ? "—" : value < 0.001 ? "< 0,001" : number.format(value));

  if (!measured) {
    return (
      <p className="holdout-note">
        Run này được huấn luyện trước khi có bảng kiểm định nên chưa lưu số liệu. Chạy lại huấn luyện để backend tính
        Kolmogorov–Smirnov và Shapiro–Wilk rồi ghi kèm vào run mới.
      </p>
    );
  }

  return (
    <>
      <p className="hypothesis-note">
        <strong>H0:</strong> {hypothesis.h0}<br />
        <strong>H1:</strong> {hypothesis.h1}
      </p>
      <TableFrame label={label}>
        <table>
          <thead>
            <tr>
              <th rowSpan={2}>Biến</th>
              <th colSpan={3}>Kolmogorov–Smirnov</th>
              <th colSpan={3}>Shapiro–Wilk</th>
              <th rowSpan={2}>Kết luận ở mức 5%</th>
            </tr>
            <tr>
              <th>Statistic</th><th>df</th><th>P_value</th>
              <th>Statistic</th><th>df</th><th>P_value</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              // Shapiro–Wilk mạnh hơn trên mẫu vừa phải nên được ưu tiên; chỉ
              // khi nó không tính được mới đọc theo Kolmogorov–Smirnov.
              const p = row.shapiroWilk.pValue ?? row.kolmogorovSmirnov.pValue;
              return (
                <tr key={row.name}>
                  <td><code>{row.name}</code></td>
                  <td>{num(row.kolmogorovSmirnov.statistic)}</td>
                  <td>{row.kolmogorovSmirnov.df}</td>
                  <td>{pValue(row.kolmogorovSmirnov.pValue)}</td>
                  <td>{num(row.shapiroWilk.statistic)}</td>
                  <td>{row.shapiroWilk.df}</td>
                  <td>{pValue(row.shapiroWilk.pValue)}</td>
                  <td>{p == null ? "—" : p < 0.05 ? "Bác bỏ H0 — không chuẩn" : "Chưa bác bỏ H0"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </TableFrame>
      {note && <p className="holdout-note">{note}</p>}
    </>
  );
}
