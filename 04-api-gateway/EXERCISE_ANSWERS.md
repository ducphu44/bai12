# Đáp án Bài Lab - Phần 4: API Security

Phần này giúp bảo vệ AI Agent khỏi bị gọi quá mức, lạm dụng (Abuse) dẫn đến cạn kiệt ngân sách (Cost).

## Lộ trình bảo vệ lý tưởng (Security Flow)
Bất kỳ một request nào gửi đến AI Agent đều phải đi qua 5 lớp bảo vệ sau:
1. **Auth Check:** Có chìa khóa không? (Lỗi 401 nếu thiếu).
2. **Rate Limit:** Có gọi quá nhanh không? (Lỗi 429 nếu spam).
3. **Input Validation:** Câu hỏi có hợp lệ không? (Lỗi 422 nếu sai format).
4. **Cost Check:** Còn tiền không? (Lỗi 402 nếu hết ngân sách).
5. **Agent xử lý:** Nếu qua được 4 cửa trên mới cho gọi model AI (Trả về 200 OK).

---

## Giải quyết các Bài tập (Exercises 4.1 - 4.4)

### Exercise 4.1: API Key Authentication
- **Cơ chế:** Client truyền trực tiếp một khóa bí mật lên phần Header (`X-API-Key: my-secret`). API sẽ kiểm tra xem key này có khớp với key hệ thống lưu không.
- **Ưu điểm:** Cực kỳ dễ triển khai, phù hợp cho nội bộ (Internal API), các kịch bản Server-to-Server, hoặc dùng làm phiên bản thử nghiệm (MVP).
- **Nhược điểm:** Nếu key bị lộ, kẻ gian có thể dùng vĩnh viễn (do API key thường không tự động hết hạn). Khó thu hồi (revoke) key mà không làm ảnh hưởng toàn hệ thống.

### Exercise 4.2: JWT Authentication (JSON Web Token)
- **Cơ chế:** Client đăng nhập (bằng User/Pass) để lấy một "thẻ bài" (Token). Thẻ này có chứa sẵn thông tin phân quyền và quan trọng nhất là có **Thời hạn (Expiration Time)**. Sau đó Client dùng thẻ này nhét vào Header (`Authorization: Bearer <token>`) để gọi API.
- **Điểm khác biệt:** An toàn hơn API Key vì Token có vòng đời ngắn (ví dụ 1 tiếng). Dù bị lộ trên đường truyền thì sau 1 tiếng token đó cũng vô dụng. Phù hợp cho Client-to-Server (App mobile/Web gọi lên API).

### Exercise 4.3: Rate Limiting
- **Mục tiêu:** Chống bị spam (DDoS) hoặc bị cào dữ liệu (Scraping).
- **Cơ chế:** Hệ thống đếm số lần gọi API trong một khoảng thời gian (ví dụ 10 requests / 1 phút). Dữ liệu này thường được lưu vào Redis (giúp đếm siêu nhanh). Nếu Client gọi đến request thứ 11, hệ thống sẽ trả về mã lỗi `429 Too Many Requests`.

### Exercise 4.4: Cost Guard (Bảo vệ ngân sách)
- **Mục tiêu:** LLM API (như OpenAI, Anthropic) tính tiền theo từng Token chữ. Một request có thể đốt hàng ngàn tokens. Rate limit là chưa đủ, ta cần thêm Cost Guard.
- **Cơ chế:** Mỗi lần Client gọi xong, hệ thống cộng dồn tổng số tiền (hoặc token) đã sử dụng vào database. Nếu Client này xài vượt quá ngưỡng ngân sách ($5/tháng), hệ thống chặn lại và báo lỗi `402 Payment Required`.

---

## Trả lời câu hỏi thảo luận (Discussion Questions)
1. **Khi nào nên dùng API Key vs JWT vs OAuth2?**
   - **API Key:** Dùng khi hai con bot/server nói chuyện với nhau (B2B, Server-to-Server).
   - **JWT:** Dùng khi người dùng thật đăng nhập từ ứng dụng di động/web (B2C).
   - **OAuth2:** Dùng khi muốn cho phép bên thứ 3 truy cập dữ liệu mà không lộ mật khẩu gốc (Ví dụ: "Đăng nhập bằng Google/Facebook").

2. **Rate limit nên đặt bao nhiêu request/phút cho AI Agent?**
   - Do AI Agent trả lời chậm và tốn kém, không nên đặt cao. Với user thông thường: **5 - 10 requests/phút** là hợp lý. 

3. **Nếu API key bị lộ, bạn phát hiện và xử lý như thế nào?**
   - **Phát hiện:** Khi thấy hóa đơn (Cost) tăng đột biến bất thường ở một vùng quốc gia lạ, hoặc log hệ thống báo số lượng Request tăng vọt từ một IP lạ.
   - **Xử lý:** Vô hiệu hóa (Revoke/Rotate) ngay lập tức Key đó trong hệ thống, cấp Key mới cho người dùng hợp pháp, đồng thời rà soát lại Git xem có ai lỡ commit Key lên mã nguồn hay không.
