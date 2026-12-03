import { ArrowRight, Check, Circle, RefreshCw, TrendingDown, TrendingUp, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { startReplay } from "../lib/api";
import { formatDate, formatPercent, formatPrice, trendLabel } from "../lib/format";
import type { DashboardData } from "../types/api";

interface ReplayTimelineProps {
  data: DashboardData;
  onReplayStarted: () => void;
}

function isComplete(status: string): boolean {
  return ["completed", "complete", "settled", "success"].includes(status.toLowerCase());
}

function isFailed(status: string): boolean {
  return ["failed", "error"].includes(status.toLowerCase());
}

export function ReplayTimeline({ data, onReplayStarted }: ReplayTimelineProps) {
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const isLive = data.meta.mode === "live";

  const handleReplay = async () => {
    setSubmitting(true);
    setFeedback(null);
    try {
      const response = await startReplay();
      setFeedback(response.message ?? `Replay đã được tạo${response.batchId ? `: ${response.batchId}` : "."}`);
      onReplayStarted();
    } catch (reason) {
      setFeedback(reason instanceof Error ? reason.message : "Không thể khởi chạy replay.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="panel timeline-panel" id="dự-báo-cuốn-chiếu">
      <div className="panel-header timeline-header">
        <div>
          <h2>{isLive ? "Dự báo 5 phiên giao dịch tới" : "Trạng thái dự báo cuốn chiếu"}</h2>
          {isLive && <p>So sánh từng phiên với điểm dự báo liền trước.</p>}
        </div>
        {!isLive && (
          <button className="secondary-button" type="button" onClick={handleReplay} disabled={submitting}>
            <RefreshCw size={15} className={submitting ? "spin" : ""} aria-hidden="true" />
            {submitting ? "Đang tạo..." : "Chạy lại replay"}
          </button>
        )}
      </div>
      {feedback && <p className="inline-feedback" role="status">{feedback}</p>}
      {data.timeline.length === 0 ? (
        <div className="timeline-empty" role="status">
          <Circle size={24} aria-hidden="true" />
          <strong>{isLive ? "Chưa có dự báo 5 phiên" : "Chưa có phiên replay"}</strong>
          <span>{isLive ? "Workflow Live sẽ tạo dự báo sau khi EIA có dữ liệu Brent mới." : "Nhấn “Chạy lại replay” để tạo batch mới."}</span>
        </div>
      ) : (
        <ol className="timeline-list">
          {data.timeline.map((item) => {
            const complete = isComplete(item.status);
            const failed = isFailed(item.status);
            const forecasted = item.status.toLowerCase() === "forecasted";
            const DirectionIcon = item.direction === "up" ? TrendingUp : item.direction === "down" ? TrendingDown : ArrowRight;
            return (
              <li key={`${item.session}-${item.targetDate}`} className={complete ? "complete" : failed ? "failed" : forecasted ? "forecasted" : "pending"}>
                <span className="timeline-marker" aria-hidden="true">
                  {complete ? <Check size={14} /> : failed ? <TriangleAlert size={13} /> : forecasted ? <DirectionIcon size={14} /> : <Circle size={12} />}
                </span>
                <div className="timeline-date">
                  <strong>{formatDate(item.targetDate)}</strong>
                  <span>Phiên {item.session}</span>
                </div>
                <div className="timeline-details">
                  <span>Dự báo tổng hợp: <b>{formatPrice(item.ensemble)}</b></span>
                  {item.changePercent != null && (
                    <span className={`trend-pill ${item.direction ?? "unknown"}`}>
                      <DirectionIcon size={13} aria-hidden="true" />
                      {trendLabel(item.direction)} {formatPercent(item.changePercent, true)}
                    </span>
                  )}
                  {item.actual != null && <span>Thực tế: <b>{formatPrice(item.actual)}</b></span>}
                  {item.error != null && <span className="timeline-error">Sai số: {formatPrice(item.error)}</span>}
                </div>
              </li>
            );
          })}
        </ol>
      )}
      <div className="timeline-legend" aria-label="Chú thích trạng thái">
        {isLive ? (
          <>
            <span><i className="legend-forecasted"><TrendingUp size={10} /></i> Đã dự báo</span>
            <span>Đi ngang nếu biến động trong ±{formatPercent(data.forecastSummary?.flatThresholdPercent ?? 0.2)}</span>
          </>
        ) : (
          <>
            <span><i className="legend-complete"><Check size={10} /></i> Hoàn tất</span>
            <span><i className="legend-pending" /> Chưa thực hiện</span>
          </>
        )}
      </div>
    </section>
  );
}
