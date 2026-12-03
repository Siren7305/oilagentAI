import { BarChart, LineChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { describe, expect, it } from "vitest";
import { zoomOption } from "./ChartFrame";

echarts.use([BarChart, LineChart, GridComponent, LegendComponent, TooltipComponent, SVGRenderer]);

/** Rút gọn từ biểu đồ điều chỉnh tham số ở mục c. */
const option = {
  grid: { left: 62, right: 20, top: 46, bottom: 44 },
  legend: { top: 6, textStyle: { fontSize: 11 } },
  xAxis: { type: "category", data: ["100", "200"], name: "n_estimators", nameGap: 26 },
  yAxis: { type: "value", min: 0.5, max: 0.9 },
  series: [{
    name: "max_depth = 3",
    type: "line",
    symbolSize: 9,
    lineStyle: { width: 2, color: "#3b6fd4" },
    data: [0.62, { value: 0.71, symbolSize: 15, itemStyle: { borderWidth: 2 } }],
    label: { show: true, fontSize: 9, formatter: (item: { value: number }) => item.value.toFixed(3) },
  }, {
    // Dạng dữ liệu của đường ROC: cặp toạ độ lồng trong mảng.
    name: "Ngẫu nhiên",
    type: "line",
    showSymbol: false,
    data: [[0, 0], [1, 1]],
    lineStyle: { width: 1, type: "dashed", color: "#9aa0a6" },
  }],
};

/** Cỡ chữ của từng nhãn trong bản vẽ SVG, kèm nội dung nhãn. */
function renderLabels(factor: number) {
  const chart = echarts.init(null, null, { renderer: "svg", ssr: true, width: 700, height: 320 });
  chart.setOption(zoomOption(option, factor), true);
  const svg = chart.renderToSVGString();
  chart.dispose();
  return svg
    .split("\n")
    .filter((line) => line.includes("<text"))
    .map((line) => ({ size: Number(/font-size:(\d+(?:\.\d+)?)/.exec(line)?.[1]), text: /">([^<]*)<\/text>/.exec(line)?.[1] ?? "" }));
}

describe("zoomOption", () => {
  it("nhân các số đo pixel, giữ nguyên dữ liệu và option gốc", () => {
    const scaled = zoomOption(option, 2) as unknown as typeof option;
    expect(scaled.legend.textStyle.fontSize).toBe(22);
    expect(scaled.xAxis.nameGap).toBe(52);
    expect(scaled.grid.left).toBe(124);
    expect(scaled.series[0].symbolSize).toBe(18);
    expect(scaled.series[0].lineStyle.width).toBe(4);
    expect(typeof scaled.series[0].label?.formatter).toBe("function");
    // Trục và dữ liệu là giá trị thống kê, phóng to không được đụng vào.
    expect(scaled.yAxis.min).toBe(0.5);
    expect(scaled.yAxis.max).toBe(0.9);
    expect(scaled.series[0].data[0]).toBe(0.62);
    expect((scaled.series[0].data[1] as { value: number }).value).toBe(0.71);
    expect((scaled.series[0].data[1] as { symbolSize: number }).symbolSize).toBe(30);
    expect(scaled.series[1].data).toEqual([[0, 0], [1, 1]]);
    expect(scaled.series[1].lineStyle.width).toBe(2);
    expect(option.legend.textStyle.fontSize).toBe(11);
    expect(option.grid.left).toBe(62);
  });

  it("phóng to mọi chữ trên bản vẽ, kể cả nhãn dùng cỡ mặc định của ECharts", () => {
    const plain = renderLabels(1);
    const big = renderLabels(2);
    expect(plain).toHaveLength(big.length);
    expect(plain.map((label) => label.text)).toContain("n_estimators");
    // Nhãn trục không khai báo fontSize: vẫn phải to gấp đôi chứ không kẹt ở 12px.
    for (const [index, label] of plain.entries()) {
      expect(big[index].text).toBe(label.text);
      expect(big[index].size).toBeGreaterThan(label.size * 1.5);
    }
  });
});
