// Chat history persistence, provider preference and markdown rendering.
import { lazy, Suspense } from "react";
import type { Components } from "react-markdown";
import type {
  AiProvider,
  ChatResponse,
  DashboardData,
  DashboardFilters,
  WorkbenchRun,
} from "../../types/api";

export const suggestions = [
  "Đã trích ra những biến nào?",
  "So sánh kết quả 3 mô hình",
  "Đề xuất mô hình để áp dụng",
];

// Ba hồ sơ rủi ro backend đã được huấn luyện để trả lời. Câu lệnh viết sẵn nêu
// đủ mục đích và tầm dự báo nên trợ lý chốt được một mô hình thay vì hỏi lại.
export const strategyPrompts: Array<{ id: string; icon: string; label: string; prompt: string }> = [
  {
    id: "hedging",
    icon: "🛡️",
    label: "Phòng vệ rủi ro",
    prompt:
      "Tôi đang áp dụng chiến lược phòng vệ rủi ro và cần dự báo cho 4 phiên tới (T+4). "
      + "Hãy đề xuất mô hình phù hợp nhất và giải thích lý do.",
  },
  {
    id: "momentum",
    icon: "🚀",
    label: "Giao dịch theo đà",
    prompt:
      "Thị trường đang có sóng, tôi muốn giao dịch chủ động và không muốn lỡ nhịp tăng nào "
      + "trong 4 phiên tới (T+4). Chọn mô hình nào?",
  },
  {
    id: "balanced",
    icon: "⚖️",
    label: "Phân tích cân bằng",
    prompt:
      "Tôi cần viết báo cáo phân tích xu hướng cho 5 phiên tới (T+5) với góc nhìn khách quan nhất. "
      + "Hãy tư vấn mô hình.",
  },
];
export const STORAGE_KEY = "oil-agent-gemini-chat:v1";
export const PROVIDER_STORAGE_KEY = "oil-agent-ai-provider:v1";
export const MAX_CONTEXT_MESSAGES = 10;
export const MAX_STORED_MESSAGES = 20;
export const ReactMarkdown = lazy(() => import("react-markdown"));

export const PROVIDERS: Array<{ id: AiProvider; label: string; shortLabel: string }> = [
  { id: "google_gemini", label: "Google Gemini", shortLabel: "Gemini" },
  { id: "openai", label: "OpenAI", shortLabel: "OpenAI" },
  { id: "groq", label: "Groq", shortLabel: "Groq" },
  { id: "direct", label: "Gọi thẳng API (không qua n8n)", shortLabel: "Gọi thẳng" },
];

export function providerLabel(provider: string) {
  return PROVIDERS.find((item) => item.id === provider)?.label ?? provider;
}

export function loadProvider(): AiProvider {
  if (typeof window === "undefined") return "google_gemini";
  const value = window.localStorage.getItem(PROVIDER_STORAGE_KEY);
  return value === "openai" || value === "groq" ? value : "google_gemini";
}

export const MARKDOWN_COMPONENTS: Components = {
  h1: ({ children }) => <h3>{children}</h3>,
  h2: ({ children }) => <h3>{children}</h3>,
  h3: ({ children }) => <h4>{children}</h4>,
  h4: ({ children }) => <h5>{children}</h5>,
  a: ({ children, href }) => <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>,
};

export interface ConversationMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  response?: ChatResponse;
}

export interface ConversationState {
  version: 1;
  sessionId: string;
  messages: ConversationMessage[];
}

export interface GeminiAssistantProps {
  filters: DashboardFilters;
  data?: DashboardData | null;
  workbenchRun?: WorkbenchRun | null;
  onRunApplied?: (run: WorkbenchRun) => void;
  variant?: "panel" | "workspace";
}

export function createId(prefix: string) {
  const uuid = globalThis.crypto?.randomUUID?.();
  return `${prefix}_${uuid ?? `${Date.now()}_${Math.random().toString(36).slice(2)}`}`;
}

export function emptyConversation(): ConversationState {
  return { version: 1, sessionId: createId("oilchat"), messages: [] };
}

export function loadConversation(): ConversationState {
  if (typeof window === "undefined") return emptyConversation();
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY) ?? window.sessionStorage.getItem(STORAGE_KEY);
    const value = JSON.parse(stored ?? "null") as Partial<ConversationState> | null;
    if (value?.version !== 1 || typeof value.sessionId !== "string" || !Array.isArray(value.messages)) {
      return emptyConversation();
    }
    const messages = value.messages.filter((item): item is ConversationMessage => (
      Boolean(item)
      && typeof item.id === "string"
      && ["user", "assistant"].includes(item.role ?? "")
      && typeof item.content === "string"
    )).slice(-MAX_STORED_MESSAGES);
    return { version: 1, sessionId: value.sessionId, messages };
  } catch {
    return emptyConversation();
  }
}

export function MarkdownMessage({ children }: { children: string }) {
  return (
    <div className="assistant-markdown">
      <Suspense fallback={<p>{children}</p>}>
        <ReactMarkdown skipHtml components={MARKDOWN_COMPONENTS}>{children}</ReactMarkdown>
      </Suspense>
    </div>
  );
}

export function formatVerifiedAt(value: string | null) {
  if (!value) return "Chưa có lần xác minh thành công";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeStyle: "medium" }).format(date);
}
