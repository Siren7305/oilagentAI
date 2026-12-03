"""Hồ sơ rủi ro, ma trận hiệu suất và câu trả lời chiến lược.

    profiles.py    ba hồ sơ và chỉ tiêu quyết định của từng hồ sơ
    scoring.py     chấm ma trận (mô hình × tầm dự báo), chọn ô thắng
    intent.py      đọc hồ sơ và tầm dự báo ra khỏi câu hỏi
    playbook.py    phần văn bản đưa vào prompt của nhà cung cấp
    answers.py     câu trả lời tất định khi không gọi được nhà cung cấp
    formatting.py  cách viết số trong mọi câu trả lời
"""

from __future__ import annotations

from .answers import strategy_answer, strategy_menu
from .formatting import metric_text, model_label, percent, ratio
from .intent import detect_horizon, detect_strategy
from .playbook import render_matrix, render_playbook, render_profiles, render_recommendations
from .profiles import MATRIX_COLUMNS, METRIC_LABELS, STRATEGY_ORDER, STRATEGY_PROFILES
from .scoring import best_cell, compact_horizon_metrics, horizons_in, peers_at

__all__ = [
    "MATRIX_COLUMNS",
    "METRIC_LABELS",
    "STRATEGY_ORDER",
    "STRATEGY_PROFILES",
    "best_cell",
    "compact_horizon_metrics",
    "detect_horizon",
    "detect_strategy",
    "horizons_in",
    "metric_text",
    "model_label",
    "peers_at",
    "percent",
    "ratio",
    "render_matrix",
    "render_playbook",
    "render_profiles",
    "render_recommendations",
    "strategy_answer",
    "strategy_menu",
]
