/**
 * Shared setup for the App integration tests.
 *
 * Every one of them renders the whole shell, so they all need the same fixed
 * clock, clean browser storage and a fetch stub that answers the two calls the
 * first render makes.
 */

import { afterEach, beforeEach, vi } from "vitest";
import { activeWorkbenchPayload, dashboardPayload } from "./fixtures";

export function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

/** Replaces the fetch stub for one test, keyed on the requested URL. */
export function respondWith(handler: (url: string) => Response | Promise<Response>) {
  vi.mocked(globalThis.fetch).mockImplementation(async (input) => handler(String(input)));
}

export function setupAppTest() {
  beforeEach(() => {
    // The live range is derived from the current date. Without a fixed clock
    // the test breaks on any day where today - 45 lands on the replay range,
    // which is exactly what happened on 2026-08-15.
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.setSystemTime(new Date("2026-07-06T08:00:00Z"));
    window.sessionStorage.clear();
    window.localStorage.clear();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/v1/workbench/active")) {
        if (url.includes("target=wti")) return jsonResponse({ status: "empty", target: "wti" });
        return jsonResponse(activeWorkbenchPayload);
      }
      return jsonResponse(dashboardPayload);
    });
  });

  afterEach(() => {
    vi.useRealTimers();
  });
}
