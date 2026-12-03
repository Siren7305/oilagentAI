"""Ba kịch bản chiến lược: nhận diện mục đích, chấm ô thắng, dựng câu trả lời.

Ma trận dùng ở đây lấy đúng số của một lần chạy thật để bài test vừa là hàng rào
hồi quy vừa là bản mô tả hành vi mong muốn.
"""

from __future__ import annotations

import pytest

from app.chat import direct_system_prompt, local_chat_answer, strategies


def cell(model_name, horizon, *, da, ba, f1, auc, precision, recall, specificity):
    return {
        "model_name": model_name,
        "horizon": horizon,
        "directional_accuracy": da,
        "balanced_accuracy": ba,
        "f1_score": f1,
        "roc_auc": auc,
        "precision": precision,
        "recall": recall,
        "specificity": specificity,
        "observations": 166,
    }


@pytest.fixture
def matrix():
    return [
        cell("logistic_regression", 4, da=0.5723, ba=0.5477, f1=0.3007,
             auc=0.5361, precision=0.6809, recall=0.1928, specificity=0.9026),
        cell("xgboost", 4, da=0.5361, ba=0.5392, f1=0.5664,
             auc=0.5288, precision=0.5551, recall=0.5783, specificity=0.5000),
        cell("lightgbm", 4, da=0.5301, ba=0.5316, f1=0.5325,
             auc=0.5194, precision=0.5416, recall=0.5241, specificity=0.5390),
        cell("logistic_regression", 5, da=0.5422, ba=0.5401, f1=0.4903,
             auc=0.5288, precision=0.5714, recall=0.4297, specificity=0.6506),
        cell("xgboost", 5, da=0.5240, ba=0.5233, f1=0.5301,
             auc=0.5119, precision=0.5361, recall=0.5241, specificity=0.5226),
        cell("lightgbm", 5, da=0.5549, ba=0.5559, f1=0.5602,
             auc=0.5701, precision=0.5602, recall=0.5602, specificity=0.5516),
    ]


@pytest.fixture
def context(matrix):
    return {"benchmark": "brent", "workbench": {"status": "completed", "holdout_by_horizon": matrix}}


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Tôi đang áp dụng chiến lược phòng vệ rủi ro và cần dự báo cho 4 phiên tới (T+4). "
         "Hãy đề xuất mô hình phù hợp nhất và giải thích lý do.", "hedging"),
        ("Thị trường đang có sóng, tôi muốn giao dịch chủ động và không muốn lỡ nhịp tăng nào "
         "trong 4 ngày tới. Chọn mô hình nào?", "momentum"),
        ("Tôi cần viết báo cáo phân tích xu hướng cho tuần tới (T+5) với góc nhìn khách quan nhất. "
         "Hãy tư vấn mô hình.", "balanced"),
        ("Doanh nghiệp tôi nhập khẩu xăng dầu, cần hạn chế báo động giả.", "hedging"),
        ("Đề xuất mô hình để áp dụng", None),
        ("So sánh kết quả 3 mô hình", None),
    ],
)
def test_strategy_is_read_from_the_purpose_the_user_states(question, expected):
    assert strategies.detect_strategy(question) == expected


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("cần dự báo cho 4 phiên tới (T+4)", 4),
        ("không muốn lỡ nhịp tăng nào trong 4 ngày tới", 4),
        ("báo cáo cho tuần tới (T+5)", 5),
        ("Đề xuất mô hình để áp dụng", None),
        # Tầm dự báo chưa chạy thì không được nhận, tránh trả lời về ô không tồn tại.
        ("cho tôi kết quả T+2", None),
    ],
)
def test_horizon_is_only_accepted_when_the_run_covers_it(question, expected):
    assert strategies.detect_horizon(question, [4, 5]) == expected


def test_each_profile_selects_the_cell_its_decision_metric_points_to(matrix):
    hedging = strategies.best_cell(matrix, "hedging", 4)
    assert hedging["model_name"] == "logistic_regression"
    assert hedging["specificity"] == pytest.approx(0.9026)

    momentum = strategies.best_cell(matrix, "momentum", 4)
    assert momentum["model_name"] == "xgboost"
    assert momentum["recall"] == pytest.approx(0.5783)

    balanced = strategies.best_cell(matrix, "balanced", 5)
    assert balanced["model_name"] == "lightgbm"
    assert balanced["roc_auc"] == pytest.approx(0.5701)


def test_without_a_stated_horizon_the_whole_matrix_is_scanned(matrix):
    # Specificity cao nhất nằm ở T+4 chứ không phải T+5, nên phải chọn T+4.
    assert strategies.best_cell(matrix, "hedging")["horizon"] == 4
    assert strategies.best_cell(matrix, "balanced")["horizon"] == 5


def test_hedging_answer_names_the_model_its_metrics_and_the_cost(matrix):
    answer = strategies.strategy_answer(matrix, "hedging", 4)
    assert "Logistic Regression" in answer
    assert "T+4" in answer
    # Chỉ tiêu chính kèm số của cả ba mô hình để thấy khoảng cách.
    assert "90,26%" in answer and "50,00%" in answer and "53,90%" in answer
    assert "68,09%" in answer  # precision, chỉ tiêu phụ
    assert "19,28%" in answer  # recall, cái phải đánh đổi
    assert "Đánh đổi" in answer


def test_momentum_answer_leads_with_recall(matrix):
    answer = strategies.strategy_answer(matrix, "momentum", 4)
    assert "XGBoost" in answer
    assert "57,83%" in answer and "19,28%" in answer and "52,41%" in answer
    assert "56,64%" in answer  # f1_score
    assert "50,00%" in answer  # specificity là chi phí


def test_balanced_answer_leads_with_roc_auc(matrix):
    answer = strategies.strategy_answer(matrix, "balanced", 5)
    assert "LightGBM" in answer
    assert "0,5701" in answer and "0,5288" in answer and "0,5119" in answer
    assert "55,59%" in answer  # balanced_accuracy


def test_a_cost_metric_that_is_not_actually_worse_is_not_called_a_sacrifice(matrix):
    # LightGBM ở T+5 dẫn luôn cả directional_accuracy, nên không được viết "chỉ đạt".
    answer = strategies.strategy_answer(matrix, "balanced", 5)
    assert "không có đánh đổi rõ rệt" in answer
    assert "chỉ đạt" not in answer


def test_a_close_runner_up_is_flagged_as_noise(matrix):
    # ROC-AUC ở T+4: 0,5361 so với 0,5288 — chênh 0,7 điểm phần trăm, quá nhỏ để
    # gọi là một mô hình tốt hơn, nên phải nói thẳng là gần như tương đương.
    assert "bám sát" in strategies.strategy_answer(matrix, "balanced", 4)
    # Còn 90,26% so với 53,90% thì là khác biệt thật, không được cảnh báo thừa.
    assert "bám sát" not in strategies.strategy_answer(matrix, "hedging", 4)


def test_a_question_without_a_purpose_gets_three_options_and_a_question_back(matrix):
    menu = strategies.strategy_menu(matrix)
    for label in ("Phòng vệ", "Giao dịch theo đà", "Cân bằng"):
        assert label in menu
    assert "Logistic Regression" in menu and "XGBoost" in menu and "LightGBM" in menu
    assert menu.rstrip().endswith("tôi chốt được một phương án duy nhất.")


def test_playbook_gives_the_model_the_matrix_and_the_precomputed_picks(matrix):
    playbook = strategies.render_playbook(matrix)
    assert "MA TRẬN HIỆU SUẤT THEO TỪNG TẦM DỰ BÁO" in playbook
    assert "T+4 logistic_regression" in playbook and "Specificity 90,26%" in playbook
    assert "ĐỀ XUẤT ĐÃ ĐƯỢC BACKEND CHẤM SẴN" in playbook
    # Ô thắng của mỗi hồ sơ phải có sẵn để trợ lý không tự chọn.
    assert "logistic_regression tại T+4" in playbook
    assert "xgboost tại T+4" in playbook
    assert "lightgbm tại T+5" in playbook


def test_playbook_is_empty_when_the_run_has_no_horizon_metrics():
    assert strategies.render_playbook([]) == ""


def test_direct_prompt_carries_the_rules_the_matrix_and_the_picks(context):
    prompt = direct_system_prompt(context)
    assert "BA KỊCH BẢN CHIẾN LƯỢC" in prompt
    assert "MA TRẬN HIỆU SUẤT THEO TỪNG TẦM DỰ BÁO" in prompt
    assert "Cấm đổi cặp (mô hình, tầm dự báo)" in prompt
    assert "DỮ LIỆU:" in prompt


@pytest.mark.parametrize(
    ("question", "model", "horizon"),
    [
        ("Tôi đang áp dụng chiến lược phòng vệ rủi ro và cần dự báo cho 4 phiên tới (T+4). "
         "Hãy đề xuất mô hình phù hợp nhất và giải thích lý do.", "Logistic Regression", "T+4"),
        ("Thị trường đang có sóng, tôi muốn giao dịch chủ động và không muốn lỡ nhịp tăng nào "
         "trong 4 ngày tới. Chọn mô hình nào?", "XGBoost", "T+4"),
        ("Tôi cần viết báo cáo phân tích xu hướng cho tuần tới (T+5) với góc nhìn khách quan nhất. "
         "Hãy tư vấn mô hình.", "LightGBM", "T+5"),
    ],
)
def test_fallback_answers_the_scenarios_without_any_provider(context, question, model, horizon):
    answer = local_chat_answer(question, context)
    assert model in answer
    assert horizon in answer


def test_fallback_offers_all_three_when_the_purpose_is_missing(context):
    answer = local_chat_answer("Đề xuất mô hình để áp dụng", context)
    assert "Phòng vệ" in answer and "Giao dịch theo đà" in answer and "Cân bằng" in answer


def test_fallback_keeps_answering_the_non_strategy_questions(context):
    context["benchmark_label"] = "Brent Europe Spot"
    context["latest_actual"] = 82.5
    context["as_of"] = "2026-08-14"
    priced = local_chat_answer("Giá Brent hôm nay bao nhiêu?", context)
    assert "82.50 USD/thùng" in priced


def test_fallback_explains_what_is_missing_when_no_run_has_been_trained():
    answer = local_chat_answer("Đề xuất mô hình để áp dụng", {"benchmark": "brent", "workbench": {}})
    assert "chạy Workbench" in answer
