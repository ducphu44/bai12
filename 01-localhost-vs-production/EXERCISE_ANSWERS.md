# Đáp án Bài Lab - Phần 1: Localhost vs Production

## Exercise 1.1: 5 Anti-patterns trong mã nguồn cơ bản
1. **Hardcoded Secrets:** API key (`OPENAI_API_KEY = "sk-..."`) bị ghi trực tiếp vào code. Rất nguy hiểm vì dễ bị lộ trên Git.
2. **Không quản lý cấu hình (No Config Management):** Các biến như `DEBUG = True` bị gắn cứng, khó thay đổi linh hoạt giữa các môi trường.
3. **Sử dụng Print thay vì Logging:** In trực tiếp biến nhạy cảm ra màn hình console và không có định dạng chuẩn (JSON) để hệ thống giám sát dễ dàng phân tích log.
4. **Không có Health Check:** Thiếu các endpoint `/health` để hệ thống đám mây biết được ứng dụng còn sống hay đã chết.
5. **Hardcode Port và Host:** Cố định chạy ở `localhost:8000` và bật `reload=True`. Điều này khiến ứng dụng không thể chạy được trên môi trường Server/Cloud (nơi Port phải được cấp tự động thông qua biến `$PORT`).

## Exercise 1.3: Bảng so sánh (Comparison Table)

| Tính năng (Feature) | Basic (Phát triển) | Advanced (Production) | Tại sao lại quan trọng? (Meaningful Insights) |
|---------|-------|----------|---------------------|
| **Cấu hình (Config)** | Fix cứng trong file code | Đọc từ biến môi trường (Env vars) | Đảm bảo an toàn bảo mật, không bao giờ lộ mật khẩu trên Source Code. Giúp dễ chuyển đổi cấu hình giữa môi trường Test và môi trường Thật. |
| **Kiểm tra sức khỏe (Health check)** | ❌ Không có | ✅ Có (`/health`) | Các nền tảng Cloud (Render, Railway) dựa vào đây để biết ứng dụng có bị treo hay không, từ đó đưa ra quyết định tự động Restart lại ứng dụng. |
| **Ghi nhật ký (Logging)** | Dùng lệnh `print()` | Dùng thư viện `logging` xuất ra JSON | Log dạng JSON giúp các công cụ chuyên dụng dễ dàng tìm kiếm (search), bóc tách lỗi tự động và đưa ra cảnh báo khi hệ thống gặp sự cố. |
| **Tắt ứng dụng (Shutdown)** | Tắt cái rụp (Đột ngột) | Graceful Shutdown (Tắt mềm) | Hệ thống sẽ từ chối nhận thêm yêu cầu mới, nhưng vẫn tiếp tục xử lý cho xong các request đang chạy dở trước khi tắt, tránh làm văng lỗi người dùng. |
