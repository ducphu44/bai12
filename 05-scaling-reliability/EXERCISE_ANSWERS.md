# Đáp án Bài Lab - Phần 5: Scaling & Reliability

Phần này trang bị cho bạn 2 kỹ năng cốt lõi để đảm bảo ứng dụng không bao giờ bị "sập" và có thể nhân bản lên hàng trăm server khi lượng người dùng tăng vọt.

## Exercise 5.1 & 5.2: Health Check và Graceful Shutdown
1. **Health Check (Liveness Probe - `/health`):** API báo cáo trạng thái sống còn của ứng dụng. Nếu trả về lỗi, các nền tảng Cloud (Render, Railway, Kubernetes) sẽ tự động "đập đi xây lại" (restart) container.
2. **Readiness Check (Readiness Probe - `/ready`):** Báo cáo xem ứng dụng đã sẵn sàng "tiếp khách" chưa. Khi ứng dụng đang nạp mô hình AI nặng, hoặc đang chuẩn bị tắt, API này sẽ báo lỗi `503`. Nhờ vậy, Load Balancer sẽ không chuyển thêm request mới vào nó.
3. **Graceful Shutdown (Tắt mềm):** 
   - Khi có lệnh tắt/cập nhật hệ thống (SIGTERM), ứng dụng không tắt cái "rụp".
   - Nó lập tức chuyển `/ready` thành False (không nhận request mới).
   - Sau đó, nó ngoan ngoãn chờ các request hiện tại (đang được xử lý dở dang) hoàn thành nốt.
   - Khi toàn bộ công việc về 0 (`in_flight_requests = 0`), nó mới tự động tắt một cách an toàn. Nhờ vậy, không có request nào bị mất hay văng lỗi.

## Exercise 5.3: Stateless Design (Kiến trúc không trạng thái)
- **Vấn đề:** Trước đây, lịch sử hội thoại (Session) được lưu trên RAM (Stateful). Nếu có 3 Server chạy cùng lúc, người dùng nhắn tin cho Server 1, sau đó tin nhắn thứ 2 bị đẩy sang Server 2, Server 2 sẽ ngơ ngác không biết người dùng đang nói về chuyện gì.
- **Giải pháp:** Chuyển toàn bộ lịch sử chat lưu vào **Database trung tâm (Redis)**. Bây giờ, bất kỳ Server nào cũng có thể kết nối vào Redis để lấy lịch sử chat cũ ra xem. Các Server giờ đây trở nên hoàn toàn "trống rỗng" (Stateless), rất dễ dàng để xóa đi hay tạo thêm.

## Exercise 5.4 & 5.5: Load Balanced Stack và Kiểm chứng
- Lệnh thần thánh `docker compose up --scale agent=3` giúp tạo ra cùng lúc 3 bản sao chép (3 container) của Agent.
- Bộ cân bằng tải **Nginx** đứng trước sẽ rải đều các luồng traffic vào 3 Server này.
- **Kiểm chứng:** Dù request của bạn bị quăng cho Server 1, 2 hay 3 giải quyết đi chăng nữa, AI Agent vẫn trả lời rất logic vì nó luôn lôi được lịch sử (Session) từ Redis ra. Hệ thống giờ đây chịu tải gấp 3 lần!
