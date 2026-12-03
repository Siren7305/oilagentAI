"""Phần văn bản đặt vào prompt: hồ sơ, ma trận và đề xuất đã chấm sẵn.

Viết thành chữ thay vì để trong khối JSON phía dưới prompt vì khối JSON đã được
lược bớt để vừa hạn mức token, còn đây là phần trợ lý bắt buộc phải đọc được.
"""

from __future__ import annotations

from .formatting import metric_text
from .profiles import MATRIX_COLUMNS, STRATEGY_ORDER, STRATEGY_PROFILES
from .scoring import best_cell, horizons_in


def render_profiles() -> str:
    lines = ["BA KỊCH BẢN CHIẾN LƯỢC VÀ CHỈ TIÊU QUYẾT ĐỊNH TƯƠNG ỨNG:"]
    for strategy in STRATEGY_ORDER:
        profile = STRATEGY_PROFILES[strategy]
        lines.append(
            f"- {profile['icon']} {profile['label']} ({profile['english']}) — dành cho "
            f"{profile['audience']}. Mục tiêu: {profile['goal']}. "
            f"Chỉ tiêu chính: {profile['primary']}; phụ: {profile['secondary']}; "
            f"chi phí phải nêu kèm: {profile['cost']}."
        )
    return "\n".join(lines) + "\n\n"


def render_matrix(rows: list[dict]) -> str:
    if not rows:
        return ""
    lines = [
        "MA TRẬN HIỆU SUẤT THEO TỪNG TẦM DỰ BÁO "
        "(tập kiểm tra độc lập, backend đã chấm, không được tính lại):"
    ]
    for row in rows:
        cells = " | ".join(
            f"{label} {metric_text(key, row.get(key))}" for key, label, _ in MATRIX_COLUMNS
        )
        observations = row.get("observations")
        suffix = f" | n={observations}" if observations else ""
        lines.append(f"- T+{row['horizon']} {row.get('model_name')}: {cells}{suffix}")
    return "\n".join(lines) + "\n\n"


def render_recommendations(rows: list[dict]) -> str:
    """Đề xuất đã chấm sẵn cho từng hồ sơ, cả toàn ma trận lẫn từng tầm dự báo."""

    if not rows:
        return ""
    horizons = horizons_in(rows)
    lines = [
        "ĐỀ XUẤT ĐÃ ĐƯỢC BACKEND CHẤM SẴN — trợ lý chỉ đọc lại, không được chọn khác:"
    ]
    for strategy in STRATEGY_ORDER:
        profile = STRATEGY_PROFILES[strategy]
        overall = best_cell(rows, strategy)
        if overall is None:
            continue
        primary, secondary, cost = profile["primary"], profile["secondary"], profile["cost"]
        lines.append(
            f"- {profile['icon']} {profile['label']}: quét toàn ma trận → "
            f"{overall.get('model_name')} tại T+{overall['horizon']} — "
            f"{primary} {metric_text(primary, overall.get(primary))}, "
            f"{secondary} {metric_text(secondary, overall.get(secondary))}, "
            f"chi phí kèm theo {cost} {metric_text(cost, overall.get(cost))}."
        )
        per_horizon = [
            f"T+{horizon} {cell.get('model_name')} ({metric_text(primary, cell.get(primary))})"
            for horizon in horizons
            if (cell := best_cell(rows, strategy, horizon)) is not None
        ]
        if per_horizon:
            lines.append(f"  Khi người dùng chốt tầm dự báo: {'; '.join(per_horizon)}.")
    return "\n".join(lines) + "\n\n"


def render_playbook(rows: list[dict]) -> str:
    if not rows:
        return ""
    return render_profiles() + render_matrix(rows) + render_recommendations(rows)
