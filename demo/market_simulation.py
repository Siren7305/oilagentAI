"""Bộ dữ liệu thị trường dùng cho bản demo tĩnh.

Số liệu ở đây là dữ liệu MÔ PHỎNG (sinh bằng bộ sinh ngẫu nhiên có hạt giống cố
định), không phải giá thật của EIA. Mục đích duy nhất là để bản demo có đủ dữ
liệu cho mọi màn hình mà không cần cơ sở dữ liệu hay API bên ngoài.

Chuỗi Brent được dựng theo cách các yếu tố vĩ mô (DXY, VIX, S&P 500, lợi suất
10 năm, vàng) tác động **trễ một phiên** lên lợi suất dầu, nên bộ đặc trưng mà
pipeline sinh ra thực sự có tín hiệu để học — giống thị trường thật hơn là một
bước ngẫu nhiên thuần túy.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

SEED = 20260819
START = "2024-01-02"
END = "2026-08-18"
REPLAY_CUTOFF = date(2026, 6, 26)
REPLAY_TARGETS = [date(2026, 6, 29), date(2026, 6, 30), date(2026, 7, 1), date(2026, 7, 2), date(2026, 7, 3)]
SOURCE = "Dữ liệu mô phỏng cho bản demo"
START_PRICE = 79.5
END_PRICE = 68.4
# Cường độ của phần lợi suất dự báo được từ phiên trước.
SIGNAL_STRENGTH = 0.30


def _ou(rng: np.random.Generator, n: int, mean: float, theta: float, sigma: float, start: float) -> np.ndarray:
    """Chuỗi hồi quy về trung bình (Ornstein-Uhlenbeck rời rạc)."""

    values = np.empty(n)
    current = start
    for index in range(n):
        current += theta * (mean - current) + sigma * rng.standard_normal()
        values[index] = current
    return values


def build_market_frame() -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    dates = pd.bdate_range(START, END)
    n = len(dates)
    index = np.arange(n, dtype=float)

    # 1. Các yếu tố vĩ mô sinh trước, độc lập với dầu.
    equity_shock = rng.standard_normal(n)
    dxy_shock = rng.standard_normal(n)

    dxy = 102.8 + _ou(rng, n, 0.0, 0.010, 0.0, 0.6) + np.cumsum(0.052 * dxy_shock)
    dxy = 102.8 + (dxy - dxy.mean())
    dxy_return = np.diff(np.log(dxy), prepend=np.log(dxy[0]))

    vix = np.clip(_ou(rng, n, 16.5, 0.06, 0.85, 14.2) - 2.6 * np.minimum(equity_shock, 0), 10.0, 46.0)
    vix_change = np.diff(np.log(vix), prepend=np.log(vix[0]))

    sp_returns = 0.00050 + 0.0068 * equity_shock - 0.00035 * (vix - 16.5) / 16.5
    sp500 = 4780.0 * np.exp(np.cumsum(sp_returns))

    gold_returns = 0.00055 - 0.55 * dxy_return + 0.0072 * rng.standard_normal(n)
    gold = 2380.0 * np.exp(np.cumsum(gold_returns))

    us10y = np.clip(_ou(rng, n, 4.15, 0.02, 0.035, 3.88), 3.15, 5.05)
    us10y_change = np.diff(us10y, prepend=us10y[0])

    # 2. Biến động dầu theo cụm, quanh 1,4%/phiên.
    vol = 0.011 + 0.006 * (1 + np.sin(index / 41.0)) / 2
    vol = np.clip(vol + 0.0018 * _ou(rng, n, 0.0, 0.03, 1.0, 0.0), 0.006, 0.032)

    shock = rng.standard_normal(n)
    # Vài cú sốc nguồn cung để chuỗi không quá "trơn".
    for position, size in ((150, 3.1), (315, -2.8), (470, 2.6), (585, -2.2), (640, 1.9)):
        if position < n:
            shock[position] += size

    # 3. Lợi suất Brent: một phần dự báo được từ phiên trước, phần còn lại ngẫu nhiên.
    brent_returns = np.zeros(n)
    drift = 0.00012 + 0.00035 * np.sin(index / 120.0)
    for t in range(n):
        predictable = 0.0
        if t >= 1:
            # Hệ số cố ý nhỏ: tín hiệu chỉ đủ để mô hình nhỉnh hơn ngẫu nhiên,
            # đúng như mức có thể kỳ vọng trên dữ liệu giá hằng ngày.
            predictable = SIGNAL_STRENGTH * (
                -0.62 * dxy_return[t - 1]
                - 0.035 * vix_change[t - 1]
                + 0.16 * sp_returns[t - 1]
                - 0.0022 * us10y_change[t - 1] / 0.035
                - 0.085 * brent_returns[t - 1]
            )
        contemporaneous = -0.85 * dxy_return[t] + 0.11 * sp_returns[t]
        brent_returns[t] = drift[t] + predictable + contemporaneous + vol[t] * shock[t]
    # Xu hướng dài hạn được đặt lại để chuỗi kết thúc quanh mức giá tham chiếu,
    # thay vì trôi theo phần trung bình của các yếu tố vĩ mô.
    target_drift = np.log(END_PRICE / START_PRICE) / n
    brent_returns = brent_returns - brent_returns.mean() + target_drift
    brent = START_PRICE * np.exp(np.cumsum(brent_returns))

    # 4. Biến động hàm ý của dầu bám theo biến động thực tế vừa xảy ra.
    realised = pd.Series(brent_returns).rolling(10, min_periods=1).std().to_numpy()
    ovx = np.clip(24.0 + 900.0 * realised + 0.35 * (vix - 16.5) + _ou(rng, n, 0.0, 0.08, 0.9, 0.0), 18.0, 78.0)

    # 5. WTI bám Brent qua một chênh lệch hẹp quanh 4 USD.
    spread = _ou(rng, n, 4.0, 0.05, 0.16, 4.1)
    wti = brent - spread

    return pd.DataFrame(
        {
            "date": dates.date,
            "brent_close": np.round(brent, 2),
            "wti_close": np.round(wti, 2),
            "dxy_close": np.round(dxy, 2),
            "gold_close": np.round(gold, 2),
            "vix_close": np.round(vix, 2),
            "ovx_close": np.round(ovx, 2),
            "sp500_close": np.round(sp500, 2),
            "us10y_yield": np.round(us10y, 3),
        }
    )


def to_csv_bytes(frame: pd.DataFrame) -> bytes:
    """Tệp tải lên như một người dùng thật sẽ có: tiêu đề cột bằng tên thị trường."""

    export = frame.rename(
        columns={
            "date": "Date",
            "brent_close": "Brent Close",
            "wti_close": "WTI Close",
            "dxy_close": "DXY",
            "gold_close": "Gold",
            "vix_close": "VIX",
            "ovx_close": "OVX",
            "sp500_close": "S&P 500",
            "us10y_yield": "US10Y",
        }
    )
    export["Date"] = [value.isoformat() for value in export["Date"]]
    return export.to_csv(index=False).encode("utf-8")


def price_rows(frame: pd.DataFrame, benchmark: str, start: date | None = None, end: date | None = None) -> list[dict]:
    column = "brent_close" if benchmark == "brent" else "wti_close"
    rows = []
    for row in frame.itertuples(index=False):
        if start and row.date < start:
            continue
        if end and row.date > end:
            continue
        rows.append(
            {
                "trade_date": row.date.isoformat(),
                "close": float(getattr(row, column)),
                "source": SOURCE,
            }
        )
    return rows
