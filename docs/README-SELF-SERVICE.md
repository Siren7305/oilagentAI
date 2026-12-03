# Oil Agent — hướng dẫn khách hàng tự dùng dữ liệu

Gói này cho phép khách hàng tự chuẩn bị dữ liệu, ánh xạ cột, điều chỉnh cấu hình, huấn luyện/đánh giá mô hình và xuất kết quả. Dữ liệu gốc do khách tải lên không nên bị chỉnh sửa; mọi thao tác làm sạch hoặc biến đổi cần được lưu trong một lần chạy mới có mã `run_id`.

> **Giới hạn quan trọng:** Kết quả chỉ phục vụ nghiên cứu và tham khảo, không phải tư vấn đầu tư, khuyến nghị mua/bán hay cam kết về giá dầu tương lai. Người dùng chịu trách nhiệm kiểm tra nguồn, giấy phép sử dụng và chất lượng dữ liệu đầu vào.

## 1. Cài đặt gói độc lập

Yêu cầu: Docker Engine hoặc Docker Desktop có Docker Compose v2. Máy tối thiểu nên có 2 CPU, 4 GB RAM trống và 10 GB ổ đĩa; dữ liệu dài hoặc nhiều lần huấn luyện cần thêm tài nguyên.

Từ thư mục `oil-agent/deploy`:

```powershell
Copy-Item .env.customer.example .env.customer
```

Mở `.env.customer`, thay `OIL_DB_PASSWORD` và `OIL_INTERNAL_API_TOKEN` bằng hai chuỗi ngẫu nhiên khác nhau. Nên dùng ký tự URL-safe (ví dụ chuỗi hex). Không gửi, commit hoặc chụp màn hình tệp này. Nếu đổi `OIL_BIND_HOST` khỏi `127.0.0.1`, phải đặt thêm `OIL_BASIC_AUTH_USER`, `OIL_BASIC_AUTH_PASSWORD` và bảo vệ truy cập bằng HTTPS/firewall.

Kiểm tra cấu hình, build và chạy:

```powershell
.\scripts\verify-customer.ps1
docker compose --env-file .env.customer -f compose.customer.yml up -d --build
.\scripts\verify-customer.ps1 -RequireRunning
```

Linux/macOS:

```sh
cp .env.customer.example .env.customer
sh scripts/verify-customer.sh
docker compose --env-file .env.customer -f compose.customer.yml up -d --build
sh scripts/verify-customer.sh --require-running
```

Mở `http://127.0.0.1:8510`. PostgreSQL không được public ra host. Dữ liệu bền vững nằm trong named volume `oil-agent-customer-postgres`; `docker compose stop` hoặc cập nhật image không làm mất volume này.

## 2. Chuẩn bị và tải dữ liệu

Gói có hai file schema mẫu: `samples/oil-agent-data-template.xlsx` (có sheet hướng dẫn) và `samples/oil-market-schema-template-NOT-REAL-DATA.csv`. Cả hai chỉ có cấu trúc, **không chứa dữ liệu thị trường thật**. Tạo một bản sao riêng rồi thêm dữ liệu của khách; không sửa file nguồn ban đầu.

Các cột chuẩn:

| Cột | Ý nghĩa | Quy tắc gợi ý |
| --- | --- | --- |
| `date` | Ngày quan sát | `YYYY-MM-DD`, không trùng ngày |
| `brent_close` | Giá đóng cửa Brent | Số dương |
| `wti_close` | Giá đóng cửa WTI | Số dương |
| `dxy_close` | Chỉ số USD | Số dương |
| `gold_close` | Giá vàng | Số dương |
| `vix_close` | Chỉ số biến động VIX | Không âm |
| `sp500_close` | Chỉ số S&P 500 | Số dương |
| `us10y_yield` | Lợi suất trái phiếu Mỹ 10 năm | Đơn vị phải nhất quán trong toàn file |

Trong màn hình **Nguồn & dữ liệu**:

1. Chọn **Tải file** và chọn CSV/XLSX của khách. Với XLSX nhiều sheet, ứng dụng đọc sheet đầu tiên; hãy đưa sheet cần dùng lên đầu hoặc xuất riêng thành CSV.
2. Xem trước vài chục dòng trước khi nhập.
3. Ánh xạ cột nguồn sang tên chuẩn. `date` và ít nhất một giá mục tiêu (`brent_close` hoặc `wti_close`) là bắt buộc. Các biến giải thích có thể để trống nếu mô hình/cấu hình không dùng chúng.
4. Chạy **Kiểm tra dữ liệu**. Xử lý ngày sai, dòng trùng, giá trị không phải số, missing quá lớn, đơn vị không nhất quán hoặc chuỗi quá ngắn.
5. Khi upload, backend tạo một dataset làm việc mới và lưu tên file, thời điểm nhập cùng SHA-256 để đối chiếu; file nguồn trên máy khách không bị ghi đè.

Không nối tự động hai nguồn chỉ vì cùng ngày: lịch nghỉ, múi giờ và thời điểm chốt giá có thể khác nhau. Nếu dùng dữ liệu từ website/API ngoài danh mục cho phép, khách phải xác nhận quyền sử dụng và không đưa token/API key vào file upload.

## 3. Ánh xạ và làm sạch an toàn

- Luôn xem preview sau ánh xạ và kiểm tra ngày đầu/ngày cuối.
- Sắp xếp tăng dần theo `date`; mỗi ngày chỉ có một quan sát.
- Không tự điền dữ liệu tương lai. Nếu forward-fill được bật, ghi rõ cột và giới hạn số phiên được điền.
- Không âm thầm thay đổi đơn vị. Ví dụ `us10y_yield` phải thống nhất là phần trăm hoặc điểm cơ bản.
- Missing nên được báo cáo theo từng cột. Việc bỏ dòng hoặc nội suy phải được lưu trong cấu hình lần chạy.
- Chỉ dùng dữ liệu có thời điểm công bố không muộn hơn cutoff dự báo để tránh leakage.

Nếu kiểm tra không đạt, quay lại mapping hoặc upload một bản đã sửa; không ghi đè bộ dữ liệu gốc.

## 4. Điều chỉnh cấu hình mô hình

Trong **Cấu hình mô hình**:

1. Chọn mục tiêu Brent hoặc WTI.
2. Chọn horizon 1, 3 hoặc 5 phiên; backend sẽ chạy đầy đủ T+1 tới horizon đã chọn.
3. Bật/tắt các nhóm giá, kỹ thuật, Brent–WTI spread và thị trường. Chỉ bật nhóm có cột dữ liệu đủ và đúng đơn vị.
4. Chọn cửa sổ đánh giá gần nhất 20/40/60 phiên và ngưỡng xác suất Tăng từ 0,50 đến 0,80. Directional Accuracy là chỉ số xếp hạng chính; F1, AUC và Accuracy dùng để phá hòa.
5. Giữ **Tự động** cho lần chạy chuẩn. Chỉ override Logistic Regression, XGBoost hoặc LightGBM khi có lý do chuyên môn.

Các tham số kỹ thuật chi tiết như lag, MA, RSI, MACD và Bollinger hiện dùng bộ mặc định leakage-safe trong backend; giao diện khách hàng chỉ bật/tắt cả nhóm. ATR chỉ chạy khi cột High/Low tương ứng đã được ánh xạ, nếu thiếu sẽ được bỏ qua kèm cảnh báo.

Mỗi thay đổi nên tạo một version cấu hình mới. Không so sánh hai run dùng cutoff, dữ liệu hoặc horizon khác nhau như thể chúng là cùng một thí nghiệm.

## 5. Huấn luyện, kiểm tra và đọc kết quả

Chọn **Chạy huấn luyện/đánh giá** và chờ trạng thái hoàn tất. Không đóng tab khi upload hoặc tác vụ vẫn đang gửi dữ liệu. Sau khi hoàn tất, kiểm tra:

- `run_id`, dataset hash, config version, cutoff và horizon;
- số dòng đã dùng/bị loại, tỷ lệ missing và cảnh báo leakage;
- kết quả walk-forward theo thời gian, không dùng random split;
- Directional Accuracy, F1, AUC và Accuracy theo từng mô hình/cửa sổ;
- nhãn Tăng/Giảm, xác suất và mức tin cậy cho từng phiên T+1…T+5;
- mô hình được chọn và lý do chọn.

Nếu tác vụ lỗi, không bấm chạy lặp liên tục. Mở chi tiết run, sửa lỗi dữ liệu/cấu hình rồi tạo run mới. Dự báo mức giá, nếu có, chỉ là đầu ra tham khảo phụ; không diễn giải classifier Tăng/Giảm như một mô hình dự báo chính xác giá đóng cửa.

### 5.1. Dùng AI Agent với Gemini, OpenAI hoặc Groq

Vào **AI Agent n8n / Đa mô hình → Cấu hình API**, chọn nhà cung cấp và dán API key của chính khách hàng. Nút **Lưu, cài vào n8n & test** thực hiện ba bước: xác minh key với đúng nhà cung cấp, cập nhật credential mã hóa của workflow n8n tương ứng và chạy phép thử. Trình duyệt không lưu key thô.

Sau khi xác minh, chọn nhà cung cấp ở mục **Model trả lời**. AI Agent có thể đọc active `run_id`, mapping, biến nguồn, đặc trưng đã tạo, feature importance, kết quả ba mô hình, chia 80/20 và giá T+1…T+5. Ba mô hình Python vẫn là nơi duy nhất fit/tính metric/tạo dự báo; AI chỉ đọc, giải thích và có thể tạo đề xuất chờ xác nhận.

Mỗi câu trả lời thật phải có nhãn nhà cung cấp, model và `Execution #...`. Nếu giao diện hiện **Backend fallback cục bộ**, n8n/model chưa hoàn tất; không được xem đó là phản hồi Gemini/OpenAI/Groq. Khi đọc chia 80/20, phân biệt:

- `train_rows`: số dòng thực sự được fit;
- `purged_rows`: số dòng loại ở biên để chống leakage;
- `test_rows`: toàn bộ holdout cuối chuỗi dùng để đánh giá.

Không gửi API key cho bộ phận hỗ trợ. Khi cần chẩn đoán, chỉ cung cấp nhà cung cấp, thời gian, execution ID và log đã che secret.

## 6. Xuất và bàn giao kết quả

Tại **Nhật ký & xuất** của lần chạy hiện tại, kiểm tra đúng `run_id` rồi xuất:

- CSV cho bảng dự báo và metric;
- JSON để tái lập hoặc tích hợp hệ thống;
- HTML để lưu hồ sơ và in thành PDF.

Trước khi gửi cho người khác, kiểm tra báo cáo có nguồn dữ liệu, cutoff, cấu hình, metric, `run_id`, cảnh báo chất lượng và câu “không phải tư vấn đầu tư”. Không xuất `.env.customer`, API key, token, mật khẩu database hoặc dữ liệu khách hàng ngoài phạm vi được phép.

## 7. Sao lưu PostgreSQL

Tạo thư mục backup ngoài repository. Các lệnh dưới đây chỉ đọc database và tạo file dump trên máy host.

PowerShell, chạy tại `oil-agent/deploy`:

```powershell
New-Item -ItemType Directory -Force ..\customer-backups | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
docker compose --env-file .env.customer -f compose.customer.yml exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "..\customer-backups\oil-agent-$stamp.sql"
```

Linux/macOS:

```sh
mkdir -p ../customer-backups
stamp=$(date +%Y%m%d-%H%M%S)
docker compose --env-file .env.customer -f compose.customer.yml exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "../customer-backups/oil-agent-$stamp.sql"
```

Kiểm tra file dump có dung lượng lớn hơn 0 và lưu bản sao ở nơi được mã hóa/quản lý quyền truy cập. Nên backup trước khi nâng cấp và theo lịch phù hợp với tần suất khách nhập dữ liệu.

## 8. Khôi phục không ghi đè database hiện tại

An toàn nhất là khôi phục vào **database mới, rỗng** rồi kiểm tra trước khi đổi ứng dụng sang đó. Không restore đè lên database đang hoạt động.

1. Backup database hiện tại theo mục 7.
2. Dừng riêng service ứng dụng: `docker compose --env-file .env.customer -f compose.customer.yml stop app`.
3. Tạo database mới, ví dụ `oil_agent_restore_20260807`:

   ```sh
   docker compose --env-file .env.customer -f compose.customer.yml exec -T postgres sh -c 'createdb -U "$POSTGRES_USER" oil_agent_restore_20260807'
   ```

4. Nạp file dump vào database mới.

   PowerShell:

   ```powershell
   Get-Content ..\customer-backups\oil-agent-YYYYMMDD-HHMMSS.sql -Raw | docker compose --env-file .env.customer -f compose.customer.yml exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d oil_agent_restore_20260807'
   ```

   Linux/macOS:

   ```sh
   docker compose --env-file .env.customer -f compose.customer.yml exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d oil_agent_restore_20260807' < ../customer-backups/oil-agent-YYYYMMDD-HHMMSS.sql
   ```

5. Đổi `OIL_POSTGRES_DB` trong `.env.customer` sang tên database vừa restore, chạy lại `docker compose ... up -d app`, rồi dùng script verify với tùy chọn bắt buộc runtime.
6. Đối chiếu số run, dataset và báo cáo quan trọng. Giữ database cũ nguyên vẹn cho đến khi khách xác nhận bản khôi phục đúng.

Nếu restore lỗi, giữ log và dừng quy trình; không xóa volume hoặc database cũ. Gói này không bao gồm lệnh xóa/prune/reset dữ liệu.

## 9. Kiểm tra vận hành và hỗ trợ

```powershell
docker compose --env-file .env.customer -f compose.customer.yml ps
docker compose --env-file .env.customer -f compose.customer.yml logs --tail 100 app
.\scripts\verify-customer.ps1 -RequireRunning
```

Khi cần hỗ trợ, cung cấp phiên bản ứng dụng, `run_id`, thời gian lỗi, loại file và log đã loại bỏ secret. Không gửi file dữ liệu thật hoặc `.env.customer` nếu chưa có thỏa thuận bảo mật.
