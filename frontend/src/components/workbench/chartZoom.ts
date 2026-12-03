/**
 * Scaling an ECharts option so zooming enlarges the drawing, not just its box.
 *
 * ECharts sizes text and markers in fixed pixels, so a bigger container on its
 * own only makes the type look smaller. These helpers produce a zoomed copy of
 * the option; the source object is never touched.
 */

/** Pixel lengths that must grow with the zoom factor wherever they appear. */
const SCALED_KEYS = new Set(["fontSize", "symbolSize", "nameGap", "itemWidth", "itemHeight", "itemGap"]);

/** Pixel lengths that are only safe to scale inside a known parent object. */
const SCALED_INSIDE: Record<string, string[]> = {
  // Ma trận tương quan khoá cỡ ô bằng grid.width/height, nên hai khoá đó cũng
  // phải nhân lên thì phóng to mới thật sự làm ô vuông to ra.
  grid: ["left", "right", "top", "bottom", "width", "height"],
  legend: ["top", "bottom", "left", "right"],
  visualMap: ["left", "right", "top", "bottom", "itemWidth", "itemHeight"],
  lineStyle: ["width"],
  itemStyle: ["borderWidth"],
};

function scaleOption(value: unknown, factor: number, key?: string, parent?: string): unknown {
  if (typeof value === "number") {
    const scalable = SCALED_KEYS.has(key ?? "") || (parent != null && SCALED_INSIDE[parent]?.includes(key ?? ""));
    return scalable ? Math.round(value * factor * 100) / 100 : value;
  }
  if (Array.isArray(value)) return value.map((item) => scaleOption(item, factor, key, parent));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).map(([childKey, child]) => [
        childKey,
        scaleOption(child, factor, childKey, key),
      ]),
    );
  }
  return value;
}

/**
 * Text the option never mentions keeps ECharts' own 12px default and would be
 * left behind by the pass above, so write the default in explicitly — already
 * multiplied — everywhere a chart puts type on screen.
 */
function withTextDefaults(option: Record<string, unknown>, factor: number) {
  const fill = (owner: unknown, key: string, base: number) => {
    if (owner == null || typeof owner !== "object") return;
    const host = owner as Record<string, unknown>;
    host[key] ??= {};
    const style = host[key];
    if (style !== null && typeof style === "object" && (style as Record<string, unknown>).fontSize == null) {
      (style as Record<string, unknown>).fontSize = Math.round(base * factor);
    }
  };
  for (const axisKey of ["xAxis", "yAxis"]) {
    const axes = option[axisKey];
    for (const axis of Array.isArray(axes) ? axes : [axes]) {
      fill(axis, "axisLabel", 12);
      fill(axis, "nameTextStyle", 12);
    }
  }
  fill(option, "textStyle", 12);
  fill(option.legend, "textStyle", 12);
  fill(option.tooltip, "textStyle", 14);
  fill(option.title, "textStyle", 18);
  for (const entry of Array.isArray(option.series) ? option.series : [option.series]) {
    if (entry !== null && typeof entry === "object" && (entry as Record<string, unknown>).label != null) {
      fill(entry, "label", 12);
    }
  }
  return option;
}

/** Zoomed copy of the option; the source object is never touched. */
export function zoomOption(option: Record<string, unknown>, factor: number) {
  return withTextDefaults(scaleOption(option, factor) as Record<string, unknown>, factor);
}
