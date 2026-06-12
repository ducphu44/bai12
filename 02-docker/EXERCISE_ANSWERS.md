# Đáp án Bài Lab - Phần 2: Docker

## Exercise 2.1: Phân tích Dockerfile
1. **Base image `python:3.11-slim`:** Đây là hệ điều hành Linux siêu nhẹ (đã cắt giảm các thành phần không cần thiết) có cài sẵn Python 3.11.
2. **Working directory (`WORKDIR /app`):** Tạo và di chuyển vào thư mục `/app` trong Docker để cô lập mã nguồn, giúp cấu trúc file rõ ràng.
3. **Copy requirements first:** Tận dụng cơ chế Caching của Docker. Nếu mã nguồn thay đổi nhưng file thư viện không đổi, Docker sẽ không phải tải lại các thư viện (vốn rất tốn thời gian) mà chỉ copy lại mã nguồn.
4. **CMD vs ENTRYPOINT:** `CMD` là lệnh mặc định và có thể bị người dùng dễ dàng ghi đè (override) khi gõ lệnh run. `ENTRYPOINT` là lệnh cố định, biến container chạy giống hệt như một file thực thi (executable) bình thường.

## Exercise 2.3: Multi-stage Build Benefits
- Hình ảnh `basic-agent` có dung lượng khoảng **1.67GB** / **413MB** (tùy định dạng).
- Sau khi sử dụng kỹ thuật Multi-stage build, hình ảnh `production-agent` chỉ còn khoảng **262MB** / **56.7MB**.
- **Kết luận:** Dung lượng giảm từ 50% - 70%. Giúp tiết kiệm chi phí lưu trữ, băng thông mạng, thời gian kéo (pull) và tăng tốc độ khởi động (deployment) trên Cloud.

## Exercise 2.4: Sơ đồ kiến trúc và Kiểm tra hệ thống (Test Stack)

Dưới đây là sơ đồ kiến trúc hoàn chỉnh thể hiện cách các Container nói chuyện với nhau thông qua Docker Network:

```mermaid
flowchart LR
    subgraph "Docker Network (Internal)"
        direction LR
        B[Nginx Proxy] -->|Port 8000| C[AI Agent API]
        C <-->|Port 6379| D[(Redis Database)]
    end
    
    A[Người dùng / Internet] -->|Port 80 HTTP| B
    
    classDef proxy fill:#f9f,stroke:#333,stroke-width:2px;
    classDef app fill:#bbf,stroke:#333,stroke-width:2px;
    classDef db fill:#bfb,stroke:#333,stroke-width:2px;
    
    class B proxy;
    class C app;
    class D db;
```

**Kết quả Test Stack qua Nginx (Port 80):**
Đã thực thi thành công lệnh `curl -s http://localhost/health` và nhận được phản hồi:
```json
{"status":"ok","uptime_seconds":179.7,"version":"2.0.0","timestamp":"2026-06-12T05:20:25.888543"}
```
Hệ thống hoạt động trơn tru theo đúng sơ đồ mạng.
