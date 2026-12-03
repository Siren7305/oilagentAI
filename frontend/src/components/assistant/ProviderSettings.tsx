// Choosing a provider and storing its credentials.
import { AlertTriangle, Eye, EyeOff, KeyRound, LoaderCircle, RotateCcw, ShieldCheck, X } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";
import {
  getAiIntegrations,
  getDirectIntegration,
  testAiIntegration,
  testDirectIntegration,
  updateAiIntegration,
  updateDirectIntegration,
} from "../../lib/api";
import type { AiIntegrationStatus, AiProvider, DirectAiStatus } from "../../types/api";
import { PROVIDERS, formatVerifiedAt } from "./conversation";

export interface AiSettingsProps {
  open: boolean;
  provider: AiProvider;
  onProviderChange: (provider: AiProvider) => void;
  onClose: () => void;
}

export function DirectSettings({ onClose }: { onClose: () => void }) {
  const [status, setStatus] = useState<DirectAiStatus | null>(null);
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [busy, setBusy] = useState<"load" | "save" | "test" | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setBusy("load");
    getDirectIntegration(controller.signal)
      .then((item) => {
        setStatus(item);
        setBaseUrl(item.baseUrl ?? "");
        setModel(item.model ?? "");
      })
      .catch((reason) => {
        if (!(reason instanceof DOMException && reason.name === "AbortError")) {
          setError(reason instanceof Error ? reason.message : "Không đọc được cấu hình.");
        }
      })
      .finally(() => { if (!controller.signal.aborted) setBusy(null); });
    return () => controller.abort();
  }, []);

  const save = async () => {
    setBusy("save");
    setError(null);
    try {
      setStatus(await updateDirectIntegration(baseUrl.trim(), model.trim(), apiKey));
      setApiKey("");
      setShowKey(false);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Lưu thất bại.");
    } finally {
      setBusy(null);
    }
  };

  const test = async () => {
    setBusy("test");
    setError(null);
    try {
      setStatus(await testDirectIntegration());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Test thất bại.");
    } finally {
      setBusy(null);
    }
  };

  const verified = status?.status === "verified";
  return (
    <section className="gemini-settings ai-provider-settings" aria-labelledby="direct-settings-title">
      <header>
        <div><KeyRound size={18} aria-hidden="true" /><div>
          <h3 id="direct-settings-title">Gọi thẳng API (không qua n8n)</h3>
          <p>Backend tự gọi endpoint chuẩn OpenAI <code>/chat/completions</code>. Key lưu trong database của ứng dụng.</p>
        </div></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Đóng cấu hình"><X size={17} /></button>
      </header>

      <div className={`gemini-runtime-status ${verified ? "verified" : status?.status === "error" ? "error" : "neutral"}`} role="status">
        {verified ? <ShieldCheck size={19} /> : status?.status === "error" ? <AlertTriangle size={19} /> : <KeyRound size={19} />}
        <div>
          <strong>{verified ? "Endpoint đã xác minh" : status?.status === "error" ? "Endpoint lỗi" : "Chưa cấu hình endpoint"}</strong>
          <span>{status?.model || "chưa có model"} · {status?.apiKeyHint || "chưa có key"}</span>
          {status?.lastError && <em className="gemini-error-text">{status.lastError}</em>}
        </div>
      </div>

      <label className="gemini-field">
        <span>Base URL</span>
        <input type="text" value={baseUrl} placeholder="https://api.groq.com/openai/v1" onChange={(event) => setBaseUrl(event.target.value)} disabled={busy != null} />
      </label>
      <label className="gemini-field">
        <span>Model</span>
        <input type="text" value={model} placeholder="openai/gpt-oss-120b" onChange={(event) => setModel(event.target.value)} disabled={busy != null} />
      </label>
      <label className="gemini-field">
        <span>API key</span>
        <div className="gemini-key-row">
          <input type={showKey ? "text" : "password"} value={apiKey} placeholder="Dán API key" onChange={(event) => setApiKey(event.target.value)} disabled={busy != null} />
          <button type="button" className="icon-button" onClick={() => setShowKey((current) => !current)} aria-label={showKey ? "Ẩn key" : "Hiện key"}>
            {showKey ? <EyeOff size={16} /> : <Eye size={16} />}
          </button>
        </div>
      </label>

      {error && <p className="gemini-error-text" role="alert">{error}</p>}

      <div className="gemini-actions">
        <button type="button" className="primary-button" disabled={busy != null || !baseUrl.trim() || !model.trim() || apiKey.trim().length < 8} onClick={() => void save()}>
          {busy === "save" ? <LoaderCircle className="spin" size={16} /> : <ShieldCheck size={16} />}Lưu & kiểm tra
        </button>
        <button type="button" className="secondary-button" disabled={busy != null || !status?.configured} onClick={() => void test()}>
          {busy === "test" ? <LoaderCircle className="spin" size={16} /> : <RotateCcw size={16} />}Test endpoint đang lưu
        </button>
      </div>
      <p className="gemini-note">Key được lưu nguyên văn trong database cục bộ để backend gọi lại được. Ai mở được database sẽ đọc được key này.</p>
    </section>
  );
}

export function AiSettings({ open, provider, onProviderChange, onClose }: AiSettingsProps) {
  const [statuses, setStatuses] = useState<Partial<Record<AiProvider, AiIntegrationStatus>>>({});
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [busy, setBusy] = useState<"load" | "save" | "test" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const status = statuses[provider] ?? null;
  const selected = PROVIDERS.find((item) => item.id === provider) ?? PROVIDERS[0];

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    setBusy("load");
    setError(null);
    getAiIntegrations(controller.signal)
      .then((items) => setStatuses(Object.fromEntries(items.map((item) => [item.provider, item]))))
      .catch((reason) => {
        if (!(reason instanceof DOMException && reason.name === "AbortError")) {
          setError(reason instanceof Error ? reason.message : "Không thể đọc trạng thái nhà cung cấp AI.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(null);
      });
    return () => controller.abort();
  }, [open]);

  useEffect(() => {
    setApiKey("");
    setShowKey(false);
    setError(null);
  }, [provider]);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    const rawKey = apiKey.trim();
    if (!rawKey || busy) return;
    setBusy("save");
    setError(null);
    try {
      const result = await updateAiIntegration(provider, rawKey);
      setStatuses((current) => ({ ...current, [provider]: result }));
      setApiKey("");
      setShowKey(false);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : `Không thể lưu và xác minh ${selected.label} API key.`);
    } finally {
      setBusy(null);
    }
  };

  const test = async () => {
    if (busy) return;
    setBusy("test");
    setError(null);
    try {
      const result = await testAiIntegration(provider);
      setStatuses((current) => ({ ...current, [provider]: result }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : `Không thể kiểm tra kết nối ${selected.label}.`);
    } finally {
      setBusy(null);
    }
  };

  if (!open) return null;
  const verified = status?.status === "verified";
  return (
    provider === "direct" ? <DirectSettings onClose={onClose} /> : (
    <section className="gemini-settings ai-provider-settings" id="ai-settings-panel" aria-labelledby="ai-settings-title">
      <header>
        <div><KeyRound size={18} aria-hidden="true" /><div><h3 id="ai-settings-title">Kết nối nhà cung cấp AI</h3><p>Key đi thẳng tới backend để xác minh rồi lưu vào credential mã hóa của n8n; trình duyệt không giữ key thô.</p></div></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Đóng cấu hình AI"><X size={17} /></button>
      </header>

      <div className="ai-provider-tabs" role="tablist" aria-label="Nhà cung cấp AI">
        {PROVIDERS.map((item) => {
          const itemStatus = statuses[item.id];
          return (
            <button key={item.id} type="button" role="tab" aria-selected={provider === item.id} className={provider === item.id ? "active" : ""} onClick={() => onProviderChange(item.id)}>
              <span>{item.shortLabel}</span>
              <i className={itemStatus?.status === "verified" ? "verified" : itemStatus?.status === "error" ? "error" : "neutral"} aria-hidden="true" />
            </button>
          );
        })}
      </div>

      <div className={`gemini-runtime-status ${verified ? "verified" : status?.status === "error" ? "error" : "neutral"}`} role="status">
        {verified ? <ShieldCheck size={19} /> : status?.status === "error" ? <AlertTriangle size={19} /> : <KeyRound size={19} />}
        <div>
          <strong>{verified ? `Đã xác minh ${selected.label} thật qua n8n` : status?.configured ? "Đã lưu key nhưng chưa xác minh" : `Chưa cấu hình ${selected.label} API key`}</strong>
          <span>{status?.model || "Chưa có model"} · {status?.apiKeyHint || "chưa có key"}</span>
          <small>Tuyến: Oil Agent → n8n → {selected.label} · {formatVerifiedAt(status?.verifiedAt ?? null)}</small>
        </div>
      </div>

      <form className="gemini-key-form" onSubmit={save}>
        <label htmlFor="ai-provider-api-key">{selected.label} API key mới</label>
        <div>
          <input id="ai-provider-api-key" type={showKey ? "text" : "password"} value={apiKey} autoComplete="new-password" spellCheck={false} placeholder={`Nhập ${selected.label} API key để thay key hiện tại`} disabled={busy != null || status?.canConfigure === false} onChange={(event) => setApiKey(event.target.value)} />
          <button type="button" className="icon-button key-visibility" onClick={() => setShowKey((value) => !value)} aria-label={showKey ? "Ẩn API key" : "Hiện API key"} disabled={!apiKey}>{showKey ? <EyeOff size={17} /> : <Eye size={17} />}</button>
        </div>
        <small>Chỉ backend nhận key; localStorage, sessionStorage và lịch sử chat không chứa key.</small>
        <div className="gemini-settings-actions">
          <button type="submit" className="primary-button" disabled={!apiKey.trim() || busy != null || status?.canConfigure === false}>{busy === "save" ? <LoaderCircle className="spin" size={16} /> : <ShieldCheck size={16} />}Lưu, cài vào n8n & test</button>
          <button type="button" className="secondary-button" disabled={!status?.configured || busy != null} onClick={() => void test()}>{busy === "test" ? <LoaderCircle className="spin" size={16} /> : <RotateCcw size={16} />}Test key đang lưu</button>
        </div>
      </form>
      {busy === "load" && <p className="gemini-settings-note"><LoaderCircle className="spin" size={15} />Đang đọc trạng thái credential…</p>}
      {(error || status?.lastError) && <p className="assistant-error" role="alert">{error || status?.lastError}</p>}
    </section>
    )
  );
}
