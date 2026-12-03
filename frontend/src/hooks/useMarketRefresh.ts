/** Pull fresh EIA observations for one benchmark, then reload the dashboard. */

import { useState } from "react";
import { refreshMarketData } from "../lib/api";
import type { Benchmark } from "../types/api";

const REFRESH_DAYS = 7;
const DEFAULT_HORIZON = 5;

export function useMarketRefresh(benchmark: Benchmark, reload: () => void) {
  const [refreshing, setRefreshing] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const refresh = async () => {
    if (refreshing) return;
    setRefreshing(true);
    setMessage(null);
    try {
      const result = await refreshMarketData([benchmark], REFRESH_DAYS);
      setMessage(
        result.message
          ?? `Đã cập nhật ${result.ingestedRows} dòng dữ liệu EIA; dự báo giữ đủ ${result.forecasts[0]?.horizon ?? DEFAULT_HORIZON} phiên.`,
      );
      reload();
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Không thể cập nhật dữ liệu EIA lúc này.");
    } finally {
      setRefreshing(false);
    }
  };

  return { refreshing, message, refresh, clearMessage: () => setMessage(null) };
}
