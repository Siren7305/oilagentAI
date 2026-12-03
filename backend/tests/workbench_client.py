"""A test client and a market file, shared by the workbench test modules."""

from __future__ import annotations

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

INTERNAL_TOKEN = "test-internal-token"


def make_client(tmp_path, **overrides) -> TestClient:
    values = {
        "database_url": f"sqlite:///{tmp_path / 'workbench.db'}",
        "internal_api_token": INTERNAL_TOKEN,
    }
    values.update(overrides)
    return TestClient(create_app(Settings(**values)))


def market_csv(rows: int = 260) -> bytes:
    dates = pd.bdate_range("2024-01-02", periods=rows)
    index = np.arange(rows, dtype=float)
    # Multiple cycles ensure that every walk-forward training fold has up/down classes.
    brent = 78.0 + 0.012 * index + 3.2 * np.sin(index / 5.5) + 0.8 * np.cos(index / 2.7)
    wti = brent - 4.0 + 0.5 * np.sin(index / 8.0)
    dxy = 103.0 + 0.8 * np.cos(index / 11.0)
    frame = pd.DataFrame(
        {
            "Date": dates.strftime("%Y-%m-%d"),
            "Brent Price": brent,
            "WTI": wti,
            "DXY": dxy,
        }
    )
    return frame.to_csv(index=False).encode("utf-8")
