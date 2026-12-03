# Bản demo tĩnh (một tệp HTML, không cần backend)

Thư mục này dựng một trang HTML duy nhất chạy được toàn bộ giao diện của ứng
dụng — để gửi link cho người khác xem mà không phải cài Docker, PostgreSQL hay
n8n.

**Link đã xuất bản**

| Trang | Link |
| --- | --- |
| Ứng dụng (8 màn hình) | https://claude.ai/code/artifact/da714f03-8bb9-4298-915b-20f13f2ad2fc |
| Báo cáo run xuất từ backend | https://claude.ai/code/artifact/373c6a62-3aaf-4543-85a9-a9b63d5e4f05 |

## Dữ liệu trong bản demo

- **Chuỗi giá đầu vào là bộ dữ liệu `ABCD.xlsx`** ở gốc dự án (sheet `R1`):
  Brent, WTI và sáu biến vĩ mô (DXY, vàng, VIX, OVX, S&P 500, lợi suất Mỹ 10
  năm), 2.194 phiên giao dịch từ 02/01/2018 đến 29/05/2026, không thiếu ô nào.
  Trỏ sang tệp khác bằng biến môi trường `DEMO_DATASET` (và `DEMO_DATASET_SHEET`).
- **Mọi con số còn lại do backend thật của dự án tính ra**: ingest → replay 5
  phiên → dự báo live → huấn luyện 3 classifier trên 5 tầm dự báo → thống kê mô
  tả, kiểm định, ma trận tương quan, backtest từng dòng, dự báo giá T+1..T+5, và
  cả câu trả lời của trợ lý (bộ trả lời fallback trong `app/chat`).
- Các mốc thời gian được suy ra từ chính tệp dữ liệu, không viết cứng: 5 phiên
  replay là `[-38:-33]`, 33 phiên cuối là phần "live", phiên cuối cùng
  (29/05/2026) là mốc dự báo T+1..T+5.
- Một ngoại lệ duy nhất: phiên 20/04/2020 giá WTI đóng cửa âm (-36,98 USD).
  Bảng giá của backend chỉ nhận giá dương nên phiên đó bị loại khỏi chuỗi giá
  WTI; tệp huấn luyện vẫn giữ nguyên giá trị gốc.
- Trang có nhãn "Bản demo · bộ dữ liệu ABCD.xlsx" ở góc dưới trái, mở ra giải
  thích đầy đủ; báo cáo rời có dòng thông báo tương tự ở đầu trang.

## Quy trình dựng lại

```bash
# 1. Sinh dữ liệu: chạy backend thật trên SQLite tạm với ABCD.xlsx (~5-10 phút)
python demo/generate_demo_data.py                    # -> demo/demo-data.json

# 2. Dựng ứng dụng thành một tệp IIFE duy nhất
cd frontend && npx vite build --config vite.config.demo.ts   # -> demo/build/

# 3. Ghép thành trang demo (và trang báo cáo rời)
cd .. 
DEMO_REPORT_URL="<link báo cáo>" node demo/build_demo_page.mjs   # -> demo/oil-agent-demo.html
node demo/build_demo_page.mjs --report                           # -> demo/bao-cao-run.html

# 4. Kiểm tra trước khi xuất bản
node demo/verify_demo_page.mjs                # 35 phép kiểm tra trên DOM thật
DEMO_VERIFY_CHART=1 node demo/verify_demo_page.mjs   # thêm: ECharts vẽ được
node demo/dump_views.mjs "Cấu hình mô hình"    # in nội dung một màn hình để soi
```

## Các tệp

| Tệp | Vai trò |
| --- | --- |
| `market_dataset.py` | Đọc `ABCD.xlsx`, suy ra các mốc replay/live, cấp chuỗi giá cho ingest. |
| `market_simulation.py` | Bộ sinh dữ liệu mô phỏng cũ, giữ lại để dựng demo khi không có tệp dữ liệu. |
| `generate_demo_data.py` | Chạy backend thật, thu mọi phản hồi API vào `demo-data.json`. |
| `mock-api.js` | Thay `window.fetch` bằng bộ định tuyến trả về dữ liệu đã lưu; thêm nhãn demo. |
| `build_demo_page.mjs` | Ghép CSS + dữ liệu + lớp giả lập + bundle thành một tệp HTML. |
| `verify_demo_page.mjs` | Nạp đúng tệp sẽ xuất bản trong jsdom và bấm qua từng màn hình. |
| `dump_views.mjs` | In nội dung hiển thị của từng màn hình khi cần soát tay. |
| `build/` | Kết quả `vite build` (không cần commit). |

## Giới hạn đã biết

- Không có backend nên các thao tác ghi chỉ hiện thông báo: lưu khóa nhà cung
  cấp AI, gọi lại EIA, tải CSV/JSON. Nút "Mở báo cáo / Lưu PDF" mở trang báo cáo
  đã xuất bản. Nút "Tải ảnh PNG" của biểu đồ không hoạt động khi xem trên
  Artifact: trang xuất bản không được cấp quyền tải tệp về máy người xem.
- Các nhãn "Nguồn: U.S. Energy Information Administration (EIA)" trong ứng dụng
  là hằng số của backend, không đổi theo tệp dữ liệu; nguồn thật của bản demo
  được ghi ở nhãn góc dưới trái và ở tên tệp `ABCD.xlsx` trên mọi màn hình run.
- Câu gợi ý "Đã trích ra những biến nào?" rơi vào câu trả lời menu vì bộ từ khoá
  `FEATURE_TOKENS` trong `app/chat/fallback.py` không khớp cách diễn đạt này —
  lỗi sẵn có của backend, không liên quan tới bộ dữ liệu.
- Trợ lý trả lời từ bộ câu hỏi đã lưu (3 gợi ý + 3 kịch bản chiến lược + vài câu
  thường gặp); câu hỏi lạ sẽ nhận câu trả lời liệt kê các chủ đề trả lời được.
- Tải tệp lên ở màn hình "Nguồn & dữ liệu" luôn trả về đúng run đã huấn luyện
  trên `ABCD.xlsx`, và bấm "Huấn luyện" trả về run đó sau ~2,6 giây.
