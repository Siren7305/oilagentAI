import { Download, Maximize2, Minimize2, Minus, Plus, RotateCcw } from "lucide-react";
import { HEIGHT_STEP, WIDTH_STEP, ZOOM_MAX, ZOOM_MIN, ZOOM_STEP } from "./chartSizing";

interface ChartFrameToolbarProps {
  label: string;
  zoom: number;
  fullscreen: boolean;
  /** Icon-only row for small multiples, where the labelled buttons dominate. */
  compact: boolean;
  onZoom: (delta: number) => void;
  onResize: (axis: "width" | "height", delta: number) => void;
  onToggleFullscreen: () => void;
  onDownload: () => void;
  onReset: () => void;
}

export function ChartFrameToolbar({
  label,
  zoom,
  fullscreen,
  compact,
  onZoom,
  onResize,
  onToggleFullscreen,
  onDownload,
  onReset,
}: ChartFrameToolbarProps) {
  return (
    <div className="chart-frame-tools" role="group" aria-label={`Tuỳ chỉnh kích thước: ${label}`}>
      <span className="chart-frame-group">
        <span>Phóng</span>
        <button type="button" className="step" aria-label="Thu nhỏ biểu đồ" onClick={() => onZoom(-ZOOM_STEP)} disabled={zoom <= ZOOM_MIN}>
          <Minus size={13} aria-hidden="true" />
        </button>
        <b>{Math.round(zoom * 100)}%</b>
        <button type="button" className="step" aria-label="Phóng to biểu đồ" onClick={() => onZoom(ZOOM_STEP)} disabled={zoom >= ZOOM_MAX}>
          <Plus size={13} aria-hidden="true" />
        </button>
      </span>
      {!compact && (
        <>
          <span className="chart-frame-group">
            <span>Ngang</span>
            <button type="button" className="step" aria-label="Thu hẹp biểu đồ" onClick={() => onResize("width", -WIDTH_STEP)}>
              <Minus size={13} aria-hidden="true" />
            </button>
            <button type="button" className="step" aria-label="Kéo rộng biểu đồ" onClick={() => onResize("width", WIDTH_STEP)}>
              <Plus size={13} aria-hidden="true" />
            </button>
          </span>
          <span className="chart-frame-group">
            <span>Dọc</span>
            <button type="button" className="step" aria-label="Giảm chiều cao biểu đồ" onClick={() => onResize("height", -HEIGHT_STEP)}>
              <Minus size={13} aria-hidden="true" />
            </button>
            <button type="button" className="step" aria-label="Tăng chiều cao biểu đồ" onClick={() => onResize("height", HEIGHT_STEP)}>
              <Plus size={13} aria-hidden="true" />
            </button>
          </span>
        </>
      )}
      <button
        type="button"
        className="action"
        onClick={onToggleFullscreen}
        aria-label={`${fullscreen ? "Thoát toàn màn hình" : "Toàn màn hình"}: ${label}`}
        title={`Toàn màn hình: ${label}`}
      >
        {fullscreen ? <Minimize2 size={13} aria-hidden="true" /> : <Maximize2 size={13} aria-hidden="true" />}
        {!compact && (fullscreen ? "Thoát toàn màn hình" : "Toàn màn hình")}
      </button>
      <button type="button" className="action" onClick={onDownload} aria-label={`Tải PNG nét cao: ${label}`} title={`Tải PNG nét cao: ${label}`}>
        <Download size={13} aria-hidden="true" />
        {!compact && "Tải PNG nét cao"}
      </button>
      <button type="button" className="action" onClick={onReset} aria-label="Đặt lại kích thước" title="Đặt lại kích thước">
        <RotateCcw size={13} aria-hidden="true" />
        {!compact && "Đặt lại"}
      </button>
    </div>
  );
}
