from __future__ import annotations

from datetime import date

import httpx

from app.eia import EIAClient


def test_eia_api_paginates_and_deduplicates():
    def handler(request: httpx.Request):
        offset = int(request.url.params["offset"])
        if offset == 0:
            data = [
                {"period": "2026-06-26", "series": "RBRTE", "value": "70.10"},
                {"period": "2026-06-27", "series": "RBRTE", "value": None},
            ]
        else:
            data = [{"period": "2026-06-26", "series": "RBRTE", "value": "70.20"}]
        return httpx.Response(200, json={"response": {"total": 3, "data": data}})

    client = EIAClient("test-key", transport=httpx.MockTransport(handler))
    rows = client.fetch("brent", date(2026, 6, 1))
    assert rows == [
        {
            "benchmark": "brent",
            "trade_date": date(2026, 6, 26),
            "close": 70.20,
            "source": "EIA Open Data API v2",
            "fetched_at": rows[0]["fetched_at"],
        }
    ]


def test_eia_normalizer_rejects_invalid_value():
    assert EIAClient._normalize_item({"period": "2026-01-01", "value": "-1"}, "wti", "EIA") is None
    assert EIAClient._normalize_item({"period": "bad", "value": "70"}, "wti", "EIA") is None

