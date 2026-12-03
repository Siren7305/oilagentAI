from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

# The workbench expectations live outside a test module, so ask pytest to
# rewrite their asserts too; otherwise a failure there shows no values.
pytest.register_assert_rewrite(
    "workbench_payload_expectations",
    "workbench_analysis_expectations",
    "workbench_api_expectations",
)


@pytest.fixture
def price_frame():
    dates = pd.bdate_range("2023-01-02", periods=420)
    index = np.arange(len(dates), dtype=float)
    close = 72.0 + 0.015 * index + 2.5 * np.sin(index / 17.0) + 0.4 * np.cos(index / 5.0)
    return pd.DataFrame({"trade_date": dates, "close": close})


@pytest.fixture
def rows_from_frame(price_frame):
    return [
        {
            "benchmark": "brent",
            "trade_date": row.trade_date.date(),
            "close": float(row.close),
            "source": "test-source",
        }
        for row in price_frame.itertuples(index=False)
    ]
