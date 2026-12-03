"""Deterministic answers used when no provider is reachable.

Every answer is read from the context the backend already assembled, so the
fallback can never state a number the database does not hold.
"""

from __future__ import annotations

from . import strategies

# Cách hỏi cho thấy người dùng muốn được chốt một mô hình, không chỉ xem số liệu.
RECOMMENDATION_TOKENS = (
    "đề xuất", "de xuat", "tư vấn", "tu van", "khuyến nghị", "khuyen nghi",
    "nên dùng", "nen dung", "nên chọn", "nen chon", "chọn mô hình", "chon mo hinh",
    "chọn model", "chon model", "mô hình nào", "mo hinh nao", "model nào", "model nao",
    "áp dụng", "ap dung", "phù hợp nhất", "phu hop nhat",
)

# Tên gọi các mô hình; câu hỏi về hiệu suất mô hình nhận diện qua nhóm này.
MODEL_NAME_TOKENS = ("mô hình", "mo hinh", "model", "xgboost", "lightgbm", "logistic")
# Nhóm rộng hơn, dùng để nhận ra câu hỏi kịch bản có nhắc tới mô hình.
MODEL_TOKENS = (*MODEL_NAME_TOKENS, "thuật toán", "thuat toan")

PRICE_TOKENS = ("giá", "gia", "price", "hiện tại", "hôm nay")
FORECAST_TOKENS = ("dự báo", "du bao", "forecast", "5 phiên", "5 phien")
FEATURE_TOKENS = (
    "trích biến", "trich bien", "biến gì", "bien gi", "đặc trưng", "dac trung",
    "feature", "ánh xạ", "anh xa",
)
SPLIT_TOKENS = ("80/20", "80-20", "test", "holdout", "kiểm tra", "kiem tra", "xác thực", "xac thuc")
SOURCE_TOKENS = ("nguồn", "nguon", "eia", "dữ liệu", "du lieu", "cập nhật", "cap nhat")

MAX_LISTED_FEATURES = 30

# Chỉ tiêu in kèm mỗi mô hình; cờ cuối là "đọc theo phần trăm".
MODEL_CRITERIA = (
    ("directional_accuracy", "đúng hướng", True),
    ("balanced_accuracy", "cân bằng", True),
    ("f1_score", "F1", True),
    ("roc_auc", "AUC", False),
)

MENU_ANSWER = (
    "Tôi có thể giải đáp dựa trên giá gần nhất, dự báo 5 phiên, kết quả 80/20, "
    "mô hình và nguồn dữ liệu. Bạn muốn xem phần nào?"
)


def _mentions(question: str, tokens: tuple[str, ...]) -> bool:
    return any(token in question for token in tokens)


def _strategy_answer(question: str, workbench: dict) -> str | None:
    """Trả lời theo ba kịch bản rủi ro khi câu hỏi là xin đề xuất mô hình."""

    q = question.casefold()
    wants_recommendation = _mentions(q, RECOMMENDATION_TOKENS)
    strategy = strategies.detect_strategy(question)
    if not wants_recommendation and not (strategy and _mentions(q, MODEL_TOKENS)):
        return None
    rows = workbench.get("holdout_by_horizon") or []
    if not rows:
        return (
            "Chưa có kết quả chạy mô hình theo từng tầm dự báo nên tôi chưa chấm được ba kịch bản "
            "phòng vệ, theo đà và cân bằng. Hãy tải dữ liệu, đặt tỷ lệ train/xác thực/kiểm tra rồi "
            "chạy Workbench trước."
        )
    if strategy is None:
        return strategies.strategy_menu(rows)
    horizon = strategies.detect_horizon(question, strategies.horizons_in(rows))
    return strategies.strategy_answer(rows, strategy, horizon)


def _price_answer(context: dict, benchmark: str, as_of: str) -> str:
    latest = context.get("latest_actual")
    if latest is None:
        return (
            f"Chưa có quan sát {benchmark} trong dữ liệu hiện tại. "
            "Bạn hãy cập nhật dữ liệu EIA rồi hỏi lại."
        )
    return f"Giá {benchmark} gần nhất là {float(latest):.2f} USD/thùng, ngày dữ liệu {as_of}. Nguồn: EIA."


def _forecast_answer(context: dict, workbench: dict, benchmark: str) -> str:
    workbench_forecasts = workbench.get("forecasts") or []
    if workbench_forecasts:
        model_name = workbench.get("display_model") or "mô hình đang hiển thị"
        values = "; ".join(
            f"T+{item.get('horizon')} {float(item['predicted_price']):.2f} USD/thùng "
            f"(khoảng 80% {float(item['lower_80']):.2f}-{float(item['upper_80']):.2f})"
            for item in workbench_forecasts
            if item.get("predicted_price") is not None
        )
        return (
            f"Dự báo giá từ {model_name}: {values}. Các mức giá do backend tính từ xác suất "
            "của classifier và lợi suất train; Gemini chỉ đọc và giải thích kết quả."
        )
    summary = context.get("forecast_summary") or {}
    if not summary:
        return "Chưa có dự báo 5 phiên trong cơ sở dữ liệu. Hãy chạy cập nhật Live hoặc huấn luyện workbench trước."
    end_price = summary.get("end_price")
    change = summary.get("change_percent")
    price_text = f"{float(end_price):.2f} USD/thùng" if end_price is not None else "chưa xác định"
    change_text = f" ({float(change):+.2f}%)" if change is not None else ""
    return (
        f"Dự báo {summary.get('horizon', 5)} phiên cho {benchmark} kết thúc khoảng {price_text}{change_text}; "
        f"xu hướng tổng hợp: {summary.get('direction') or 'chưa xác định'}. "
        "Đây là tham khảo, không phải tư vấn đầu tư."
    )


def _feature_answer(workbench: dict) -> str:
    manifest = workbench.get("feature_manifest_summary") or {}
    if not manifest:
        return "Chưa có feature manifest. Hãy hoàn tất một lần huấn luyện Workbench trước."
    selected = manifest.get("selected_variables") or []
    generated = manifest.get("generated_feature_columns") or []
    mapping_text = ", ".join(
        f"{item.get('canonical_field')} ← {item.get('source_column') or 'biến được tính'}"
        for item in (manifest.get("source_mapping") or [])
        if isinstance(item, dict)
    )
    generated_text = ", ".join(str(item) for item in generated[:MAX_LISTED_FEATURES])
    if len(generated) > MAX_LISTED_FEATURES:
        generated_text += f", … và {len(generated) - MAX_LISTED_FEATURES} đặc trưng khác"
    return (
        f"Run đã chuẩn hóa các biến: {', '.join(str(item) for item in selected) or 'chưa có'}. "
        f"Ánh xạ nguồn: {mapping_text or 'chưa có'}. "
        f"Pipeline tạo {len(generated)} đặc trưng: {generated_text or 'chưa có'}. "
        "Các con số này được đọc từ feature manifest đã lưu cùng run, không phải Gemini tự suy đoán."
    )


def _model_answer(workbench: dict) -> str:
    """Mọi mô hình trên mọi chỉ tiêu.

    The dashboard no longer marks a leader, so report every model on every
    criterion and let the reader pick according to their own purpose.
    """

    metrics = [item for item in (workbench.get("metrics") or []) if isinstance(item, dict)]
    if not metrics:
        return "Chưa có kết quả chạy mô hình. Hãy tải dữ liệu, đặt tỷ lệ train/xác thực rồi chạy Workbench."
    rows: list[str] = []
    for item in metrics:
        parts = [
            f"{label} {float(item[key]) * 100:.1f}%" if as_percent else f"{label} {float(item[key]):.3f}"
            for key, label, as_percent in MODEL_CRITERIA
            if item.get(key) is not None
        ]
        if parts:
            rows.append(f"{item.get('model_name')} ({', '.join(parts)})")
    if not rows:
        return "Run đã chạy nhưng chưa có chỉ tiêu đánh giá nào. Hãy chạy lại Workbench."
    leaders: list[str] = []
    for key, label, _ in MODEL_CRITERIA:
        scored = [item for item in metrics if item.get(key) is not None]
        if scored:
            best = max(scored, key=lambda item: float(item[key]))
            leaders.append(f"{label}: {best.get('model_name')}")
    return (
        "Hiệu suất trên tập xác thực của từng mô hình — " + "; ".join(rows) + ". "
        "Dẫn đầu theo từng chỉ tiêu — " + "; ".join(leaders) + ". "
        "Hệ thống không xếp hạng chung vì thứ hạng đổi theo chỉ tiêu; "
        "hãy cho biết mục đích sử dụng để nhận đề xuất cụ thể."
    )


def _split_answer(workbench: dict) -> str:
    split = workbench.get("train_test_split") if isinstance(workbench, dict) else None
    if not split:
        return "Chưa có run Workbench để hiển thị kết quả chia tập."
    return (
        f"Workbench chia theo thứ tự thời gian thành ba tập độc lập: train "
        f"{float(split.get('train_ratio', 0.7)) * 100:.0f}%, xác thực "
        f"{float(split.get('validation_ratio', 0.15)) * 100:.0f}% và kiểm tra "
        f"{float(split.get('test_ratio', 0.15)) * 100:.0f}%. Việc chia diễn ra trước bước chuẩn hóa. "
        "Tập xác thực dùng để chọn mô hình; tập kiểm tra không tham gia fit lẫn chọn mô hình."
    )


def _source_answer(context: dict, as_of: str) -> str:
    return (
        f"Nguồn dữ liệu: {context.get('source', 'EIA')}. Quan sát mới nhất: {as_of}; "
        f"thời điểm lấy dữ liệu: {context.get('updated_at') or 'chưa có'}."
    )


def local_chat_answer(question: str, context: dict) -> str:
    """Deterministic fallback when the optional n8n webhook is unavailable."""

    q = question.casefold()
    benchmark = context.get("benchmark_label") or context.get("benchmark", "dầu")
    as_of = context.get("as_of") or "chưa có ngày"
    workbench = context.get("workbench") or {}

    # Xin đề xuất mô hình được xử lý trước vì các câu hỏi kịch bản thường kèm cả
    # "dự báo" lẫn "giá", vốn khớp với những nhánh phía dưới.
    strategy_answer = _strategy_answer(question, workbench)
    if strategy_answer:
        return strategy_answer
    if _mentions(q, PRICE_TOKENS):
        return _price_answer(context, benchmark, as_of)
    if _mentions(q, FORECAST_TOKENS):
        return _forecast_answer(context, workbench, benchmark)
    if _mentions(q, FEATURE_TOKENS):
        return _feature_answer(workbench)
    if _mentions(q, MODEL_NAME_TOKENS):
        return _model_answer(workbench)
    if _mentions(q, SPLIT_TOKENS):
        return _split_answer(workbench)
    if _mentions(q, SOURCE_TOKENS):
        return _source_answer(context, as_of)
    return MENU_ANSWER
