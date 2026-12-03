"""The printable report page: one standalone HTML file, sections 1 to 11.

Nothing here recomputes a number — every value comes from the saved run
payload. Sections a, b, c/d and the backtest evidence are built by their own
modules; this file is the outline that puts them in order.
"""

from __future__ import annotations

from html import escape

from ..constants import PRICE_PROJECTION_METHOD
from ...models import AgentAction, WorkbenchRun
from . import run_summary
from .evidence import evidence_section
from .feature_distributions import feature_analysis_section
from .horizons import horizon_section
from .price_chart import price_forecast_svg
from .raw_variables import raw_analysis_section
from .styles import REPORT_CSS

DEFAULT_DISCLAIMER = "Thông tin chỉ nhằm mục đích tham khảo, không phải tư vấn đầu tư."


def render_report_html(run: WorkbenchRun, result: dict, agent_actions: list[AgentAction]) -> str:
    manifest = result.get("feature_manifest") or {}
    split = result.get("train_test_split") or {}
    model_metrics = split.get("metrics") or result.get("model_summary") or []
    generated_at = escape(str(result.get("generated_at") or run.completed_at.isoformat()))
    # Runs saved before these analysis blocks existed have no such key in the
    # payload; each section returns an empty string rather than failing.
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Báo cáo dự báo xu hướng giá dầu</title>
<style>{REPORT_CSS}</style></head><body><main>
<div class="eyebrow">Oil Agent · Báo cáo run đã hoàn tất</div>
<h1>Báo cáo dự báo xu hướng giá dầu</h1>
<p class="muted">Tạo lúc {generated_at}. Báo cáo độc lập, có thể in hoặc lưu PDF trực tiếp.</p>
<section class="summary">
<div class="card">Mục tiêu<strong>{escape(str(result.get('target', '')).upper())}</strong></div>
<div class="card">Cutoff<strong>{escape(str(result.get('cutoff')))}</strong></div>
<div class="card">Mô hình đang hiển thị<strong>{escape(str(result.get('display_model') or result.get('selected_model') or result.get('champion_model')))}</strong></div>
<div class="card">Giá tại cutoff<strong>{float(result.get('origin_price', 0)):.2f} USD/thùng</strong></div>
</section>
<h2>1. Tóm tắt điều hành</h2>
<p>Ba classifier Logistic Regression, XGBoost và LightGBM được đánh giá theo thời gian và được báo cáo song song. Báo cáo <strong>không xếp hạng</strong> ba mô hình với nhau: chênh lệch giữa chúng nằm trong khoảng nhiễu của cỡ mẫu kiểm tra, nên không có mô hình nào được gọi là tốt nhất. Mô hình đang hiển thị ở các thẻ dự báo là <strong>{escape(str(result.get('display_model') or result.get('selected_model') or result.get('champion_model')))}</strong> — đây là lựa chọn hiển thị mặc định, người đọc có thể đổi sang hai mô hình còn lại. Giá dự đoán do backend chuyển đổi từ xác suất hướng bằng median lợi suất có điều kiện lớp; khoảng 80% dùng residual walk-forward chỉ trong phần train.</p>
<h2>2. Dấu vết dữ liệu và khả năng tái lập</h2>
<p>Run ID: <code>{escape(run.id)}</code><br>Dataset: {escape(str(result.get('filename')))}<br>Dataset hash SHA-256: <code>{escape(str(result.get('dataset_hash')))}</code><br>Feature manifest: {escape(str(manifest.get('version', 'không có')))}</p>
<h2>3. Biến được trích và đặc trưng được tạo</h2>
<p>Biến đã chọn: <strong>{escape(', '.join(manifest.get('selected_variables') or []))}</strong>. Tổng số đặc trưng: <strong>{int(manifest.get('generated_feature_count', 0))}</strong>.</p>
<table><thead><tr><th>Trường chuẩn</th><th>Cột nguồn</th><th>Vai trò</th><th>Diễn giải</th></tr></thead><tbody>{run_summary.source_mapping_rows(manifest)}</tbody></table>
<details open><summary>Danh mục và lineage của toàn bộ đặc trưng</summary><table><thead><tr><th>Đặc trưng</th><th>Nhóm</th><th>Biến nguồn</th><th>Định nghĩa</th></tr></thead><tbody>{run_summary.feature_definition_rows(manifest)}</tbody></table></details>
<h2>4. Chia train {float(split.get('train_ratio', .7)):.0%} / xác thực {float(split.get('validation_ratio', .15)):.0%} / kiểm tra {float(split.get('test_ratio', .15)):.0%} theo thời gian</h2>
<p>Dữ liệu được cắt theo đúng trình tự thời gian thành ba phần độc lập <strong>trước bước chuẩn hóa</strong>, nên mọi phép chuẩn hóa chỉ nhìn thấy phần dữ liệu quá khứ của chính nó.</p>
<p>Tập train: {int(split.get('train_only_rows') or 0)} dòng ({escape(str(split.get('train_only_from')))} đến {escape(str(split.get('train_only_to')))}) · Tập xác thực: {int(split.get('validation_rows') or 0)} dòng ({escape(str(split.get('validation_from')))} đến {escape(str(split.get('validation_to')))}) dùng để chọn mô hình · Tập kiểm tra: {int(split.get('test_rows', 0))} dòng ({escape(str(split.get('test_from')))} đến {escape(str(split.get('test_to')))}) không tham gia fit lẫn chọn mô hình. Purge chống leakage: {int(split.get('purged_rows', 0))} dòng; số dòng fit cho báo cáo kiểm tra: {int(split.get('train_rows', 0))}.</p>
<table><thead><tr><th>Mô hình</th><th>Đúng hướng</th><th>F1</th><th>ROC AUC</th><th>Số quan sát</th></tr></thead><tbody>{run_summary.metric_rows(model_metrics)}</tbody></table>
{raw_analysis_section(result.get("raw_variable_analysis") or {})}
{feature_analysis_section(result.get("feature_analysis") or {})}
{horizon_section(result.get("diagnostics") or {})}
{evidence_section(split)}
<h2>9. Dự báo giá T+1 đến T+5</h2>{price_forecast_svg(result)}
<table><thead><tr><th>Kỳ</th><th>Ngày mục tiêu</th><th>Giá dự đoán</th><th>Khoảng 80%</th><th>Xác suất tăng</th><th>Ngưỡng áp dụng</th><th>Hướng</th></tr></thead><tbody>{run_summary.forecast_rows(result.get("forecasts", []))}</tbody></table>
<p class="muted">Ngưỡng áp dụng là điểm cắt tối ưu hoá Balanced Accuracy trên tập xác thực của chính mô hình được công bố, không phải mốc 0,50 mặc định.</p>
<h2>10. Nhật ký AI Agent</h2>
<table><thead><tr><th>Action ID</th><th>Nguồn</th><th>Mô hình</th><th>Trạng thái</th><th>Lý do</th><th>Thời gian</th></tr></thead><tbody>{run_summary.agent_action_rows(agent_actions)}</tbody></table>
<h2>11. Chất lượng và cảnh báo</h2><ul>{run_summary.warning_items(result.get("warnings") or [])}</ul>
<p class="notice">{escape(str(result.get('disclaimer') or DEFAULT_DISCLAIMER))}</p>
<footer>Phương pháp giá: {escape(PRICE_PROJECTION_METHOD)} · Báo cáo không cho phép AI Agent tự tạo số liệu, tự xác nhận hoặc tự công bố mô hình.</footer>
</main></body></html>"""
