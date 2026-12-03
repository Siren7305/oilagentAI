# 🛢️ Oil Agent – Trợ lý AI Phân tích & Dự báo Thị trường Dầu mỏ

## 📌 Giới thiệu & Mục đích ra đời

**Oil Agent** là một hệ thống AI Agent tự động hóa được tạo ra nhằm giải quyết bài toán theo dõi, tổng hợp và phân tích biến động phức tạp của thị trường xăng dầu và chuỗi cung ứng năng lượng.

Thay vì phải thu thập tin tức, biểu đồ giá và báo cáo vĩ mô một cách thủ công từ nhiều nguồn rời rạc, **Oil Agent** giúp:
* **Tự động hóa thu thập dữ liệu:** Liên tục cập nhật giá dầu thô (WTI, Brent), tồn kho năng lượng và các tin tức địa chính trị ảnh hưởng đến nguồn cung.
* **Phân tích & Đánh giá tác động:** Tổng hợp thông tin đa chiều, nhận diện xu hướng thị trường và đánh giá mức độ rủi ro biến động giá.
* **Hỗ trợ ra quyết định nhanh:** Cung cấp các bản tóm tắt trực quan, cảnh báo biến động bất thường và gợi ý kịch bản ứng phó cho hoạt động quản trị chi phí, tồn kho và đầu tư.

## ✨ Tính năng chính

* 🔍 **Theo dõi biến động giá thời gian thực:** Cập nhật liên tục các chỉ số giá dầu chuẩn quốc tế và trong nước.
* 📰 **Tổng hợp & Tóm tắt tin tức tự động:** Lọc nhiễu thông tin, tóm tắt các sự kiện quan trọng từ OPEC+, báo cáo tồn kho EIA và tin tức kinh tế vĩ mô.
* 📊 **Phân tích xu hướng & Cảnh báo rủi ro:** Phát hiện sớm các nhịp tăng/giảm bất thường dựa trên dữ liệu lịch sử và tâm lý thị trường.
* 💬 **Tương tác hỏi – đáp thông minh:** Cho phép người dùng đặt câu hỏi trực tiếp bằng ngôn ngữ tự nhiên về tình hình thị trường, nguyên nhân biến động giá hoặc dự báo ngắn hạn.

## 🛠️ Công nghệ sử dụng

* **Ngôn ngữ lập trình:** Python
* **AI & LLM Framework:** LangChain / OpenAI API / Agentic Workflow
* **Xử lý & Phân tích dữ liệu:** Pandas, NumPy
* **Nguồn dữ liệu:** API tài chính, dữ liệu thị trường hàng hóa & tin tức năng lượng

## ⚙️ Hướng dẫn cài đặt & Sử dụng

```bash
# 1. Clone repository về máy
git clone https://github.com/Siren7305/oil-agent.git
cd oil-agent

# 2. Cài đặt các thư viện cần thiết
pip install -r requirements.txt

# 3. Cấu hình API Key trong file .env
cp .env.example .env

# 4. Chạy ứng dụng
python main.py
```

## 👤 Tác giả

* **GitHub:** [Siren7305](https://github.com/Siren7305)

# OIL AGENT PRODUCTION 
## HƯỚNG DẪN CÀI ĐẶT VÀ SỬ DỤNG

Ứng dụng AI Agent lựa chọn mô hình và dự báo xu hướng giá dầu trong 5 phiên giao dịch tiếp theo.

**MỤC TIÊU CỦA TÀI LIỆU**  
Giúp tự cài toàn bộ hệ thống trên Windows, nhập hoặc đồng bộ dữ liệu, huấn luyện và backtest ba mô hình, theo dõi dự báo trên biểu đồ và sử dụng trợ lý Gemini/OpenAI/Groq qua n8n


---

## 01 Cài đặt nhanh

Thực hiện lần lượt các bước dưới đây. Không cần cài Node.js hoặc Python riêng trên máy khách.

### YÊU CẦU TỐI THIỂU
* Windows 10/11 64-bit quyền Administrator
* Tối thiểu 10 GiB trống
* Kết nối Internet ổn định
* Bật Intel VT-x/AMD-V trong BIOS/UEFI
### Các bước thực hiện
1. **Giải nén:** Giải nén toàn bộ ZIP vào đường dẫn ngắn, ví dụ `D:\Oil-Agent`. Không chạy trực tiếp tệp BAT khi vẫn còn nằm trong ZIP.
2. **Chạy bộ cài:** Bấm đúp `CAI-DAT-OIL-AGENT.bat`, sau đó chọn Yes khi Windows hỏi quyền UAC.
3. **Chờ hoàn tất:** Giữ cửa sổ cài đặt mở trong lúc Docker tải image. Thời gian phụ thuộc cấu hình máy và tốc độ Internet.
4. **Khởi động lại nếu được hỏi:** Nếu cần bật WSL 2/Virtual Machine Platform, nhập `Y`. Bộ cài tự đăng ký tiếp tục sau khi đăng nhập lại Windows.
5. **Mở ứng dụng:** Khi hoàn tất, trình duyệt sẽ mở Oil Agent. Địa chỉ mặc định là `http://127.0.0.1:8510`

### ỨNG DỤNG OIL AGENT KHÔNG CẦN ĐĂNG NHẬP
Trang Oil Agent chỉ lắng nghe trên máy cục bộ (`127.0.0.1`). n8n vẫn có tài khoản quản trị riêng; thông tin này được sinh cục bộ trong `installer\windows\LOCAL-ACCESS.txt`
### Kiểm tra gói trước khi cài
Có thể mở PowerShell trong thư mục đã giải nén và chạy:

```powershell
.\CAI-DAT-OIL-AGENT.bat -DryRun
