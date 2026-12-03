"""Đọc mục đích sử dụng và tầm dự báo ra khỏi câu hỏi của người dùng."""

from __future__ import annotations

import re

from .profiles import STRATEGY_PROFILES

_HORIZON_PATTERNS = (
    re.compile(r"t\s*\+\s*(\d)"),
    re.compile(r"(\d)\s*(?:phiên|phien|ngày|ngay)"),
)


def detect_strategy(question: str) -> str | None:
    """Đoán hồ sơ rủi ro từ câu hỏi; None khi người dùng chưa nêu mục đích."""

    text = question.casefold()
    scores = {
        strategy: sum(1 for keyword in profile["keywords"] if keyword in text)
        for strategy, profile in STRATEGY_PROFILES.items()
    }
    best = max(scores, key=lambda key: scores[key])
    if scores[best] == 0:
        return None
    # Hai hồ sơ cùng điểm nghĩa là câu hỏi mơ hồ; coi như chưa nêu mục đích.
    if sum(1 for value in scores.values() if value == scores[best]) > 1:
        return None
    return best


def detect_horizon(question: str, allowed: list[int]) -> int | None:
    """Rút tầm dự báo từ 'T+4', '4 phiên tới', '4 ngày'… và chỉ nhận tầm đã chạy."""

    text = question.casefold()
    for pattern in _HORIZON_PATTERNS:
        for match in pattern.finditer(text):
            horizon = int(match.group(1))
            if horizon in allowed:
                return horizon
    return None
