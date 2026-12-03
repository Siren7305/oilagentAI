"""Câu trả lời tất định cho từng hồ sơ, dùng khi không gọi được nhà cung cấp."""

from __future__ import annotations

from .formatting import metric_text, model_label, ratio
from .profiles import METRIC_LABELS, STRATEGY_ORDER, STRATEGY_PROFILES
from .scoring import best_cell, peers_at

# Khoảng cách nhỏ hơn mức này giữa hai mô hình nằm trong nhiễu thống kê.
TIE_TOLERANCE = 0.01
# Dưới mức này, ROC-AUC nghĩa là phân tách kém hơn chọn ngẫu nhiên.
RANDOM_GUESS_AUC = 0.5


def _cost_sentence(rows: list[dict], pick: dict, profile: dict) -> str:
    """Câu về chi phí phải trả.

    Ô thắng không phải lúc nào cũng thua ở chỉ tiêu chi phí; khi nó không thua,
    viết "chỉ đạt X" là sai nghĩa, nên hai trường hợp được tách riêng.
    """

    cost = profile["cost"]
    label = METRIC_LABELS.get(cost, cost)
    value = pick.get(cost)
    peers = peers_at(rows, int(pick["horizon"]), pick.get("model_name"))
    better = [row for row in peers if row.get(cost) is not None and value is not None and float(row[cost]) > float(value)]
    if not better:
        return (
            f"Ở tầm dự báo này không có đánh đổi rõ rệt: {label} đạt "
            f"{metric_text(cost, value)}, không thua mô hình nào trong ba mô hình. "
            f"Dù vậy về bản chất {profile['cost_note']}."
        )
    leader = max(better, key=lambda row: float(row[cost]))
    return (
        f"Đánh đổi: {label} chỉ đạt {metric_text(cost, value)}, thấp hơn "
        f"{model_label(leader.get('model_name'))} ({metric_text(cost, leader.get(cost))}) — "
        f"{profile['cost_note']}."
    )


def _tie_warning(rows: list[dict], pick: dict, profile: dict, tolerance: float = TIE_TOLERANCE) -> str | None:
    """Cảnh báo khi mô hình đứng nhì bám sát: khoảng cách nằm trong nhiễu."""

    primary = profile["primary"]
    value = pick.get(primary)
    peers = [row for row in peers_at(rows, int(pick["horizon"]), pick.get("model_name")) if row.get(primary) is not None]
    if value is None or not peers:
        return None
    runner_up = max(peers, key=lambda row: float(row[primary]))
    if float(value) - float(runner_up[primary]) > tolerance:
        return None
    return (
        f"Lưu ý: {model_label(runner_up.get('model_name'))} bám sát với "
        f"{metric_text(primary, runner_up.get(primary))}; khoảng cách quá nhỏ nên hai mô hình "
        "gần như tương đương ở tiêu chí này."
    )


def _headline(pick: dict, profile: dict, horizon: int | None, chosen_horizon: int) -> str:
    scope = (
        f"tại mốc T+{chosen_horizon}"
        if horizon is not None
        else f"quét toàn bộ ma trận, điểm rơi tốt nhất là T+{chosen_horizon}"
    )
    return (
        f"{profile['icon']} {profile['label']} — {scope}: đề xuất mô hình "
        f"{model_label(pick.get('model_name'))}."
    )


def _decision_sentence(rows: list[dict], pick: dict, profile: dict, chosen_horizon: int) -> str:
    primary, secondary = profile["primary"], profile["secondary"]
    comparison = "; ".join(
        f"{model_label(row.get('model_name'))} {metric_text(primary, row.get(primary))}"
        for row in peers_at(rows, chosen_horizon, pick.get("model_name"))
    )
    return (
        f"Với mục tiêu {profile['goal']}, chỉ tiêu quyết định là "
        f"{METRIC_LABELS.get(primary, primary)}: {model_label(pick.get('model_name'))} đạt "
        f"{metric_text(primary, pick.get(primary))}"
        + (f", so với {comparison}" if comparison else "")
        + f". {METRIC_LABELS.get(secondary, secondary)} đạt "
        f"{metric_text(secondary, pick.get(secondary))}."
    )


def _caveats(pick: dict) -> list[str]:
    parts = []
    auc = pick.get("roc_auc")
    if auc is not None and float(auc) < RANDOM_GUESS_AUC:
        parts.append(
            f"Cảnh báo: ROC-AUC của ô này là {ratio(auc)}, dưới 0,5 nghĩa là khả năng phân tách "
            "kém hơn chọn ngẫu nhiên; hãy coi đây là tham chiếu chứ không phải căn cứ vững."
        )
    observations = pick.get("observations")
    if observations:
        parts.append(
            f"Số quan sát trên tập kiểm tra là {observations}; chênh lệch nhỏ giữa các mô hình "
            "có thể nằm trong khoảng nhiễu."
        )
    return parts


def strategy_answer(rows: list[dict], strategy: str, horizon: int | None) -> str | None:
    profile = STRATEGY_PROFILES[strategy]
    pick = best_cell(rows, strategy, horizon)
    if pick is None:
        return None
    chosen_horizon = int(pick["horizon"])
    parts = [
        _headline(pick, profile, horizon, chosen_horizon),
        _decision_sentence(rows, pick, profile, chosen_horizon),
    ]
    extra = profile.get("extra") or ()
    if extra:
        parts.append(
            "Cân đối hai chiều của chính mô hình này: "
            + ", ".join(
                f"{METRIC_LABELS.get(key, key)} {metric_text(key, pick.get(key))}" for key in extra
            )
            + "."
        )
    parts.append(_cost_sentence(rows, pick, profile))
    tie = _tie_warning(rows, pick, profile)
    if tie:
        parts.append(tie)
    parts.extend(_caveats(pick))
    return " ".join(parts)


def strategy_menu(rows: list[dict]) -> str | None:
    """Ba phương án kèm số, dùng khi người dùng hỏi chung mà chưa nêu mục đích."""

    if not rows:
        return None
    blocks = [
        "Hệ thống đã quét toàn bộ ma trận hiệu suất của Logistic Regression, XGBoost và "
        "LightGBM trên các tầm dự báo đã chạy. Tuỳ mục đích sử dụng, đây là ba phương án:"
    ]
    blocks.extend(
        answer
        for strategy in STRATEGY_ORDER
        if (answer := strategy_answer(rows, strategy, None)) is not None
    )
    blocks.append(
        "Bạn đang theo hồ sơ nào trong ba hồ sơ trên, và cần tầm dự báo mấy phiên? "
        "Cho biết mục đích thì tôi chốt được một phương án duy nhất."
    )
    return "\n\n".join(blocks)
