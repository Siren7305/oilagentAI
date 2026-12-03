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
