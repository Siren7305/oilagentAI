"""Ba hồ sơ rủi ro của người ra quyết định trên thị trường dầu thô.

Ba mô hình gần như ngang nhau về độ chính xác tổng thể; cái khác nhau là *kiểu
sai*. Vì vậy câu hỏi "mô hình nào tốt nhất" chỉ có nghĩa khi gắn với mục đích sử
dụng. Module này cố định ba mục đích phổ biến, mỗi mục đích ứng với một chỉ tiêu
quyết định; :mod:`scoring` chấm ma trận theo chỉ tiêu đó và :mod:`answers` đọc
lại ô thắng, nên trợ lý không thể tự bịa ra người thắng.
"""

from __future__ import annotations

# Mỗi hồ sơ: chỉ tiêu chính để xếp hạng, chỉ tiêu phụ để phá thế hoà, và chỉ
# tiêu "chi phí" bắt buộc phải công bố kèm vì đó là cái người dùng đánh đổi.
STRATEGY_PROFILES: dict[str, dict] = {
    "hedging": {
        "icon": "🛡️",
        "label": "Phòng vệ và quản trị rủi ro",
        "english": "Hedging / Risk Management",
        "audience": "doanh nghiệp nhập khẩu xăng dầu, nhà đầu tư muốn bảo vệ danh mục",
        "goal": "hạn chế tối đa báo động giả (False Positive): báo tăng nhưng thực tế không tăng",
        "primary": "specificity",
        "secondary": "precision",
        "cost": "recall",
        "cost_note": "mô hình rất thận trọng nên sẽ bỏ lỡ một phần nhịp tăng",
        "keywords": (
            "phòng vệ", "phong ve", "phòng ngừa", "hedging", "hedge", "quản trị rủi ro",
            "quan tri rui ro", "bảo vệ danh mục", "bao ve danh muc", "báo động giả",
            "bao dong gia", "false positive", "hạn chế rủi ro", "han che rui ro",
            "nhập khẩu", "nhap khau", "an toàn", "an toan", "thận trọng", "than trong",
            "bảo hiểm giá", "bao hiem gia",
        ),
    },
    "momentum": {
        "icon": "🚀",
        "label": "Giao dịch theo đà (Momentum)",
        "english": "Aggressive / Momentum",
        "audience": "nhà giao dịch chủ động muốn tối đa hoá lợi nhuận từ các nhịp tăng",
        "goal": "không bỏ lỡ phiên tăng nào, chấp nhận một mức nhiễu nhất định",
        "primary": "recall",
        "secondary": "f1_score",
        "cost": "specificity",
        "cost_note": "số tín hiệu tăng sai sẽ nhiều hơn, chi phí giao dịch và rủi ro nhiễu cao hơn",
        "keywords": (
            "theo đà", "theo da", "momentum", "chủ động", "chu dong", "aggressive",
            "không bỏ lỡ", "khong bo lo", "không bỏ sót", "khong bo sot", "bắt sóng",
            "bat song", "bắt nhịp", "bat nhip", "lỡ nhịp", "lo nhip", "sóng tăng",
            "song tang", "lướt sóng", "luot song", "tối đa hoá lợi nhuận",
            "toi da hoa loi nhuan", "tấn công", "tan cong", "đầu cơ", "dau co",
        ),
    },
    "balanced": {
        "icon": "⚖️",
        "label": "Cân bằng và phân tích tổng quan",
        "english": "Balanced",
        "audience": "nhà phân tích, người hoạch định chính sách cần bức tranh khách quan",
        "goal": "đánh giá khách quan, ít thiên lệch giữa hai lớp tăng và không tăng",
        "primary": "roc_auc",
        "secondary": "balanced_accuracy",
        "cost": "directional_accuracy",
        "cost_note": (
            "hồ sơ này không tối ưu riêng cho chiều nào nên không phải lựa chọn mạnh nhất "
            "khi cần bắt sóng hoặc khi cần an toàn tuyệt đối"
        ),
        # Hồ sơ cân bằng được đọc qua khoảng cách giữa hai chiều, nên in kèm cả hai.
        "extra": ("recall", "specificity"),
        "keywords": (
            "cân bằng", "can bang", "khách quan", "khach quan", "tổng quan", "tong quan",
            "tổng quát", "tong quat", "toàn diện", "toan dien", "balanced", "báo cáo",
            "bao cao", "hoạch định chính sách", "hoach dinh chinh sach", "chính sách",
            "chinh sach", "nghiên cứu", "nghien cuu", "trung lập", "trung lap",
        ),
    },
}

STRATEGY_ORDER = ("hedging", "momentum", "balanced")

# Nhãn ngắn để in bảng ma trận; giữ nguyên thứ tự này ở mọi nơi.
MATRIX_COLUMNS = (
    ("directional_accuracy", "ĐúngHướng", True),
    ("balanced_accuracy", "CânBằng", True),
    ("f1_score", "F1", True),
    ("roc_auc", "AUC", False),
    ("precision", "Precision", True),
    ("recall", "Recall", True),
    ("specificity", "Specificity", True),
)

METRIC_LABELS = {
    "directional_accuracy": "Độ chính xác chiều",
    "balanced_accuracy": "Độ chính xác cân bằng",
    "f1_score": "F1-score",
    "roc_auc": "ROC-AUC",
    "precision": "Precision (độ tin cậy của tín hiệu tăng)",
    "recall": "Recall (độ nhạy)",
    "specificity": "Specificity (độ đặc hiệu)",
}
