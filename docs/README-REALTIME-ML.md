# Cập nhật dữ liệu, dự báo 5 phiên và phân tích mô hình

## Nguồn dữ liệu và chế độ Live

Ứng dụng dùng dữ liệu giá đóng cửa hằng ngày từ U.S. Energy Information
Administration (EIA). Nút **Cập nhật Live** gọi API EIA, ghi các quan sát mới
vào PostgreSQL và tạo lại dự báo cho đúng 5 phiên giao dịch kế tiếp. Đây là
near-real-time theo lịch công bố dữ liệu ngày, không phải feed giá intraday.

API công khai (được bảo vệ bằng Basic Auth khi cấu hình):

```text
POST /api/v1/market/refresh
{
  "benchmarks": ["brent", "wti"],
  "lookback_days": 14,
  "run_forecast": true
}
```

Dashboard Live tự đọc lại dữ liệu định kỳ và hiển thị `updated_at`,
`as_of_date`, nguồn EIA và trạng thái freshness. Khi EIA không có quan sát mới,
API trả `no_new_data` nhưng vẫn giữ lại dự báo đã có.

## Workbench tự phục vụ

Khách tải CSV/XLSX, tự ánh xạ cột ngày/giá, chọn target, số phiên (1–5), cửa sổ
đánh giá và tỷ lệ train/test. Mặc định là chia theo thứ tự thời gian 80/20:

- 80% đầu dùng để train;
- 20% cuối giữ kín để so sánh;
- không xáo trộn dữ liệu và không dùng test để chọn mô hình.

Ba mô hình luôn được so sánh là **Logistic Regression, XGBoost và LightGBM**.
Kết quả hiển thị Directional Accuracy, Precision, Recall, Specificity,
Balanced Accuracy, F1 và ROC-AUC. Không diễn giải Directional Accuracy thành
độ chính xác của mức giá tuyệt đối.

Trang huấn luyện có thêm các biểu đồ phục vụ kiểm tra giống cấu trúc báo cáo
tham khảo: phân bố dữ liệu, cân bằng lớp, ma trận tương quan, ROC, confusion
matrix, feature importance và bảng so sánh mô hình. Mỗi biểu đồ gắn với
horizon, số dòng và mô hình của lần chạy để có thể tái lập.

## Chatbot theo ngữ cảnh dữ liệu

`POST /api/v1/chat` nhận câu hỏi và ngữ cảnh dashboard/workbench. Backend tự
đính kèm dữ liệu server-side (giá mới nhất, dự báo 5 phiên, metrics, holdout
80/20 và nguồn/thời điểm) trước khi chuyển tới n8n. Nếu webhook n8n chưa cấu
hình hoặc tạm thời lỗi, backend trả lời bằng fallback định tuyến dựa trên chính
ngữ cảnh đã xác thực, không bịa số liệu. Câu trả lời luôn giữ disclaimer
tham khảo, không phải tư vấn đầu tư.

## Smoke test sau khi đóng gói

```powershell
cd oil-agent/backend
python -m pytest -q

cd ..\frontend
npm test -- --run
npm run build

cd ..\deploy
docker compose -f compose.local.yml up -d --build
```

Kiểm tra `GET http://127.0.0.1:8510/health` trả `{"status":"ok","database":"ok"}`
trước khi gửi gói cho khách.
