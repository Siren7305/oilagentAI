import { BarChart, LineChart } from "echarts/charts";
import { GridComponent, MarkLineComponent, TooltipComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useMemo } from "react";
import { ChartFrame } from "./ChartFrame";
import { CollapsibleSection, CollapsibleSubsection } from "./CollapsibleSection";
import { CorrelationHeatmap } from "./CorrelationHeatmap";
import { TableFrame } from "../TableFrame";
import { NormalityTable } from "./NormalityTable";
import {
  CHART_TOOLTIP,
  ChartLegend,
  DistributionCard,
  distributionAxes,
  meanMedianMarkLine,
} from "./DistributionCard";
import type { FeatureDisplayGroup, WorkbenchFeatureAnalysis, WorkbenchFeatureStat } from "../../types/api";

echarts.use([BarChart, LineChart, GridComponent, MarkLineComponent, TooltipComponent, CanvasRenderer]);

const NUMBER = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 4 });
const COMPACT = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });

// Vùng dưới đường mật độ nhạt dần xuống trục để không lấn hai đường tham chiếu.
const AREA_FILL = {
  type: "linear", x: 0, y: 0, x2: 0, y2: 1,
  colorStops: [
    { offset: 0, color: "rgba(91, 143, 249, 0.34)" },
    { offset: 1, color: "rgba(91, 143, 249, 0.03)" },
  ],
};

const GROUP_TITLES: Record<FeatureDisplayGroup, string> = {
  log_return_ma: "Phân phối mật độ các biến Log-return và MA",
  momentum_volatility_technical: "Phân phối mật độ các biến Momentum, Volatility và Chỉ báo kỹ thuật",
  macro: "Phân phối mật độ các biến vĩ mô",
};

const GROUP_ORDER: FeatureDisplayGroup[] = ["log_return_ma", "momentum_volatility_technical", "macro"];

function num(value: number | null) {
  return value == null ? "—" : NUMBER.format(value);
}

function vifText(value: number | null) {
  if (value == null) return "—";
  return value >= 1000 ? COMPACT.format(value) : NUMBER.format(value);
}

function vifClass(value: number | null, safe: number, severe: number) {
  if (value == null) return "";
  if (value >= severe) return "vif-severe";
  if (value >= safe) return "vif-warn";
  return "vif-safe";
}

function KdePlot({ variable }: { variable: WorkbenchFeatureStat }) {
  const kde = variable.kde;
  if (!kde) return null;
  return (
    <DistributionCard
      name={variable.name}
      mean={variable.mean}
      median={variable.median}
      ariaLabel={`Mật độ ${variable.name}`}
      height={186}
      option={{
        grid: { left: 52, right: 14, top: 24, bottom: 42 },
        tooltip: {
          ...CHART_TOOLTIP,
          formatter: (items: { value: [number, number] }[]) => {
            const point = items[0]?.value;
            if (!point) return "";
            return `Giá trị: <strong>${NUMBER.format(point[0])}</strong><br/>Mật độ: <strong>${NUMBER.format(point[1])}</strong>`;
          },
        },
        ...distributionAxes("Mật độ"),
        series: [{
          type: "line",
          smooth: true,
          showSymbol: false,
          data: kde.x.map((x, index) => [x, kde.y[index]]),
          lineStyle: { color: "#3b6fd4", width: 2 },
          areaStyle: { color: AREA_FILL },
          markLine: meanMedianMarkLine(variable.mean, variable.median),
        }],
      }}
    />
  );
}

function VifChart({ variables, safe, severe }: { variables: WorkbenchFeatureStat[]; safe: number; severe: number }) {
  const rows = variables.filter((item) => item.vif != null).sort((left, right) => (left.vif ?? 0) - (right.vif ?? 0));
  const option = useMemo(() => rows.length === 0 ? null : {
    grid: { left: 130, right: 90, top: 16, bottom: 40 },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    xAxis: { type: "value", name: "VIF (Variance Inflation Factor)", nameLocation: "middle", nameGap: 26 },
    yAxis: { type: "category", data: rows.map((item) => item.name), axisLabel: { fontSize: 10 } },
    series: [{
      type: "bar",
      data: rows.map((item) => ({
        value: item.vif,
        itemStyle: { color: (item.vif ?? 0) >= severe ? "#e5453a" : (item.vif ?? 0) >= safe ? "#f0a020" : "#2aa876" },
      })),
      label: { show: true, position: "right", fontSize: 10, formatter: (item: { value: number }) => vifText(item.value) },
    }],
  }, [rows, safe, severe]);
  const height = Math.max(320, rows.length * 22 + 70);
  return <ChartFrame option={option} height={height} label="VIF các biến đặc trưng" />;
}

export function FeatureAnalysisReport({ analysis }: { analysis: WorkbenchFeatureAnalysis }) {
  const { variables, vifThresholds } = analysis;
  const severeCount = variables.filter((item) => (item.vif ?? 0) >= vifThresholds.severe).length;
  const truncated = variables.some((item) => item.shapiroWilk.truncated);
  return (
    <CollapsibleSection
      title="b. Thống kê mô tả và phân phối của biến đặc trưng"
      detail="Mô tả, KDE, ma trận tương quan và VIF của bộ biến đưa vào mô hình"
      badge={`${variables.length} biến`}
    >
      <CollapsibleSubsection title="b.1. Thống kê mô tả các biến đặc trưng" note={`${variables.length} biến`}>
        <TableFrame label="b.1. Thống kê mô tả các biến đặc trưng">
          <table>
            <thead>
              <tr><th>Biến</th><th>Min</th><th>Max</th><th>Mean</th><th>Std</th><th>Skewness</th><th>Kurtosis</th><th>VIF</th></tr>
            </thead>
            <tbody>
              {variables.map((item) => (
                <tr key={item.name}>
                  <td><code>{item.name}</code></td>
                  <td>{num(item.min)}</td>
                  <td>{num(item.max)}</td>
                  <td>{num(item.mean)}</td>
                  <td>{num(item.std)}</td>
                  <td>{num(item.skewness)}</td>
                  <td>{num(item.kurtosis)}</td>
                  <td className={vifClass(item.vif, vifThresholds.safe, vifThresholds.severe)}>{vifText(item.vif)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableFrame>
        <p className="holdout-note">Tính trên bộ đặc trưng như lúc tạo ra, trước bước winsorize và chuẩn hóa, nên số liệu phản ánh đúng phân phối thật của từng biến.</p>
      </CollapsibleSubsection>

      <CollapsibleSubsection title="b.2. Biểu đồ mật độ (KDE) từng biến">
        <ChartLegend />
        {GROUP_ORDER.map((group) => {
          const rows = variables.filter((item) => item.group === group && item.kde);
          if (rows.length === 0) return null;
          return (
            <div key={group} className="kde-group">
              <h5>{GROUP_TITLES[group]} <span>{rows.length} biến</span></h5>
              <div className="dist-grid">{rows.map((item) => <KdePlot key={item.name} variable={item} />)}</div>
            </div>
          );
        })}
      </CollapsibleSubsection>

      <CollapsibleSubsection title="b.3. Kết quả kiểm định phân phối chuẩn của các biến đặc trưng" note={`${variables.length} biến`}>
        <NormalityTable
          label="b.3. Kết quả kiểm định phân phối chuẩn của các biến đặc trưng"
          hypothesis={analysis.hypothesis}
          digits={4}
          rows={variables.map((item) => ({
            name: item.name,
            kolmogorovSmirnov: item.kolmogorovSmirnov,
            shapiroWilk: item.shapiroWilk,
          }))}
          note={<>
            Kiểm định trên bộ đặc trưng như lúc tạo ra, trước winsorize và chuẩn hóa, nên đọc được đúng phân phối thật của
            từng biến. Kolmogorov–Smirnov dùng tham số ước lượng từ chính mẫu (dạng Lilliefors) nên p-value mang tính tham
            khảo hơn là chính xác tuyệt đối.{truncated && " Shapiro–Wilk chỉ lấy 5000 quan sát gần nhất vì kiểm định này không còn tin cậy khi mẫu lớn hơn."} Phần lớn
            đặc trưng là log-return và chỉ báo kỹ thuật có đuôi dày, nên việc bác bỏ H0 là kết quả dự kiến chứ không phải lỗi dữ liệu.
          </>}
        />
      </CollapsibleSubsection>

      <CollapsibleSubsection title="b.4. Ma trận tương quan các biến đặc trưng" note={`${analysis.correlation.labels.length} × ${analysis.correlation.labels.length}`}>
        <CorrelationHeatmap correlation={analysis.correlation} label="Ma trận tương quan các biến đặc trưng" />
      </CollapsibleSubsection>

      <CollapsibleSubsection title="b.5. VIF các biến đặc trưng" note={`${severeCount} biến nghiêm trọng`}>
        <p className="hypothesis-note">
          Ngưỡng đọc: <strong className="vif-safe">an toàn VIF &lt; {vifThresholds.safe}</strong> ·
          <strong className="vif-warn"> cần chú ý {vifThresholds.safe} ≤ VIF &lt; {vifThresholds.severe}</strong> ·
          <strong className="vif-severe"> nghiêm trọng VIF ≥ {vifThresholds.severe}</strong>.
        </p>
        <VifChart variables={variables} safe={vifThresholds.safe} severe={vifThresholds.severe} />
        <p className="holdout-note">
          VIF lấy từ đường chéo ma trận tương quan nghịch đảo. Bộ biến của nghiên cứu vốn cộng tuyến theo thiết kế
          (giá và chính trung bình trượt của nó), nên các giá trị rất lớn là điều dự kiến chứ không phải lỗi tính toán.
        </p>
      </CollapsibleSubsection>

      {analysis.collinearCorrelation && (
        <CollapsibleSubsection
          title={`b.6. Phụ lục: ma trận tương quan của các biến có VIF ≥ ${vifThresholds.safe}`}
          note={`${analysis.collinearFeatures.length} biến`}
        >
          <CorrelationHeatmap
            correlation={analysis.collinearCorrelation}
            label={`Ma trận tương quan các biến có VIF từ ${vifThresholds.safe} trở lên`}
          />
          <p className="holdout-note">{analysis.collinearFeatures.join(", ")}.</p>
        </CollapsibleSubsection>
      )}
    </CollapsibleSection>
  );
}
