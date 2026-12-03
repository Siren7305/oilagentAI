// Single fetch wrapper; every endpoint goes through it.

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

import { record, text } from "./coerce";

export async function requestJson(path: string, init?: RequestInit): Promise<unknown> {
  const hasBody = init?.body != null;
  const multipart = typeof FormData !== "undefined" && init?.body instanceof FormData;
  const response = await fetch(path, {
    credentials: "same-origin",
    headers: { ...(hasBody && !multipart ? { "Content-Type": "application/json" } : {}), ...init?.headers },
    ...init,
  });
  if (!response.ok) {
    let message = `Yêu cầu thất bại (${response.status})`;
    try {
      const error = record(await response.json());
      message = text(error.detail ?? error.message, message);
    } catch {
      // Response không có JSON hợp lệ.
    }
    throw new ApiError(message, response.status);
  }
  if (response.status === 204) return null;
  return response.json();
}
