"""Canonical column contract, feature windows and tuning grid."""

from __future__ import annotations

MODEL_NAMES = ("logistic_regression", "xgboost", "lightgbm")
MODEL_LABELS = {
    "logistic_regression": "Logistic Regression",
    "xgboost": "XGBoost",
    "lightgbm": "LightGBM",
}
# The model shown by default on the forecast card and the chart.  It is a
# fixed, neutral choice - Logistic Regression is the only one of the three that
# publishes coefficients, standard errors and p-values, so it is the most
# defensible thing to put in front of a reader.  It is NOT a ranking: the three
# models are never scored against each other to pick a winner.
DEFAULT_DISPLAY_MODEL = "logistic_regression"
MAX_PREVIEW_ROWS = 20
MIN_TRAINING_ROWS = 60
PRICE_PROJECTION_METHOD = "probability_weighted_class_conditional_median_return_with_train_oof_residual_p80"

CANONICAL_DESCRIPTIONS = {
    "date": "Ngày giao dịch gốc trong tệp người dùng tải lên.",
    "brent_close": "Giá đóng cửa dầu Brent, USD/thùng.",
    "wti_close": "Giá đóng cửa dầu WTI, USD/thùng.",
    "dxy_close": "Chỉ số sức mạnh đồng USD (DXY).",
    "gold_close": "Giá vàng đóng cửa.",
    "vix_close": "Chỉ số biến động CBOE VIX.",
    "ovx_close": "CBOE Crude Oil Volatility Index (OVX) — biến động hàm ý của dầu thô.",
    "sp500_close": "Chỉ số S&P 500 đóng cửa.",
    "us10y_yield": "Lợi suất trái phiếu Chính phủ Mỹ kỳ hạn 10 năm.",
    "brent_wti_spread": "Chênh lệch Brent trừ WTI, được tính từ hai cột giá.",
}


CANONICAL_FIELDS = {
    "date": {"label": "Ngày giao dịch", "required": True, "type": "date"},
    "brent_close": {"label": "Giá đóng cửa Brent", "required": False, "type": "number"},
    "wti_close": {"label": "Giá đóng cửa WTI", "required": False, "type": "number"},
    "dxy_close": {"label": "U.S. Dollar Index (DXY)", "required": False, "type": "number"},
    "gold_close": {"label": "Giá vàng", "required": False, "type": "number"},
    "vix_close": {"label": "CBOE VIX", "required": False, "type": "number"},
    "ovx_close": {"label": "CBOE OVX (biến động dầu)", "required": False, "type": "number"},
    "sp500_close": {"label": "S&P 500", "required": False, "type": "number"},
    "us10y_yield": {"label": "Lợi suất trái phiếu Mỹ 10 năm", "required": False, "type": "number"},
    "brent_high": {"label": "Brent cao nhất (tuỳ chọn cho ATR)", "required": False, "type": "number"},
    "brent_low": {"label": "Brent thấp nhất (tuỳ chọn cho ATR)", "required": False, "type": "number"},
    "wti_high": {"label": "WTI cao nhất (tuỳ chọn cho ATR)", "required": False, "type": "number"},
    "wti_low": {"label": "WTI thấp nhất (tuỳ chọn cho ATR)", "required": False, "type": "number"},
}

ALIASES = {
    "date": {"date", "trade_date", "trading_date", "datetime", "ngay", "ngay_giao_dich"},
    "brent_close": {"brent", "brent_close", "brent_price", "close_brent", "brent_spot"},
    "wti_close": {"wti", "wti_close", "wti_price", "close_wti", "wti_spot"},
    "dxy_close": {"dxy", "dxy_close", "dollar_index", "usd_index"},
    "gold_close": {"gold", "gold_close", "gold_price", "xau", "xauusd"},
    "vix_close": {"vix", "vix_close", "volatility_index"},
    "ovx_close": {"ovx", "ovx_close", "ovxcls", "oil_vix", "crude_oil_vix", "oil_volatility_index"},
    "sp500_close": {"sp500", "sp500_close", "s_p_500", "snp500", "gspc"},
    "us10y_yield": {"us10y", "us10y_yield", "treasury_10y", "dgs10", "10y_yield"},
    "brent_high": {"brent_high", "high_brent"},
    "brent_low": {"brent_low", "low_brent"},
    "wti_high": {"wti_high", "high_wti"},
    "wti_low": {"wti_low", "low_wti"},
}


RETURN_LAGS = (1, 2, 3, 5, 10, 15, 20)
MOMENTUM_WINDOWS = (5, 20, 60)
VOLATILITY_WINDOWS = (5, 20, 60)
RSI_PERIOD = 14
MACD_FAST, MACD_SLOW, MACD_SIGNAL = 12, 26, 9


CROSS_MARKET_FACTORS = {
    "sp500_close": ("SP500_lret", "log_return"),
    "vix_close": ("VIXCLS_lret", "log_return"),
    "ovx_close": ("OVX_lret", "log_return"),
    "dxy_close": ("DTWEXBGS_lret", "log_return"),
    "us10y_yield": ("DGS10_diff", "difference"),
    "gold_close": ("Dgold_diff", "difference"),
    # Chênh lệch Brent - WTI giữ nguyên mức, không sai phân: bản thân nó đã là
    # một hiệu giá nên dao động quanh một mức ổn định hơn giá gốc.
    "brent_wti_spread": ("spread", "level"),
}


SHAPIRO_MAX_ROWS = 5000


# Grid searched on the validation partition, scored by AUC-ROC.
TUNING_N_ESTIMATORS = (50, 100, 200)
TUNING_MAX_DEPTH = (2, 3, 5)
TUNING_LEARNING_RATE = (0.05, 0.1)
TUNING_NUM_LEAVES = (15, 31)          # LightGBM only
TUNING_C = (0.01, 0.1, 1.0, 10.0)     # Logistic regularisation strength

# Threshold sweep: the operating point is chosen on validation by
# Balanced Accuracy instead of being fixed at 0.5.
THRESHOLD_GRID_MIN = 0.30
THRESHOLD_GRID_MAX = 0.70
THRESHOLD_GRID_STEP = 0.01
