"""Bộ dữ liệu thị trường dùng cho bản demo tĩnh: tệp ABCD.xlsx của dự án.

Khác với `market_simulation.py` (bộ sinh ngẫu nhiên, giữ lại làm phương án dự
phòng khi không có tệp dữ liệu), module này đọc thẳng bộ dữ liệu thật:
Brent/WTI cùng sáu biến vĩ mô, 2.194 phiên giao dịch từ 2018-01-02 đến
2026-05-29. Nhờ vậy mọi con số trên bản demo — chuỗi giá, replay, dự báo,
kết quả huấn luyện — đều tính trên dữ liệu thật.

Đường dẫn tệp có thể đổi bằng biến môi trường DEMO_DATASET.
"""

from __future__ import annotations

import os
from datetime import date
from functools import lru_cache
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

DATASET_PATH = Path(os.environ.get("DEMO_DATASET") or (ROOT / "ABCD.xlsx"))
DATASET_SHEET = os.environ.get("DEMO_DATASET_SHEET") or "R1"
SOURCE = "Bộ dữ liệu ABCD.xlsx"

# Bố cục mốc thời gian của bản demo: 5 phiên cuối trước mốc replay dùng để chấm
# điểm replay, phần còn lại là dữ liệu "live" chạy tới phiên cuối cùng.
REPLAY_LENGTH = 5
LIVE_SESSIONS = 33

COLUMNS = [
    "date",
    "brent_close",
    "wti_close",
    "dxy_close",
    "gold_close",
    "vix_close",
    "ovx_close",
    "sp500_close",
    "us10y_yield",
]


@lru_cache(maxsize=1)
def build_market_frame() -> pd.DataFrame:
    """Đọc tệp dữ liệu, giữ nguyên giá trị, chỉ chuẩn hoá kiểu ngày và thứ tự cột."""

    if not DATASET_PATH.exists():
        raise SystemExit(
            f"Không tìm thấy bộ dữ liệu {DATASET_PATH}. "
            "Đặt tệp ABCD.xlsx ở gốc dự án hoặc trỏ biến môi trường DEMO_DATASET tới tệp khác."
        )
    frame = pd.read_excel(DATASET_PATH, sheet_name=DATASET_SHEET, engine="openpyxl")
    missing = [column for column in COLUMNS if column not in frame.columns]
    if missing:
        raise SystemExit(f"{DATASET_PATH.name} thiếu cột: {', '.join(missing)}")
    frame = frame[COLUMNS].copy()
    frame["date"] = pd.to_datetime(frame["date"]).dt.date
    frame = frame.dropna(subset=["date"]).drop_duplicates(subset=["date"]).sort_values("date")
    return frame.reset_index(drop=True)


@lru_cache(maxsize=1)
def trading_days() -> list[date]:
    return list(build_market_frame()["date"])


def _milestones() -> tuple[date, list[date], date]:
    days = trading_days()
    needed = LIVE_SESSIONS + REPLAY_LENGTH + 1
    if len(days) < needed:
        raise SystemExit(f"Bộ dữ liệu chỉ có {len(days)} phiên, cần ít nhất {needed} phiên cho bản demo")
    targets = days[-(LIVE_SESSIONS + REPLAY_LENGTH) : -LIVE_SESSIONS]
    return days[-(LIVE_SESSIONS + REPLAY_LENGTH + 1)], targets, days[-1]


REPLAY_CUTOFF, REPLAY_TARGETS, LAST_TRADE_DATE = _milestones()
FIRST_TRADE_DATE = trading_days()[0]


def dataset_upload() -> tuple[str, bytes]:
    """Đúng tệp mà người dùng sẽ kéo thả vào màn hình 'Nguồn & dữ liệu'."""

    return DATASET_PATH.name, DATASET_PATH.read_bytes()


def price_rows(frame: pd.DataFrame, benchmark: str, start: date | None = None, end: date | None = None) -> list[dict]:
    column = "brent_close" if benchmark == "brent" else "wti_close"
    rows = []
    for row in frame.itertuples(index=False):
        if start and row.date < start:
            continue
        if end and row.date > end:
            continue
        close = float(getattr(row, column))
        # 20/04/2020 giá WTI đóng cửa âm (-36,98). Bảng giá của backend chỉ nhận
        # giá dương nên phiên đó bị bỏ khỏi chuỗi giá; tệp huấn luyện vẫn giữ
        # nguyên giá trị gốc.
        if close <= 0:
            continue
        rows.append(
            {
                "trade_date": row.date.isoformat(),
                "close": close,
                "source": SOURCE,
            }
        )
    return rows
