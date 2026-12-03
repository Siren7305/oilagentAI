/**
 * Default chart windows.
 *
 * Replay always shows the fixed demo week. Live is anchored on today in
 * Ho Chi Minh City — the timezone the data is published for — and reaches far
 * enough ahead to leave room for the five forecast sessions.
 */

import type { DashboardFilters } from "../types/api";

export const REPLAY_RANGE = {
  from: "2026-06-29",
  to: "2026-07-03",
};

const TIME_ZONE = "Asia/Ho_Chi_Minh";
const HISTORY_DAYS = 45;
const FORECAST_SESSIONS = 5;

function todayInMarketTimeZone(reference: Date): string {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: TIME_ZONE,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).formatToParts(reference).map(({ type, value }) => [type, value]),
  );
  return `${parts.year}-${parts.month}-${parts.day}`;
}

export function createLiveRange(reference = new Date()) {
  const asOf = new Date(`${todayInMarketTimeZone(reference)}T00:00:00Z`);
  const start = new Date(asOf);
  start.setUTCDate(start.getUTCDate() - HISTORY_DAYS);
  const end = new Date(asOf);
  let tradingSessions = 0;
  while (tradingSessions < FORECAST_SESSIONS) {
    end.setUTCDate(end.getUTCDate() + 1);
    if (end.getUTCDay() !== 0 && end.getUTCDay() !== 6) tradingSessions += 1;
  }
  return {
    from: start.toISOString().slice(0, 10),
    to: end.toISOString().slice(0, 10),
  };
}

export const DEFAULT_FILTERS: DashboardFilters = {
  mode: "replay",
  benchmark: "brent",
  ...REPLAY_RANGE,
};
