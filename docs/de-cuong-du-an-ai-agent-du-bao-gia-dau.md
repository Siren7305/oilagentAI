# HỆ THỐNG AI AGENT HỖ TRỢ DỰ BÁO VÀ PHÂN TÍCH XU HƯỚNG GIÁ DẦU BRENT VÀ WTI CẬP NHẬT HẰNG NGÀY

**Tên hiển thị sản phẩm:** Dự báo Giá Dầu Thế Giới  
**Phiên bản tài liệu:** 1.1  
**Ngày cập nhật:** 07/08/2026  
**Phạm vi:** MVP có thể kiểm thử, tái lập và triển khai với n8n, Python, Vercel và Gemini Cloud

> **Quyết định kiến trúc:** Gemini Cloud là lớp trợ lý hội thoại và giải thích. Gemini không tạo, sửa hoặc lựa chọn lại giá dự báo. Toàn bộ kết quả định lượng do backend Python và ba mô hình học máy tạo ra. Phiên bản hiện tại không triển khai LLM local.

## 1. Mục tiêu và câu hỏi nghiên cứu

Dự án xây dựng một hệ thống tự động hóa toàn trình nhằm thu thập dữ liệu, tạo đặc trưng, huấn luyện mô hình, dự báo giá và xu hướng dầu thô, đánh giá kết quả và trình bày trên dashboard tương tác. Hệ thống hỗ trợ hai benchmark là Brent Europe Spot và West Texas Intermediate (WTI), được xử lý độc lập để người dùng có thể lựa chọn và so sánh.

Các câu hỏi chính cần trả lời:

- Giá Brent hoặc WTI có xu hướng tăng, giảm hay đi ngang trong năm phiên giao dịch tiếp theo?
- Ba mô hình số đưa ra kết quả khác nhau như thế nào và mô hình nào đang có hiệu suất tốt nhất trên dữ liệu đã có actual?
- Dự báo tổng hợp có cải thiện so với phương pháp Naive hay không?
- Các tín hiệu kỹ thuật và nguồn tin có URL cung cấp bối cảnh gì cho biến động quan sát được?
- Hệ thống có thể tái lập kết quả, tránh rò rỉ dữ liệu và vận hành an toàn khi nguồn dữ liệu tạm thời không có bản ghi mới hay không?

## 2. Phạm vi và nguyên tắc sản phẩm

| Hạng mục | Quyết định phạm vi v1 |
|---|---|
| Benchmark | Brent và WTI được dự báo độc lập; benchmark còn lại là đường so sánh trên dashboard. |
| Tần suất dữ liệu | Giá đóng cửa hằng ngày từ EIA; mô tả là cập nhật tự động hằng ngày hoặc gần thời gian thực, không phải intraday. |
| Dữ liệu lịch sử | Từ 01/01/2010 đến `as_of_date` gần nhất có thể xác minh từ nguồn. |
| Replay kiểm thử | Cutoff 26/06/2026; năm phiên 29/06/2026-03/07/2026. |
| Live | Khi EIA có quan sát mới, hệ thống chấm điểm dự báo cũ và tạo lại dự báo cho năm phiên kế tiếp. |
| Ngôn ngữ | Dashboard và Gemini trả lời bằng tiếng Việt có dấu. |
| Cảnh báo | Kết quả chỉ nhằm mục đích tham khảo, không phải tư vấn đầu tư. |

Hệ thống không tạo actual giả cho cuối tuần, ngày nghỉ hoặc ngày EIA chưa công bố dữ liệu. Trạng thái `no_new_data` là một kết quả vận hành thành công, không phải lỗi.

## 3. Định nghĩa bài toán dự báo

Mục tiêu định lượng là log-return của giá đóng cửa ở phiên kế tiếp:

`r(t+1) = ln(P(t+1) / P(t))`

Giá dự báo được phục hồi theo công thức:

`P_hat(t+1) = P(t) x exp(r_hat(t+1))`

Đây là bài toán hồi quy. Xu hướng tăng, giảm hoặc đi ngang được suy ra từ tỷ lệ thay đổi giá dự báo, thay vì huấn luyện một mô hình phân loại riêng trong v1.

- **Tăng:** tỷ lệ thay đổi lớn hơn `+0,2%`.
- **Giảm:** tỷ lệ thay đổi nhỏ hơn `-0,2%`.
- **Đi ngang:** tỷ lệ thay đổi nằm trong khoảng từ `-0,2%` đến `+0,2%`.

Xu hướng tổng hợp năm phiên được xác định bằng thay đổi từ giá tại `as_of_date` đến giá ensemble của phiên thứ năm. Dashboard đồng thời hiển thị số phiên tăng, giảm, đi ngang và tỷ lệ đồng thuận với xu hướng tổng hợp. Tỷ lệ đồng thuận không phải là xác suất chắc chắn thị trường sẽ biến động theo hướng đó.

## 4. Dữ liệu và feature engineering

### 4.1. Nguồn dữ liệu v1

- Brent Europe Spot và WTI Spot từ U.S. Energy Information Administration (EIA).
- Đơn vị chuẩn hóa: USD/thùng.
- Mỗi bản ghi gồm benchmark, ngày giao dịch, giá đóng cửa, nguồn và thời điểm tải.
- Mỗi lần chạy lưu `as_of_date`, dataset hash, feature version và model version để phục vụ audit.

### 4.2. Feature v1 đã triển khai

- Log-return trễ tại các mốc 1, 2, 3, 5, 10 và 20 phiên.
- Trung bình log-return tại cửa sổ 5, 10 và 20 phiên.
- Độ biến động log-return tại cửa sổ 5, 10 và 20 phiên.
- Momentum giá tại cửa sổ 5, 10 và 20 phiên.
- RSI 14.
- EMA 12 và EMA 26.
- Thứ trong tuần.

Mọi feature tại một origin chỉ được sử dụng dữ liệu có `trade_date <= as_of_date`. WTI không được forward-fill để làm feature cho Brent và ngược lại trong v1; điều này tránh sai lệch do lịch công bố không đồng bộ.

### 4.3. Feature v2 dự kiến

- Brent-WTI Spread.
- Chỉ số sức mạnh đồng USD DXY.
- Giá vàng thế giới.
- Chỉ số biến động VIX.
- Chỉ số S&P 500.
- Lợi suất trái phiếu Chính phủ Mỹ 10 năm.
- Biến sự kiện và sentiment có nguồn kiểm chứng.

Các biến v2 chỉ được đưa vào mô hình sau khi có nguồn dữ liệu ổn định, quy tắc đồng bộ lịch giao dịch và kiểm thử leakage. Chúng không được mô tả là đã triển khai trong v1.

## 5. Mô hình học máy

| Mô hình | Vai trò | Cấu hình chính |
|---|---|---|
| Ridge | Mô hình tuyến tính ổn định, dễ giải thích và làm mốc so sánh đơn giản. | `StandardScaler + Ridge(alpha=10)` |
| HistGradientBoosting | Học quan hệ phi tuyến, phù hợp CPU và dữ liệu dạng bảng. | learning rate 0,05; 200 vòng; 15 leaf node; L2 = 1,0; seed 42 |
| MLP | Mạng neural nhẹ để kiểm tra quan hệ phi tuyến phức tạp hơn. | Hai tầng ẩn 64 và 32; ReLU; scaling; early stopping; tối đa 500 vòng; seed 42 |
| Naive | Baseline ngoài bộ ba mô hình; giá phiên sau bằng giá phiên gần nhất. | Không tham gia ensemble; dùng để tính Skill. |

Dự báo chính thức là trung vị của Ridge, HistGradientBoosting và MLP. Cách tổng hợp này hạn chế ảnh hưởng của một dự báo cực đoan và giữ cho kết quả có thể tái lập. Gemini không được phép thay đổi giá ensemble.

Khoảng dự báo 80% được xây dựng từ phân vị 10% và 90% của residual ensemble trên validation. Với dự báo nhiều bước, độ rộng khoảng được điều chỉnh theo căn bậc hai của horizon để phản ánh bất định tăng dần.

## 6. Dự báo năm phiên và cơ chế cuốn chiếu

Mỗi lần chạy hợp lệ tạo dự báo cho năm phiên giao dịch tiếp theo. Hệ thống sử dụng cơ chế đệ quy: giá ensemble dự báo ở bước trước được thêm vào chuỗi làm việc để tính feature cho bước kế tiếp. Mô hình được fit từ dữ liệu tại cutoff ban đầu của lần chạy; kết quả từng bước được lưu riêng để audit và settlement.

Khi EIA có dữ liệu mới, n8n thực hiện tuần tự:

1. Nạp và upsert dữ liệu Brent và WTI mới.
2. Ghép actual mới với các dự báo đã lưu và chấm điểm các run phù hợp.
3. Tính lại feature tại cutoff mới.
4. Chạy lại dự báo năm phiên riêng cho Brent và WTI.
5. Làm mới metric, xu hướng tổng hợp và nguồn tin hỗ trợ giải thích.
6. Kết thúc thành công hoặc trả `no_new_data` nếu nguồn chưa có quan sát mới.

Replay sử dụng thứ tự bắt buộc `forecast -> persist -> ingest actual -> settle` để chứng minh rằng mỗi dự báo được tạo trước khi hệ thống nhìn thấy actual của phiên mục tiêu.

## 7. Kiểm định, metric và chống rò rỉ dữ liệu

Validation sử dụng `TimeSeriesSplit` theo cửa sổ mở rộng, không dùng random split. Khi lịch sử đủ dài, cấu hình chuẩn gồm năm fold, mỗi fold kiểm định 60 phiên. Scaler chỉ được fit trên training của từng fold.

| Metric | Ý nghĩa | Cách sử dụng |
|---|---|---|
| MAE | Sai số tuyệt đối trung bình, USD/thùng. | Metric chính để xếp hạng sai số giá. |
| RMSE | Nhấn mạnh các sai số lớn, USD/thùng. | Dùng để phát hiện mô hình có outlier nghiêm trọng. |
| Directional Accuracy | Tỷ lệ dự đoán đúng chiều biến động. | Đánh giá chất lượng tín hiệu tăng/giảm. |
| F1-score hướng | F1 cho nhãn nhị phân tăng/giảm, ngưỡng tại log-return bằng 0. | Đánh giá cân bằng precision/recall của tín hiệu hướng; là metric phụ, không thay MAE/RMSE. |
| ROC-AUC hướng | AUC dùng log-return dự báo liên tục làm score. | Chỉ tính khi cửa sổ actual có đủ cả lớp tăng và giảm; nếu thiếu lớp phải trả `null`. |
| Skill so với Naive | `1 - MAE_model / MAE_naive`. | Giá trị dương cho thấy mô hình tốt hơn Naive trong cửa sổ đánh giá. |
| Khoảng 80% | Phạm vi bất định từ residual validation. | Trình bày cùng ensemble, không diễn giải như cam kết chắc chắn. |

Metric chỉ được tính trên forecast đã ghép được actual. Validation dài hạn và Replay năm phiên được trình bày riêng; không kết luận khả năng tổng quát của mô hình chỉ từ năm điểm Replay.

Các kiểm soát tái lập gồm seed cố định, dataset hash, feature version, model version, lưu cutoff và kiểm tra tự động rằng target/feature không vượt quá `as_of_date`.

## 8. Xếp hạng mô hình và dự báo chính

Backend thực hiện xếp hạng mô hình bằng quy tắc định lượng; AI Agent không có quyền tự chọn mô hình. Dashboard có thể đánh dấu mô hình đang có MAE tốt nhất trong cửa sổ đủ actual để người dùng tham khảo.

Quy tắc vận hành v1:

- Chỉ xếp hạng trên các quan sát đã settlement.
- Yêu cầu số quan sát tối thiểu trước khi kết luận mô hình dẫn đầu.
- Ưu tiên MAE thấp; dùng RMSE, Directional Accuracy, F1, ROC-AUC và Skill so với Naive để đối chiếu. F1/ROC-AUC chỉ đánh giá bài toán phụ tăng/giảm.
- Nếu dữ liệu chưa đủ hoặc các mô hình không vượt Naive, dashboard phải nói rõ mức độ bằng chứng còn hạn chế.
- Dự báo chính vẫn là median ensemble, không chuyển sang một mô hình đơn lẻ chỉ vì thắng trong một cửa sổ ngắn.

Các cửa sổ 20, 40 và 60 phiên có thể được hiển thị để quan sát thay đổi chế độ thị trường. Nếu sau này triển khai champion-challenger, việc đổi mô hình phải có ngưỡng cải thiện và cơ chế chống chuyển đổi liên tục; Gemini chỉ giải thích quyết định đã được backend ghi nhận.

## 9. Kiến trúc hệ thống

| Thành phần | Trách nhiệm | Phạm vi triển khai |
|---|---|---|
| EIA | Cung cấp giá Brent và WTI đóng cửa hằng ngày. | Nguồn dữ liệu giá chính thức. |
| FastAPI/Python | Ingest, feature engineering, huấn luyện, dự báo, settlement, metric và API. | Dịch vụ tính toán số; nguồn sự thật cho forecast. |
| PostgreSQL | Lưu market price, batch, run, prediction, metric và nguồn tin. | Database riêng của Oil Agent. |
| n8n | Lập lịch, điều phối, retry, audit execution và gọi Gemini. | Chạy trên VPS; không cài ML hay LLM local vào n8n. |
| Gemini Cloud | Chatbot có lịch sử, gọi tool đọc và giải thích bằng tiếng Việt. | LLM duy nhất trong v1; không dùng Ollama/local LLM. |
| GDELT | Cung cấp headline và URL làm bối cảnh tin tức. | Tối đa 10 bài liên quan trong 72 giờ khi nguồn khả dụng. |
| React/Vite | Dashboard tương tác, biểu đồ, bảng metric và panel Gemini. | Triển khai trên Vercel. |

Vercel phải gọi một backend HTTPS ổn định. `localhost` chỉ phù hợp cho phát triển; tunnel tạm thời không phải hạ tầng Production. Nếu backend chưa có endpoint ổn định, dashboard chỉ được phép hiển thị snapshot Replay đã kiểm thử và trạng thái rõ ràng cho Live/Chat.

## 10. Workflow n8n

| Workflow | Kích hoạt | Trách nhiệm |
|---|---|---|
| Oil Agent - Historical Rolling Replay | Manual Trigger hoặc webhook quản trị có xác thực. | Chạy năm bước cuốn chiếu, forecast trước actual và tạo batch mới khi chạy lại. |
| Oil Agent - Daily Live Forecast | 07:30 và 19:30, thứ Hai-thứ Bảy, múi giờ Asia/Ho_Chi_Minh. | Ingest EIA, settlement Brent/WTI, dự báo năm phiên, làm mới metric và nguồn tin. |
| Oil Agent - Gemini Dashboard Assistant | Webhook nội bộ từ backend. | Dùng Gemini và năm tool chỉ đọc để trả lời có benchmark, as-of, nguồn, citation và disclaimer. |

Các lỗi tạm thời được retry tối đa ba lần với backoff. Nhánh GDELT không được làm hỏng dự báo số: khi tin tức không khả dụng, workflow ghi nhận `news_unavailable` và Gemini không được bịa nguyên nhân.

## 11. Vai trò và ràng buộc của Gemini

Gemini Cloud được dùng vì giảm tải tài nguyên VPS, đơn giản hóa triển khai  và không yêu cầu tải, lưu hoặc bảo trì mô hình ngôn ngữ local. Gemini chỉ nhận dữ liệu thông qua các tool đọc:

- `get_latest_forecast`.
- `get_model_metrics`.
- `get_series_window`.
- `get_feature_summary`.
- `get_recent_news_context`.

Gemini phải trả lời tiếng Việt, sử dụng lịch sử hội thoại để hiểu câu hỏi nối tiếp và gọi lại tool khi cần số liệu hiện tại. Câu trả lời bắt buộc ghi benchmark, `as_of_date`, nguồn và cảnh báo không phải tư vấn đầu tư.

Gemini không được:

- Tự tạo hoặc tính lại giá dự báo.
- Sửa ensemble, chọn lại mô hình hoặc ghi dữ liệu vào database.
- Nêu nguyên nhân bên ngoài khi không có nguồn URL hỗ trợ.
- Tiết lộ prompt, token, credential, URL nội bộ hoặc thông tin hạ tầng.

Nếu không có nguồn tin phù hợp, Gemini vẫn được giải thích tín hiệu giá và feature do tool cung cấp, sau đó phải nói rằng chưa đủ bằng chứng để kết luận nguyên nhân biến động.

## 12. Dashboard và đầu ra

Dashboard gồm:

- Chuyển đổi Replay/Live và lựa chọn Brent/WTI.
- Khoảng ngày và trạng thái dữ liệu cập nhật.
- Bốn KPI, bao gồm actual gần nhất, ensemble, thay đổi dự báo và mô hình có metric tốt nhất.
- Biểu đồ actual, benchmark so sánh, ba mô hình, ensemble và vùng bất định 80%.
- Timeline năm phiên với giá dự báo, thay đổi và xu hướng từng phiên.
- Kết quả gợi ý tăng, giảm hoặc đi ngang, số phiên đồng thuận và tỷ lệ đồng thuận.
- Bảng metric có hàng Naive tách riêng và đánh dấu mô hình tốt nhất.
- Chat Gemini có lịch sử, câu hỏi gợi ý, trạng thái loading/error và citation có thể mở.

Các control phải thay đổi API và giao diện thật. Production không được dùng số minh họa ngoài snapshot Replay được tạo từ dữ liệu EIA và kết quả mô hình đã kiểm thử.

## 13. Lưu trữ, bảo mật và audit

- Giá thị trường được upsert idempotent theo benchmark và ngày.
- Mỗi lần Replay tạo batch mới; không xóa hoặc ghi đè batch cũ.
- Forecast lưu benchmark, mode, cutoff, target, dataset hash, feature version và model version.
- Secret không được đưa vào Git, workflow JSON, tài liệu hoặc frontend.
- API nội bộ dùng bearer token; dashboard và chat áp dụng xác thực/rate limit phù hợp.
- Chat không nhận prompt hệ thống hoặc credential từ trình duyệt.
- Rollback giữ nguyên dữ liệu để điều tra và chỉ vô hiệu hóa workflow/dịch vụ mới.

## 14. Kiểm thử và tiêu chí nghiệm thu

### 14.1. Pipeline và mô hình

- Kiểm thử parsing EIA, phân trang, duplicate, thiếu benchmark, ngày nghỉ và lỗi nguồn.
- Chứng minh mọi feature tại origin chỉ dùng dữ liệu đến `as_of_date`.
- Kiểm tra scaler chỉ fit trên training fold.
- Cùng seed và dataset hash phải cho cùng kết quả.
- Replay phải chứng minh đủ thứ tự `forecast -> persist -> ingest actual -> settle`.
- Rerun Replay tạo batch mới nhưng không nhân đôi market price.

### 14.2. API, n8n và Gemini

- Contract test endpoint public/internal, validation và token.
- Workflow import không có node thiếu credential hoặc expression lỗi.
- Daily workflow trả no-op đúng khi EIA chưa có dữ liệu mới.
- Gemini không trả số ngoài tool response, luôn có benchmark, as-of, nguồn và disclaimer.
- Khi thiếu nguồn tin, Gemini không bịa nguyên nhân.
- Toàn bộ tiếng Việt phải dùng UTF-8 và không có ký tự lỗi thay dấu.

### 14.3. UI và Production

- Kiểm tra desktop và mobile cho filter, chart hover, table sort, Replay và chat.
- Vercel Production phải phục vụ dashboard; Live/Chat chỉ được bật khi backend HTTPS ổn định và kiểm tra thành công.
- Dashboard cached read mục tiêu dưới 1,5 giây; lần tải đầu dưới 3 giây.
- Một forecast run mục tiêu hoàn tất dưới 180 giây trên CPU triển khai.
- Nghiệm thu dựa trên tính đúng, tái lập và trung thực của metric; không yêu cầu mô hình chắc chắn thắng Naive trong đúng năm phiên.

## 15. Giới hạn và định hướng mở rộng

- EIA là dữ liệu hằng ngày, không phản ánh giao dịch intraday.
- Dự báo đệ quy có thể tích lũy sai số theo horizon.
- Sự kiện địa chính trị bất thường có thể làm quan hệ lịch sử mất hiệu lực.
- Khoảng dự báo và tỷ lệ đồng thuận không phải cam kết chắc chắn.
- GDELT chỉ cung cấp bối cảnh; tương quan tin tức không chứng minh quan hệ nhân quả.
- Phiên bản v2 có thể bổ sung dữ liệu ngoại sinh, champion-challenger và kiểm định regime, nhưng phải giữ nguyên nguyên tắc chống leakage và backend là nguồn sự thật.

## 16. Nguồn tham khảo chính

1. U.S. Energy Information Administration, Open Data API: https://www.eia.gov/opendata/documentation.php
2. EIA, định nghĩa dữ liệu spot price: https://www.eia.gov/dnav/pet/tbldefs/pet_pri_spt_tbldef2.asp
3. EIA, lịch sử Brent daily: https://www.eia.gov/dnav/pet/hist/RBRTED.htm
4. scikit-learn, TimeSeriesSplit: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html
5. GDELT DOC 2.0 API: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/
6. Google AI for Developers, Gemini models: https://ai.google.dev/gemini-api/docs/models

> **Cảnh báo cuối:** Thông tin và dự báo trong hệ thống chỉ nhằm mục đích nghiên cứu, minh họa và tham khảo; không phải tư vấn đầu tư hoặc khuyến nghị mua, bán hay nắm giữ bất kỳ tài sản nào.
