import { BarChart } from "echarts/charts";
import { GridComponent, MarkLineComponent, TooltipComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { CollapsibleSection, CollapsibleSubsection } from "./CollapsibleSection";
import { NormalityTable } from "./NormalityTable";
import { TableFrame } from "../TableFrame";
import { CHART_TOOLTIP, ChartLegend, DistributionCard, distributionAxes, meanMedianMarkLine } from "./DistributionCard";
import type { WorkbenchRawAnalysis, WorkbenchRawVariable } from "../../types/api";

echarts.use([BarChart, GridComponent, MarkLineComponent, TooltipComponent, CanvasRenderer]);

const NUMBER = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 3 });

// Cột dựng từ xanh đậm lên nhạt để khối histogram nhẹ mắt hơn màu phẳng.
const BAR_FILL = {
  type: "linear", x: 0, y: 0, x2: 0, y2: 1,
  colorStops: [{ offset: 0, color: "#6f9ef5" }, { offset: 1, color: "#cadefb" }],
};

function num(value: number | null) {
  return value == null ? "—" : NUMBER.format(value);
}

function Histogram({ variable }: { variable: WorkbenchRawVariable }) {
  const { counts, binEdges } = variable.histogram;
  // Plot each bar at its bin centre so the mean/median markers line up with
  // the real value axis instead of a category index.
  const points = counts.map((count, index) => [(binEdges[index] + binEdges[index + 1]) / 2, count]);
  return (
    <DistributionCard
      name={variable.symbol}
      mean={variable.mean}
      median={variable.median}
      badge={variable.isTarget ? <em className="dist-target">mục tiêu</em> : undefined}
      ariaLabel={`Phân phối ${variable.symbol}`}
      height={200}
      option={counts.length === 0 ? null : {
        grid: { left: 54, right: 16, top: 24, bottom: 42 },
        tooltip: {
          ...CHART_TOOLTIP,
          formatter: (items: { value: [number, number] }[]) => {
            const point = items[0]?.value;
            if (!point) return "";
            return `Giá trị ≈ <strong>${NUMBER.format(point[0])}</strong><br/>Tần suất: <strong>${point[1]}</strong>`;
          },
        },
        ...distributionAxes("Tần suất"),
        series: [{
          type: "bar",
          data: points,
          barWidth: "98%",
          itemStyle: { color: BAR_FILL, borderRadius: [2, 2, 0, 0] },
          markLine: meanMedianMarkLine(variable.mean, variable.median),
        }],
      }}
    />
  );
}

export function RawDataAnalysis({ analysis }: { analysis: WorkbenchRawAnalysis }) {
  const variables = analysis.variables;
  const truncated = variables.some((item) => item.shapiroWilk.truncated);
  const hasSpread = variables.some((item) => item.symbol === "brent_wti_spread");
  return (
    <CollapsibleSection
      title="a. Thống kê mô tả và phân phối của dữ liệu gốc"
      detail="Các biến giá và biến thị trường trước khi tạo đặc trưng"
      badge={`${variables.length} biến`}
    >
      <CollapsibleSubsection title="a.1. Thống kê mô tả các biến giá và biến thị trường" note={`${variables.length} biến`}>
      <TableFrame label="a.1. Thống kê mô tả các biến giá và biến thị trường">
        <table>
          <thead>
            <tr>
              <th>Ký hiệu</th><th>Tên biến</th><th>N</th><th>Mean</th><th>Std</th>
              <th>Min</th><th>Median</th><th>Max</th><th>Skewness</th><th>Kurtosis</th>
            </tr>
          </thead>
          <tbody>
            {variables.map((item) => (
              <tr key={item.symbol} className={item.isTarget ? "best-row" : ""}>
                <td><code>{item.symbol}</code>{item.isTarget && <small> (mục tiêu)</small>}</td>
                <td>{item.label}</td>
                <td>{item.count}</td>
                <td>{num(item.mean)}</td>
                <td>{num(item.std)}</td>
                <td>{num(item.min)}</td>
                <td>{num(item.median)}</td>
                <td>{num(item.max)}</td>
                <td>{num(item.skewness)}</td>
                <td>{num(item.kurtosis)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableFrame>
      <p className="holdout-note">
        Kurtosis theo định nghĩa Fisher: phân phối chuẩn có Skewness và Kurtosis đều bằng 0.
        {hasSpread && (
          <> Chỉ mô tả benchmark dầu mục tiêu; benchmark còn lại chỉ dùng để tính <code>brent_wti_spread</code> nên
          không thống kê riêng.</>
        )}
      </p>
      </CollapsibleSubsection>

      <CollapsibleSubsection title="a.2. Biểu đồ mật độ phân phối" note={`${variables.length} biểu đồ`}>
        <ChartLegend />
        <div className="dist-grid">
          {variables.map((item) => <Histogram key={item.symbol} variable={item} />)}
        </div>
      </CollapsibleSubsection>

      <CollapsibleSubsection title="a.3. Kiểm định phân phối chuẩn của biến gốc">
        <NormalityTable
          label="a.3. Kiểm định phân phối chuẩn của biến gốc"
          hypothesis={analysis.hypothesis}
          rows={variables.map((item) => ({
            name: item.symbol,
            kolmogorovSmirnov: item.kolmogorovSmirnov,
            shapiroWilk: item.shapiroWilk,
          }))}
          note={<>
            Kolmogorov–Smirnov dùng tham số ước lượng từ chính mẫu (dạng Lilliefors), nên p-value mang tính tham khảo hơn là chính xác tuyệt đối.
            {truncated && " Shapiro–Wilk chỉ lấy 5000 quan sát gần nhất vì kiểm định này không còn tin cậy khi mẫu lớn hơn."}
          </>}
        />
      </CollapsibleSubsection>
    </CollapsibleSection>
  );
}
