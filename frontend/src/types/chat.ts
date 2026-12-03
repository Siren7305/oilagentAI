// Assistant request/response payloads.

import type { Benchmark, DashboardMode } from "./dashboard";
import type { AiProvider } from "./integrations";
export interface ChatCitation {
  title: string;
  url: string;
  source?: string;
}

export interface ChatResponse {
  answer: string;
  citations: ChatCitation[];
  asOf: string | null;
  disclaimer: string;
  source?: string | null;
  reportSections: ChatReportSection[];
  traceId: string | null;
  action: AgentAction | null;
  error?: string | null;
  runtime?: ChatRuntime | null;
}

export interface ChatRuntime {
  route: "n8n_gemini" | "n8n_openai" | "n8n_groq" | "local_fallback" | string;
  provider: AiProvider | "local_deterministic" | string;
  verified: boolean;
  contractVersion: string | null;
  model: string | null;
  executionId: string | null;
  workflowId: string | null;
}

export interface ChatReportSection {
  title: string;
  content: string;
}

export type AgentActionStatus = "proposed" | "confirming" | "completed" | "error";

export interface AgentAction {
  actionId: string;
  status: AgentActionStatus;
  sourceRunId: string | null;
  model: string;
  reason: string;
  confirmationRequired: boolean;
  resultRunId: string | null;
}

export interface ChatHistoryMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ChatRequest {
  question: string;
  provider?: AiProvider;
  mode: DashboardMode;
  benchmark: Benchmark;
  from?: string;
  to?: string;
  session_id?: string;
  history?: ChatHistoryMessage[];
  workbench_run_id?: string;
  data_context?: ChatDataContext;
}

export interface ChatDataContext {
  /** Opaque server-issued view id only. Authoritative figures are rebuilt server-side. */
  view_id?: string;
}
