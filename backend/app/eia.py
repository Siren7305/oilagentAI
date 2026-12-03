from __future__ import annotations

from datetime import date, datetime, timezone
from io import BytesIO

import httpx
import pandas as pd


SERIES = {"brent": "RBRTE", "wti": "RWTC"}
OFFICIAL_XLS = {
    "brent": "https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls",
    "wti": "https://www.eia.gov/dnav/pet/hist_xls/RWTCd.xls",
}
API_URL = "https://api.eia.gov/v2/petroleum/pri/spt/data/"


class EIAError(RuntimeError):
    pass


class EIAClient:
    """Client for EIA daily spot prices with a strictly official XLS fallback."""

    def __init__(self, api_key: str | None, timeout: float = 30.0, transport=None):
        self.api_key = api_key
        self.timeout = timeout
        self.transport = transport

    def fetch(self, benchmark: str, start: date, end: date | None = None) -> list[dict]:
        if benchmark not in SERIES:
            raise ValueError(f"Unsupported benchmark: {benchmark}")
        if self.api_key:
            return self._fetch_api(benchmark, start, end)
        return self._fetch_official_xls(benchmark, start, end)

    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=self.timeout, follow_redirects=True, transport=self.transport)

    def _fetch_api(self, benchmark: str, start: date, end: date | None) -> list[dict]:
        offset = 0
        length = 5000
        rows: list[dict] = []
        while True:
            params: list[tuple[str, str | int]] = [
                ("api_key", self.api_key or ""),
                ("frequency", "daily"),
                ("data[0]", "value"),
                ("facets[series][]", SERIES[benchmark]),
                ("start", start.isoformat()),
                ("sort[0][column]", "period"),
                ("sort[0][direction]", "asc"),
                ("offset", offset),
                ("length", length),
            ]
            if end:
                params.append(("end", end.isoformat()))
            with self._client() as client:
                response = client.get(API_URL, params=params)
            try:
                response.raise_for_status()
                payload = response.json()["response"]
                page = payload["data"]
            except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
                raise EIAError(f"EIA API request failed: {exc}") from exc
            for item in page:
                parsed = self._normalize_item(item, benchmark, "EIA Open Data API v2")
                if parsed:
                    rows.append(parsed)
            offset += len(page)
            total = int(payload.get("total", len(rows)))
            if not page or offset >= total:
                break
        return self._dedupe(rows)

    def _fetch_official_xls(self, benchmark: str, start: date, end: date | None) -> list[dict]:
        url = OFFICIAL_XLS[benchmark]
        with self._client() as client:
            response = client.get(url)
        try:
            response.raise_for_status()
            frame = pd.read_excel(BytesIO(response.content), sheet_name="Data 1", skiprows=2)
        except (httpx.HTTPError, ValueError, ImportError) as exc:
            raise EIAError(f"Official EIA workbook request failed: {exc}") from exc
        if frame.shape[1] < 2:
            raise EIAError("Official EIA workbook did not contain date/value columns")
        frame = frame.iloc[:, :2].copy()
        frame.columns = ["period", "value"]
        frame["period"] = pd.to_datetime(frame["period"], errors="coerce")
        frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        frame = frame.dropna()
        frame = frame[frame["period"].dt.date >= start]
        if end:
            frame = frame[frame["period"].dt.date <= end]
        rows = [
            {
                "benchmark": benchmark,
                "trade_date": item.period.date(),
                "close": float(item.value),
                "source": url,
                "fetched_at": datetime.now(timezone.utc),
            }
            for item in frame.itertuples(index=False)
        ]
        return self._dedupe(rows)

    @staticmethod
    def _normalize_item(item: dict, benchmark: str, source: str) -> dict | None:
        try:
            trade_date = date.fromisoformat(str(item["period"])[:10])
            close = float(item["value"])
        except (KeyError, TypeError, ValueError):
            return None
        if close <= 0:
            return None
        return {
            "benchmark": benchmark,
            "trade_date": trade_date,
            "close": close,
            "source": source,
            "fetched_at": datetime.now(timezone.utc),
        }

    @staticmethod
    def _dedupe(rows: list[dict]) -> list[dict]:
        keyed = {(row["benchmark"], row["trade_date"]): row for row in rows}
        return sorted(keyed.values(), key=lambda row: row["trade_date"])

