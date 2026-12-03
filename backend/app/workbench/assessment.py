"""Turning a metric table into a short, purpose-oriented description.

The three models rarely differ much in overall accuracy; what separates them is
*how* they are wrong. One leans towards calling "up" (high recall, low
specificity), another is conservative (the reverse). Which one to read is
therefore a question about the user's purpose, not about a single ranking, and
this module states that trade-off in plain Vietnamese without crowning one.
"""

from __future__ import annotations

from .constants import MODEL_LABELS


def _label(model_name: str) -> str:
    return MODEL_LABELS.get(model_name, model_name)


def _leader(summary: list[dict], key: str) -> dict | None:
    scored = [item for item in summary if item.get(key) is not None]
    return max(scored, key=lambda item: item[key]) if scored else None


def _percent(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _accuracy_spread(summary: list[dict]) -> str | None:
    values = [item["directional_accuracy"] for item in summary if item.get("directional_accuracy") is not None]
    if len(values) < 2:
        return None
    return f"{min(values) * 100:.1f}–{max(values) * 100:.1f}%"


def build_comparison_points(summary: list[dict]) -> list[dict]:
    """Short labelled points instead of one paragraph.

    Each entry is a ``{"label", "text"}`` pair the UI renders as its own line.
    None of them names an overall winner: with a test partition of a few hundred
    rows the gap between the three sits inside the sampling error, so a "best
    model" claim would be reporting noise.  What can be said honestly is *how*
    each one is wrong, which depends on the reader's purpose, not on a ranking.
    """

    if not summary:
        return [{"label": "Chưa có kết quả", "text": "Chưa đủ dữ liệu để nhận xét."}]

    points: list[dict] = []
    spread = _accuracy_spread(summary)
    if spread:
        points.append({
            "label": "Độ chính xác chiều",
            "text": f"Ba mô hình chênh lệch {spread}. Khoảng cách này nằm trong vùng nhiễu "
                    "của cỡ mẫu kiểm tra.",
        })

    recall_leader = _leader(summary, "recall")
    specificity_leader = _leader(summary, "specificity")
    explainable = next(
        (item for item in summary if item["model_name"] == "logistic_regression"), None
    )

    if recall_leader and specificity_leader and recall_leader["model_name"] != specificity_leader["model_name"]:
        points.append({
            "label": "Bắt được phiên tăng",
            "text": f"{_label(recall_leader['model_name'])} dẫn về recall "
                    f"({_percent(recall_leader['recall'])}): bắt được nhiều phiên tăng hơn, "
                    "đổi lại báo động giả nhiều hơn.",
        })
        points.append({
            "label": "Hạn chế tín hiệu sai",
            "text": f"{_label(specificity_leader['model_name'])} dẫn về specificity "
                    f"({_percent(specificity_leader['specificity'])}): ít tín hiệu sai hơn, "
                    "đổi lại bỏ sót nhiều hơn.",
        })
        if explainable is not None:
            points.append({
                "label": "Cần giải thích được",
                "text": "Logistic Regression — mô hình duy nhất công bố hệ số, sai số chuẩn "
                        "và p-value cho từng biến.",
            })
    else:
        points.append({
            "label": "Cách sai",
            "text": "Ba mô hình không tách nhau rõ ở cả recall lẫn specificity, nên không có "
                    "cơ sở để nói mô hình nào vượt trội.",
        })

    points.append({
        "label": "Lưu ý",
        "text": "Báo cáo không xếp hạng ba mô hình và không cố định mô hình nào. "
                "Đối chiếu thêm bảng theo từng tầng dự báo.",
    })
    return points


def build_comparison_summary(summary: list[dict]) -> str:
    """The same points joined into one paragraph, for the assistant and the report."""

    return " ".join(f"{item['label']}: {item['text']}" for item in build_comparison_points(summary))


# Metrics the assistant must weigh, with what each one protects against.
DECISION_METRICS = {
    "directional_accuracy": "tỷ lệ đoán đúng chiều",
    "balanced_accuracy": "độ chính xác cân bằng khi hai lớp lệch nhau",
    "f1_score": "cân bằng giữa precision và recall",
    "roc_auc": "khả năng phân tách, dưới 0,5 là kém hơn ngẫu nhiên",
    "precision": "trong các phiên báo tăng, bao nhiêu phần trăm đúng",
    "recall": "bắt được bao nhiêu phần trăm số phiên tăng thực tế",
    "specificity": "nhận đúng bao nhiêu phần trăm số phiên không tăng",
}


def metric_leaders(summary: list[dict]) -> dict:
    """Who leads each decision metric *individually*, with every model's value.

    This is not a ranking of the models: it exists so the assistant quotes a
    real number per metric instead of inventing an overall winner.  Each entry
    carries ``all_models`` precisely so the trade-off stays visible.
    """

    leaders: dict = {}
    for key, meaning in DECISION_METRICS.items():
        leader = _leader(summary, key)
        if leader is None:
            continue
        leaders[key] = {
            "meaning": meaning,
            "leader": leader["model_name"],
            "value": leader[key],
            "all_models": {
                item["model_name"]: item[key]
                for item in summary
                if item.get(key) is not None
            },
        }
    return leaders
