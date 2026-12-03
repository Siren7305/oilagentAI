// The assistant panel: compose a question, show the answer and its evidence.
import { Bot, RotateCcw, Send, Settings2, Sparkles } from "lucide-react";
import { FeatureManifestPanel } from "../workbench/FeatureManifestPanel";
import { FormEvent, useEffect, useRef, useState } from "react";
import { askAi, confirmAgentAction } from "../../lib/api";
import type {
  AiProvider,
  ChatDataContext,
  ChatHistoryMessage,
  ChatResponse,
} from "../../types/api";
import { AssistantDetails } from "./AssistantDetails";
import { AiSettings } from "./ProviderSettings";
import {
  MAX_CONTEXT_MESSAGES,
  PROVIDERS,
  MAX_STORED_MESSAGES,
  MarkdownMessage,
  PROVIDER_STORAGE_KEY,
  STORAGE_KEY,
  createId,
  emptyConversation,
  loadConversation,
  loadProvider,
  providerLabel,
  strategyPrompts,
  suggestions,
} from "./conversation";
import type { ConversationMessage, ConversationState, GeminiAssistantProps } from "./conversation";

export function GeminiAssistant({ filters, data, workbenchRun, onRunApplied, variant = "panel" }: GeminiAssistantProps) {
  const [question, setQuestion] = useState("");
  const [conversation, setConversation] = useState<ConversationState>(loadConversation);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [selectedProvider, setSelectedProvider] = useState<AiProvider>(loadProvider);
  const conversationRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(conversation));
  }, [conversation]);

  useEffect(() => {
    window.localStorage.setItem(PROVIDER_STORAGE_KEY, selectedProvider);
  }, [selectedProvider]);

  useEffect(() => {
    const container = conversationRef.current;
    if (container) container.scrollTop = container.scrollHeight;
  }, [conversation.messages, loading]);

  const submit = async (value: string) => {
    const trimmed = value.trim();
    if (!trimmed || trimmed.length > 1000 || loading) return;
    const history: ChatHistoryMessage[] = conversation.messages.slice(-MAX_CONTEXT_MESSAGES).map((message) => ({
      role: message.role,
      content: message.content,
    }));
    const userMessage: ConversationMessage = { id: createId("user"), role: "user", content: trimmed };
    setConversation((current) => ({
      ...current,
      messages: [...current.messages, userMessage].slice(-MAX_STORED_MESSAGES),
    }));
    setQuestion("");
    setLoading(true);
    setError(null);
    try {
      const viewId = data?.latestRun?.id ?? data?.meta.batchId ?? undefined;
      const dataContext: ChatDataContext | undefined = viewId ? { view_id: viewId } : undefined;
      const response = await askAi({
        question: trimmed,
        provider: selectedProvider,
        ...filters,
        session_id: conversation.sessionId,
        history,
        workbench_run_id: workbenchRun?.runId,
        data_context: dataContext,
      });
      const assistantMessage: ConversationMessage = {
        id: createId("assistant"),
        role: "assistant",
        content: response.answer,
        response,
      };
      setConversation((current) => ({
        ...current,
        messages: [...current.messages, assistantMessage].slice(-MAX_STORED_MESSAGES),
      }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "AI Agent chưa thể trả lời lúc này.");
    } finally {
      setLoading(false);
    }
  };

  const confirmAction = async (messageId: string, response: ChatResponse) => {
    const action = response.action;
    if (!action?.actionId || action.status !== "proposed") return;
    const updateAction = (status: "confirming" | "completed" | "error", resultRunId: string | null = action.resultRunId) => {
      setConversation((current) => ({
        ...current,
        messages: current.messages.map((message) => message.id === messageId && message.response?.action
          ? { ...message, response: { ...message.response, action: { ...message.response.action, status, resultRunId } } }
          : message),
      }));
    };
    updateAction("confirming");
    setError(null);
    try {
      const result = await confirmAgentAction(action.actionId);
      updateAction("completed", result.runId);
      onRunApplied?.(result);
    } catch (reason) {
      updateAction("error");
      setError(reason instanceof Error ? reason.message : "Không thể xác nhận hành động mô hình.");
    }
  };

  const clearConversation = () => {
    setConversation(emptyConversation());
    setQuestion("");
    setError(null);
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void submit(question);
  };

  return (
    <section className={`panel assistant-panel${variant === "workspace" ? " assistant-workspace" : ""}`} id="ai-agent-n8n">
      <div className="panel-header assistant-heading">
        <Sparkles size={21} fill="currentColor" aria-hidden="true" />
        <h2>AI Agent n8n / Đa mô hình</h2>
        <button type="button" className={`assistant-settings${settingsOpen ? " active" : ""}`} onClick={() => setSettingsOpen((value) => !value)} aria-expanded={settingsOpen} aria-controls="ai-settings-panel">
          <Settings2 size={15} aria-hidden="true" />
          Cấu hình API
        </button>
        <button type="button" className="assistant-reset" onClick={clearConversation} disabled={loading} aria-label="Làm mới hội thoại">
          <RotateCcw size={15} aria-hidden="true" />
          Hội thoại mới
        </button>
      </div>

      <AiSettings open={settingsOpen} provider={selectedProvider} onProviderChange={setSelectedProvider} onClose={() => setSettingsOpen(false)} />

      <div className="ai-provider-picker" aria-label="Chọn model AI dùng cho câu trả lời tiếp theo">
        <span>Model trả lời</span>
        <div role="group" aria-label="Nhà cung cấp đang dùng">
          {PROVIDERS.map((item) => <button key={item.id} type="button" className={selectedProvider === item.id ? "active" : ""} aria-pressed={selectedProvider === item.id} onClick={() => setSelectedProvider(item.id)} disabled={loading}>{item.shortLabel}</button>)}
        </div>
        <small>{selectedProvider === "direct" ? "Backend gọi thẳng endpoint bạn cấu hình, không qua n8n." : `Chat tiếp theo sẽ chạy workflow ${providerLabel(selectedProvider)} riêng trên n8n.`}</small>
      </div>

      <div className="assistant-body assistant-conversation" aria-live="polite" ref={conversationRef}>
        {conversation.messages.length === 0 && (
          <div className="assistant-welcome">
            <Bot size={26} aria-hidden="true" />
            <div>
              <strong>Đọc số liệu, biến và kết quả mô hình</strong>
              <p>Agent nhận Run ID/View ID; backend nạp dữ liệu biểu đồ, ánh xạ biến, đặc trưng và backtest từ nguồn có thẩm quyền.</p>
            </div>
          </div>
        )}
        {conversation.messages.map((message) => message.role === "user" ? (
          <div className="assistant-message user-message" key={message.id}>
            <p>{message.content}</p>
          </div>
        ) : (
          <div className="assistant-answer assistant-message" key={message.id}>
            <span className="assistant-avatar"><Sparkles size={20} fill="currentColor" aria-hidden="true" /></span>
            <div>
              <MarkdownMessage>{message.content}</MarkdownMessage>
              {message.response && <AssistantDetails response={message.response} onConfirm={() => void confirmAction(message.id, message.response!)} />}
            </div>
          </div>
        ))}
        {loading && (
          <div className="assistant-loading" role="status">
            <span className="skeleton-line long" />
            <span className="skeleton-line" />
            <span className="skeleton-line short" />
            <span className="sr-only">AI Agent đang phân tích dữ liệu và lịch sử hội thoại</span>
          </div>
        )}
        {error && <p className="assistant-error" role="alert">{error}</p>}
      </div>

      {workbenchRun && <FeatureManifestPanel run={workbenchRun} compact={variant === "panel"} />}

      <div className="suggestions strategy-suggestions" aria-label="Kịch bản chiến lược">
        <span className="suggestions-label">Hồ sơ rủi ro</span>
        {strategyPrompts.map((strategy) => (
          <button
            type="button"
            key={strategy.id}
            title={strategy.prompt}
            onClick={() => void submit(strategy.prompt)}
            disabled={loading}
          >
            <span aria-hidden="true">{strategy.icon}</span> {strategy.label}
          </button>
        ))}
      </div>

      <div className="suggestions" aria-label="Câu hỏi gợi ý">
        {suggestions.map((suggestion) => (
          <button type="button" key={suggestion} onClick={() => void submit(suggestion)} disabled={loading}>
            {suggestion}
          </button>
        ))}
      </div>

      <form className="chat-form" onSubmit={handleSubmit}>
        <label className="sr-only" htmlFor="ai-agent-question">Câu hỏi cho AI Agent n8n</label>
        <textarea
          id="ai-agent-question"
          value={question}
          maxLength={1000}
          rows={1}
          placeholder="Hỏi tiếp về biểu đồ hoặc dự báo..."
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void submit(question);
            }
          }}
        />
        <button type="submit" className="send-button" aria-label="Gửi câu hỏi" disabled={!question.trim() || loading}>
          <Send size={19} fill="currentColor" aria-hidden="true" />
        </button>
      </form>
    </section>
  );
}
