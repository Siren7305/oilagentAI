"""Chấm ma trận (mô hình × tầm dự báo) theo chỉ tiêu của từng hồ sơ rủi ro."""

from __future__ import annotations

from .profiles import MATRIX_COLUMNS, STRATEGY_PROFILES


def compact_horizon_metrics(rows: list[dict]) -> list[dict]:
    """Giữ đúng bảy chỉ tiêu quyết định cho mỗi cặp (mô hình, tầm dự báo)."""

    compact: list[dict] = []
    for row in rows or []:
        if not isinstance(row, dict) or row.get("horizon") is None:
            continue
        compact.append(
            {
                "model_name": row.get("model_name"),
                "horizon": int(row["horizon"]),
                **{key: row.get(key) for key, _, _ in MATRIX_COLUMNS},
                "observations": row.get("observations"),
            }
        )
    return sorted(compact, key=lambda item: (item["horizon"], str(item["model_name"])))


def horizons_in(rows: list[dict]) -> list[int]:
    return sorted({int(row["horizon"]) for row in rows if row.get("horizon") is not None})


def best_cell(rows: list[dict], strategy: str, horizon: int | None = None) -> dict | None:
    """Ô thắng của một hồ sơ: chỉ tiêu chính, hoà thì xét chỉ tiêu phụ.

    ``horizon=None`` nghĩa là quét toàn bộ ma trận, đúng như khi người dùng hỏi
    "đề xuất mô hình" mà chưa chốt tầm dự báo.
    """

    profile = STRATEGY_PROFILES[strategy]
    candidates = [
        row
        for row in rows
        if row.get(profile["primary"]) is not None
        and (horizon is None or row.get("horizon") == horizon)
    ]
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda row: (
            float(row[profile["primary"]]),
            float(row.get(profile["secondary"]) or 0.0),
        ),
    )


def peers_at(rows: list[dict], horizon: int, exclude: str | None = None) -> list[dict]:
    """Các mô hình còn lại ở cùng tầm dự báo, để so sánh trực tiếp."""

    return [
        row
        for row in rows
        if row.get("horizon") == horizon and row.get("model_name") != exclude
    ]
