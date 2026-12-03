// Defensive coercion for values arriving from the API.

export type JsonRecord = Record<string, unknown>;

import type {
  TrendDirection,
} from "../types/api";

export function record(value: unknown): JsonRecord {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as JsonRecord) : {};
}

export function array(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

export function text(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

export function nullableText(value: unknown): string | null {
  return typeof value === "string" && value.trim() ? value : null;
}

export function number(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

export function percentRatio(value: unknown): number | null {
  const parsed = number(value);
  return parsed == null ? null : parsed * 100;
}

export function boolean(value: unknown): boolean {
  return value === true || value === 1 || value === "true";
}

export function trendDirection(value: unknown): TrendDirection | null {
  return value === "up" || value === "down" || value === "flat" ? value : null;
}
