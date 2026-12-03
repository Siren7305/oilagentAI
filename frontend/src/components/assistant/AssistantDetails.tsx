// The evidence block rendered under an assistant answer.
import { AlertTriangle, CheckCircle2, ExternalLink, LoaderCircle, Sparkles } from "lucide-react";
import { formatDate } from "../../lib/format";
import type { ChatResponse } from "../../types/api";
import { MarkdownMessage, providerLabel } from "./conversation";

export function AssistantDetails({ response, onConfirm }: { response: ChatResponse; onConfirm: () => void }) {
  const action = response.action;
  return (
    <>
      {response.reportSections.length > 0 && (
        <div className="agent-report-sections">
          {response.reportSections.map((section) => <section key={section.title}><h4>{section.title}</h4><MarkdownMessage>{section.content}</MarkdownMessage></section>)}
        </div>
      )}
      {action && (
        <section className={`agent-action-card ${action.status}`} aria-label="Hành động mô hình do AI Agent đề xuất">
          <div className="agent-action-heading">
            {action.status === "completed" ? <CheckCircle2 size={18} /> : action.status === "error" ? <AlertTriangle size={18} /> : action.status === "confirming" ? <LoaderCircle className="spin" size={18} /> : <Sparkles size={18} />}
            <div><strong>{action.status === "completed" ? "Đã áp dụng mô hình" : action.status === "error" ? "Không thể áp dụng" : action.status === "confirming" ? "Đang xác nhận và chạy" : "Đề xuất có kiểm soát"}</strong><span>{action.model || "Mô hình chưa xác định"}</span></div>
          </div>
          {action.reason && <p>{action.reason}</p>}
          {action.status === "proposed" && action.confirmationRequired && (
            <button type="button" className="primary-button agent-confirm-button" disabled={!action.actionId} onClick={onConfirm}>Xác nhận áp dụng & chạy</button>
          )}
          {action.status === "completed" && <small>Run kết quả: <code>{action.resultRunId ?? "đã đồng bộ"}</code></small>}
        </section>
      )}
      {response.asOf && <span className="answer-asof">Dữ liệu đến: {formatDate(response.asOf, response.asOf.includes("T"))}</span>}
      {response.citations.length > 0 && (
        <div className="citations">
          <strong>Nguồn tham khảo</strong>
          {response.citations.map((citation) => (
            <a href={citation.url} target="_blank" rel="noreferrer" key={citation.url}>
              <ExternalLink size={13} aria-hidden="true" />
              {citation.title}
            </a>
          ))}
        </div>
      )}
      {response.traceId && <span className="agent-trace">Trace ID: <code>{response.traceId}</code></span>}
      {response.runtime && (
        <span className={`agent-runtime ${response.runtime.verified ? "verified" : "fallback"}`}>
          {!response.runtime.verified
            ? "Backend fallback cục bộ — không phải phản hồi từ model AI"
            : response.runtime.route === "oil_agent_direct_to_provider"
              ? `Gọi thẳng API${response.runtime.model ? ` · ${response.runtime.model}` : ""} — không qua n8n`
              : `${providerLabel(response.runtime.provider)} thật qua n8n${response.runtime.model ? ` · ${response.runtime.model}` : ""}${response.runtime.executionId ? ` · Execution #${response.runtime.executionId}` : ""}`}
        </span>
      )}
      <small>{response.disclaimer}</small>
    </>
  );
}
