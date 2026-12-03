// Provider credential status payloads.
export type AiProvider = "google_gemini" | "openai" | "groq" | "direct";

export interface DirectAiStatus {
  provider: "direct";
  label: string;
  route: string;
  configured: boolean;
  status: "not_configured" | "verified" | "error";
  baseUrl: string | null;
  model: string | null;
  apiKeyHint: string | null;
  verifiedAt: string | null;
  lastError: string | null;
}

export interface AiIntegrationStatus {
  provider: AiProvider;
  label: string;
  route: string;
  configured: boolean;
  status: "not_configured" | "verified" | "error";
  apiKeyHint: string | null;
  model: string;
  verifiedAt: string | null;
  lastError: string | null;
  canConfigure: boolean;
}

export type GeminiIntegrationStatus = AiIntegrationStatus;
