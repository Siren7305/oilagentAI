import * as echarts from "echarts/core";
import { useEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { slug } from "../../lib/nodeImage";
import { ChartFrameToolbar } from "./ChartFrameToolbar";
import { HEIGHT_RANGE, WIDTH_RANGE, ZOOM_MAX, ZOOM_MIN, clampSize } from "./chartSizing";
import { zoomOption } from "./chartZoom";

export { zoomOption } from "./chartZoom";

/** Pixel ratio of the export, so the picture stays sharp inside a document. */
const EXPORT_PIXEL_RATIO = 3;
const FALLBACK_FILE_NAME = "bieu-do";

interface ChartFrameProps {
  /** Full ECharts option; `null` renders nothing. */
  option: Record<string, unknown> | null;
  /** Starting height in pixels, before the user stretches it. */
  height: number;
  /** Accessible name of the chart, also used for the exported file name. */
  label: string;
  /**
   * Starting width in pixels for a chart whose drawing has a fixed size of its
   * own (the correlation matrix). Left out, the box fills its container and
   * only the height follows the zoom.
   */
  naturalWidth?: number;
  /** Icon-only toolbar for small multiples, where the full row would dominate. */
  compact?: boolean;
}

/**
 * Chart wrapper with zoom, free stretching, fullscreen and a high-resolution
 * PNG export — the report charts end up in a thesis, where a plain screen
 * capture of the default box comes out too small to read.
 */
export function ChartFrame({ option, height, label, naturalWidth, compact = false }: ChartFrameProps) {
  const frameRef = useRef<HTMLDivElement>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  const hostRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);
  const [zoom, setZoom] = useState(1);
  const [width, setWidth] = useState<number | null>(naturalWidth ?? null);
  const [boxHeight, setBoxHeight] = useState(height);
  const [fullscreen, setFullscreen] = useState(false);

  const scaled = useMemo(() => (option == null ? null : zoomOption(option, zoom)), [option, zoom]);
  const hasOption = option != null;

  // Nothing is rendered while the option is missing, so the host only exists
  // once there is something to draw — hence the flag in the dependencies.
  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    if (typeof navigator !== "undefined" && /jsdom/i.test(navigator.userAgent) && host.clientWidth === 0) return;
    const chart = echarts.init(host);
    chartRef.current = chart;
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(host);
    return () => {
      observer.disconnect();
      chart.dispose();
      chartRef.current = null;
    };
  }, [hasOption]);

  useEffect(() => {
    if (!chartRef.current || !scaled) return;
    chartRef.current.setOption(scaled, true);
  }, [scaled]);

  useEffect(() => {
    const onChange = () => setFullscreen(document.fullscreenElement === frameRef.current);
    document.addEventListener("fullscreenchange", onChange);
    return () => document.removeEventListener("fullscreenchange", onChange);
  }, []);

  /**
   * Grow or shrink one axis. The box also carries a native resize handle, so
   * measure what is on screen first and drop the dragged inline size, letting
   * the buttons continue from wherever the drag left off.
   */
  const resizeBy = (axis: "width" | "height", delta: number) => {
    const box = boxRef.current;
    if (!box) return;
    const measured = { width: box.offsetWidth, height: box.offsetHeight };
    const dragged = { width: box.style.width !== "", height: box.style.height !== "" };
    box.style.width = "";
    box.style.height = "";
    setWidth((current) =>
      axis === "width"
        ? clampSize(measured.width + delta, WIDTH_RANGE)
        : dragged.width ? clampSize(measured.width, WIDTH_RANGE) : current,
    );
    setBoxHeight((current) =>
      axis === "height"
        ? clampSize(measured.height + delta, HEIGHT_RANGE)
        : dragged.height ? clampSize(measured.height, HEIGHT_RANGE) : current,
    );
  };

  /**
   * Bigger type needs a bigger box, otherwise the labels start colliding. The
   * height always follows; the width only when it is pinned to pixels, so a
   * chart that fills its container keeps doing so.
   */
  const changeZoom = (delta: number) => {
    const next = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, Math.round((zoom + delta) * 100) / 100));
    if (next === zoom) return;
    const box = boxRef.current;
    if (box) {
      const measured = { width: box.offsetWidth, height: box.offsetHeight };
      const pinnedWidth = width != null || box.style.width !== "";
      box.style.height = "";
      setBoxHeight(clampSize((measured.height * next) / zoom, HEIGHT_RANGE));
      if (pinnedWidth) {
        box.style.width = "";
        setWidth(clampSize((measured.width * next) / zoom, WIDTH_RANGE));
      }
    }
    setZoom(next);
  };

  const reset = () => {
    const box = boxRef.current;
    if (box) {
      box.style.width = "";
      box.style.height = "";
    }
    setZoom(1);
    setWidth(naturalWidth ?? null);
    setBoxHeight(height);
  };

  const toggleFullscreen = () => {
    const frame = frameRef.current;
    if (!frame) return;
    if (document.fullscreenElement) {
      void document.exitFullscreen?.();
      return;
    }
    const request = frame.requestFullscreen?.bind(frame);
    if (request) void request().catch(() => undefined);
  };

  const downloadPng = () => {
    const chart = chartRef.current;
    if (!chart || typeof chart.getDataURL !== "function") return;
    const link = document.createElement("a");
    link.href = chart.getDataURL({ type: "png", pixelRatio: EXPORT_PIXEL_RATIO, backgroundColor: "#ffffff" });
    link.download = `${slug(label) || FALLBACK_FILE_NAME}.png`;
    link.click();
  };

  if (!option) return null;

  const boxStyle = {
    ...(width == null ? {} : { "--chart-w": `${width}px` }),
    "--chart-h": `${boxHeight}px`,
  } as CSSProperties;

  return (
    <div className={`chart-frame${compact ? " compact" : ""}`} ref={frameRef}>
      <ChartFrameToolbar
        label={label}
        zoom={zoom}
        fullscreen={fullscreen}
        compact={compact}
        onZoom={changeZoom}
        onResize={resizeBy}
        onToggleFullscreen={toggleFullscreen}
        onDownload={downloadPng}
        onReset={reset}
      />
      <div className="chart-frame-scroll">
        <div className="chart-frame-canvas" ref={boxRef} style={boxStyle} title="Kéo góc dưới bên phải để chỉnh kích thước tự do">
          <div className="chart-frame-host" ref={hostRef} role="img" aria-label={label} />
        </div>
      </div>
    </div>
  );
}
