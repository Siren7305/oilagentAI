// Assistant endpoint.

import type {
  AgentAction,
  AgentActionStatus,
  AiProvider,
  ChatRequest,
  ChatResponse,
} from "../types/api";
import { array, boolean, nullableText, record, text } from "./coerce";
import { requestJson } from "./http";

export async function askAi(input: ChatRequest): Promise<ChatResponse> {
  const root = record(await requestJson("/api/v1/chat", {
    method: "POST",
    body: JSON.stringify(input),
  }));
  const reportValue = root.report_sections ?? root.reportSections ?? root.report;
  const reportSections = Array.isArray(reportValue)
    ? reportValue.map((item) => {
        const section = record(item);
        return { title: text(section.title ?? section.heading, "Phân tích"), content: text(section.content ?? section.body ?? section.text) };
      }).filter((item) => item.content)
    : typeof reportValue === "string"
      ? [{ title: "Báo cáo phân tích", content: reportValue }]
      : Object.entries(record(reportValue)).map(([title, content]) => ({ title, content: text(content) })).filter((item) => item.content);
  const rawAction = record(root.action);
  const rawRuntime = record(root.runtime);
  let action: AgentAction | null = null;
  if (Object.keys(rawAction).length > 0) {
    const rawStatus = text(rawAction.status, "awaiting_confirmation").toLowerCase();
    const status: AgentActionStatus = ["completed", "applied", "succeeded", "success"].includes(rawStatus)
      ? "completed"
      : ["failed", "error", "rejected"].includes(rawStatus)
        ? "error"
        : ["confirming", "running", "processing"].includes(rawStatus)
          ? "confirming"
          : "proposed";
    action = {
      actionId: text(rawAction.action_id ?? rawAction.actionId ?? rawAction.id),
      status,
      sourceRunId: nullableText(rawAction.source_run_id ?? rawAction.sourceRunId),
      model: text(rawAction.model_name ?? rawAction.modelName ?? rawAction.model),
      reason: text(rawAction.reason),
      confirmationRequired: rawAction.confirmation_required == null && rawAction.confirmationRequired == null
        ? status === "proposed"
        : boolean(rawAction.confirmation_required ?? rawAction.confirmationRequired),
      resultRunId: nullableText(rawAction.result_run_id ?? rawAction.resultRunId),
    };
  }
  return {
    answer: text(root.answer),
    citations: array(root.citations).map((item) => {
      const citation = record(item);
      return {
        title: text(citation.title, text(citation.source, "Nguồn tham khảo")),
        url: text(citation.url),
        source: nullableText(citation.source) ?? undefined,
      };
    }).filter((item) => item.url),
    asOf: nullableText(root.as_of ?? root.asOf),
    source: nullableText(root.source),
    disclaimer: text(root.disclaimer, "Thông tin chỉ nhằm mục đích tham khảo, không phải tư vấn đầu tư."),
    reportSections,
    traceId: nullableText(root.trace_id ?? root.traceId),
    action,
    error: nullableText(root.error),
    runtime: Object.keys(rawRuntime).length > 0 ? {
      route: text(rawRuntime.route),
      provider: text(rawRuntime.provider),
      verified: boolean(rawRuntime.verified),
      contractVersion: nullableText(rawRuntime.contract_version ?? rawRuntime.contractVersion),
      model: nullableText(rawRuntime.model),
      executionId: nullableText(rawRuntime.execution_id ?? rawRuntime.executionId),
      workflowId: nullableText(rawRuntime.workflow_id ?? rawRuntime.workflowId),
    } : null,
  };
}

export const askGemini = askAi;

export const PROVIDER_LABELS: Record<AiProvider, string> = {
  google_gemini: "Google Gemini",
  openai: "OpenAI",
  groq: "Groq",
  direct: "Gọi thẳng API",
};
