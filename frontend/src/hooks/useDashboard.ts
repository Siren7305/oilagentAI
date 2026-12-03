import { useCallback, useEffect, useState } from "react";
import { getDashboard } from "../lib/api";
import type { DashboardData, DashboardFilters } from "../types/api";

export function useDashboard(filters: DashboardFilters) {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [revision, setRevision] = useState(0);

  const refresh = useCallback(() => setRevision((value) => value + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    getDashboard(filters, controller.signal)
      .then(setData)
      .catch((reason: unknown) => {
        if (reason instanceof DOMException && reason.name === "AbortError") return;
        setError(reason instanceof Error ? reason.message : "Không thể tải dữ liệu dashboard.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [filters.mode, filters.benchmark, filters.from, filters.to, revision]);

  useEffect(() => {
    if (filters.mode !== "live") return;
    const timer = window.setInterval(() => setRevision((value) => value + 1), 5 * 60 * 1000);
    return () => window.clearInterval(timer);
  }, [filters.mode]);

  return { data, loading, error, refresh };
}
