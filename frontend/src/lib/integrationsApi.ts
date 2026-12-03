// Provider credential endpoints.

import type {
  AiIntegrationStatus,
  AiProvider,
  DirectAiStatus,
  GeminiIntegrationStatus,
} from "../types/api";
import { PROVIDER_LABELS } from "./chatApi";
import { array, boolean, nullableText, record, text } from "./coerce";
import { requestJson } from "./http";

export function normalizeAiProvider(value: unknown): AiProvider {
  const provider = text(value, "google_gemini");
  return provider === "openai" || provider === "groq" ? provider : "google_gemini";
}

export function normalizeAiIntegration(payload: unknown): AiIntegrationStatus {
  const envelope = record(payload);
  const root = record(envelope.integration ?? envelope.data ?? payload);
  const rawStatus = text(root.status, boolean(root.configured) ? "error" : "not_configured");
  const status: AiIntegrationStatus["status"] = rawStatus === "verified"
    ? "verified"
    : rawStatus === "error"
      ? "error"
      : "not_configured";
  const provider = normalizeAiProvider(root.provider);
  return {
    provider,
    label: text(root.label, PROVIDER_LABELS[provider]),
    route: text(root.route, "oil_agent_to_n8n_to_google_gemini"),
    configured: boolean(root.configured),
    status,
    apiKeyHint: nullableText(root.api_key_hint ?? root.apiKeyHint),
    model: text(root.model),
    verifiedAt: nullableText(root.verified_at ?? root.verifiedAt),
    lastError: nullableText(root.last_error ?? root.lastError),
    canConfigure: root.can_configure == null && root.canConfigure == null
      ? true
      : boolean(root.can_configure ?? root.canConfigure),
  };
}

export async function getAiIntegrations(signal?: AbortSignal): Promise<AiIntegrationStatus[]> {
  const payload = record(await requestJson("/api/v1/integrations/ai", { signal }));
  return array(payload.providers).map(normalizeAiIntegration);
}

export async function getAiIntegration(provider: AiProvider, signal?: AbortSignal): Promise<AiIntegrationStatus> {
  return normalizeAiIntegration(await requestJson(`/api/v1/integrations/ai/${provider}`, { signal }));
}

export async function updateAiIntegration(provider: AiProvider, apiKey: string): Promise<AiIntegrationStatus> {
  return normalizeAiIntegration(await requestJson(`/api/v1/integrations/ai/${provider}`, {
    method: "PUT",
    body: JSON.stringify({ api_key: apiKey }),
  }));
}

export async function testAiIntegration(provider: AiProvider): Promise<AiIntegrationStatus> {
  return normalizeAiIntegration(await requestJson(`/api/v1/integrations/ai/${provider}/test`, {
    method: "POST",
  }));
}

export async function getGeminiIntegration(signal?: AbortSignal): Promise<GeminiIntegrationStatus> {
  return normalizeAiIntegration(await requestJson("/api/v1/integrations/gemini", { signal }));
}

export async function updateGeminiIntegration(apiKey: string): Promise<GeminiIntegrationStatus> {
  return normalizeAiIntegration(await requestJson("/api/v1/integrations/gemini", {
    method: "PUT",
    body: JSON.stringify({ api_key: apiKey }),
  }));
}

export async function testGeminiIntegration(): Promise<GeminiIntegrationStatus> {
  return normalizeAiIntegration(await requestJson("/api/v1/integrations/gemini/test", {
    method: "POST",
  }));
}


export function normalizeDirectStatus(value: unknown): DirectAiStatus {
  const row = record(value);
  const status = text(row.status, "not_configured");
  return {
    provider: "direct",
    label: text(row.label, "Gọi thẳng API (không qua n8n)"),
    route: text(row.route, "oil_agent_direct_to_provider"),
    configured: boolean(row.configured),
    status: (status === "verified" || status === "error" ? status : "not_configured"),
    baseUrl: nullableText(row.base_url ?? row.baseUrl),
    model: nullableText(row.model),
    apiKeyHint: nullableText(row.api_key_hint ?? row.apiKeyHint),
    verifiedAt: nullableText(row.verified_at ?? row.verifiedAt),
    lastError: nullableText(row.last_error ?? row.lastError),
  };
}

export async function getDirectIntegration(signal?: AbortSignal): Promise<DirectAiStatus> {
  return normalizeDirectStatus(await requestJson("/api/v1/integrations/direct", { signal }));
}

export async function updateDirectIntegration(
  baseUrl: string,
  model: string,
  apiKey: string,
): Promise<DirectAiStatus> {
  return normalizeDirectStatus(await requestJson("/api/v1/integrations/direct", {
    method: "PUT",
    body: JSON.stringify({ base_url: baseUrl, model, api_key: apiKey }),
  }));
}

export async function testDirectIntegration(): Promise<DirectAiStatus> {
  return normalizeDirectStatus(await requestJson("/api/v1/integrations/direct/test", { method: "POST" }));
}
