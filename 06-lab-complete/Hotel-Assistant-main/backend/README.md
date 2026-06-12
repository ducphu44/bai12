# Hotel Assistant Backend

FastAPI backend cho prototype **Hotel Amenities Q&A Assistant**. Backend trả lời câu hỏi về khách sạn, hạng phòng, tiện ích, ảnh, chính sách đã biết và địa điểm xung quanh từ dữ liệu JSON tĩnh trong `backend/data/`.

## Cấu trúc

```text
backend/
  app/
    api/          # FastAPI routes
    chatbot/      # Chatbot orchestration
    core/         # Config + model registry
    llm/          # OpenAI/Google provider clients + prompts
    schemas/      # Pydantic request/response schemas
    services/     # Data loader + retrieval logic
    utils/        # Text/language helpers
    main.py       # FastAPI entrypoint
    cli.py        # CLI smoke test
  data/           # hotel-info.json, rooms.json, knowledge-base.json
  .env            # API keys and model config
```

## Chạy backend

```bash
cd Lab6/HotelAssistant/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Mở:

- API docs: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/api/health`
- Model list: `http://127.0.0.1:8000/api/models`

## Chat API

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Phòng nào phù hợp cho 2 người, có bồn tắm, từ 35m2 trở lên?","provider":"none"}'
```

`provider: "none"` dùng retrieval deterministic, không gọi LLM. Có thể dùng `"openai"` hoặc `"google"` nếu `.env` có API key và SDK đã cài.

Có thể ép ngôn ngữ trả lời:

```json
{
  "message": "Ngô Ngọc Đức là ai? Est-ce un employé de l'hôtel ?",
  "provider": "none",
  "response_language": "en"
}
```

## Model selection

Các biến chính trong `.env`:

```env
LLM_PROVIDER=none
LLM_ENABLED=true
OPENAI_MODEL=gpt-5.5
GOOGLE_MODEL=gemini-2.5-flash
OPENAI_MODEL_CHOICES=gpt-5.5,gpt-5.4,gpt-5.2,gpt-4.1,gpt-4.1-mini
GOOGLE_MODEL_CHOICES=gemini-2.5-pro,gemini-2.5-flash,gemini-2.5-flash-lite
```

Endpoint `/api/models?live=true` sẽ thử gọi provider để lấy danh sách model realtime nếu có key hợp lệ. Nếu không, app vẫn trả về danh sách cấu hình mặc định.

## Boundary

Backend không đặt phòng, không hủy/đổi, không check phòng trống theo ngày và không báo giá realtime. Các câu hỏi đó được chặn trước khi gọi LLM và trả fallback an toàn.
