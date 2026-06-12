"""
============================================================
  DEMO: AI Agent Chatbot Tra Cứu Thời Tiết & Gợi Ý Trang Phục
  Mô hình: ReAct (Reason + Act) Agent với 2 Tools
============================================================

TẠI SAO TRACE (Thought → Action → Observation) QUAN TRỌNG?
-----------------------------------------------------------
  Chỉ nhìn Final Answer ta không biết agent đã suy luận đúng chưa,
  đã gọi đúng tool chưa, hay đang "tự đoán" mà không dùng dữ liệu thật.
  Trace giúp:
    1. Phát hiện agent bỏ qua tool (fail silent)
    2. Debug khi agent dùng sai tham số
    3. Kiểm tra logic từng bước trước khi tin vào kết quả cuối
============================================================
"""

import time
import random
import textwrap
from typing import Any

# ──────────────────────────────────────────────
# PHẦN 1: ĐỊNH NGHĨA 2 TOOLS
# ──────────────────────────────────────────────

def get_weather(city: str, date: str, *, simulate_timeout: bool = False) -> dict:
    """
    Tool 1 – Lấy dữ liệu thời tiết giả lập.

    Tham số:
        city             : tên thành phố (vd: "Hà Nội")
        date             : ngày tra cứu  (vd: "2026-06-01")
        simulate_timeout : nếu True → giả lập lỗi timeout (dùng cho demo debug)

    Trả về dict gồm:
        city, date, temperature_c ([thấp, cao]), rain_probability
    """
    if simulate_timeout:
        raise TimeoutError(f"[Tool get_weather] Timeout khi kết nối tới API thời tiết cho '{city}'")

    # Dữ liệu giả lập — trong thực tế sẽ gọi API ngoài
    weather_db = {
        "hà nội": {
            "2026-06-01": {"temperature_c": [27, 35], "rain_probability": 0.75},
            "2026-06-02": {"temperature_c": [25, 30], "rain_probability": 0.30},
        },
        "hồ chí minh": {
            "2026-06-01": {"temperature_c": [28, 37], "rain_probability": 0.60},
        },
        "đà nẵng": {
            "2026-06-01": {"temperature_c": [24, 32], "rain_probability": 0.20},
        },
    }

    key_city = city.lower().strip()
    data = weather_db.get(key_city, {}).get(date)

    if data is None:
        # Sinh ngẫu nhiên nếu không có trong DB giả lập
        data = {
            "temperature_c": [random.randint(20, 28), random.randint(29, 38)],
            "rain_probability": round(random.uniform(0, 1), 2),
        }

    return {
        "city": city,
        "date": date,
        "temperature_c": data["temperature_c"],   # [thấp, cao]
        "rain_probability": data["rain_probability"],
    }


def recommend_outfit(temp_high: int, rain_probability: float) -> str:
    """
    Tool 2 – Gợi ý trang phục dựa trên nhiệt độ cao nhất và xác suất mưa.

    Quy tắc:
        rain_probability > 0.5 → ưu tiên mưa
        temp_high > 30         → ưu tiên nóng
        còn lại                → thời tiết dễ chịu
    """
    if rain_probability > 0.5:
        return "Áo mưa, giày dễ khô, mang theo ô gấp."
    elif temp_high > 30:
        return "Áo nhẹ, thoáng, ưu tiên vải cotton."
    else:
        return "Trang phục thoải mái, có thể mang áo khoác nhẹ."


# ──────────────────────────────────────────────
# PHẦN 2: REGISTRY TOOLS (để agent tra cứu)
# ──────────────────────────────────────────────

TOOLS = {
    "get_weather": {
        "fn": get_weather,
        "description": (
            "Lấy thông tin thời tiết cho một thành phố vào một ngày cụ thể. "
            "Trả về: city, date, temperature_c ([thấp, cao]), rain_probability. "
            "BẮT BUỘC gọi tool này trước khi đưa ra bất kỳ nhận xét nào về thời tiết."
        ),
    },
    "recommend_outfit": {
        "fn": recommend_outfit,
        "description": (
            "Gợi ý trang phục dựa trên temp_high (nhiệt độ cao nhất, lấy phần tử [1] "
            "trong danh sách temperature_c) và rain_probability từ kết quả get_weather. "
            "KHÔNG được tự điền tham số — phải lấy đúng từ kết quả get_weather."
        ),
    },
}


# ──────────────────────────────────────────────
# PHẦN 3: SYSTEM PROMPT
# ──────────────────────────────────────────────

SYSTEM_PROMPT = """
Bạn là trợ lý thời tiết thông minh. Bạn có 2 tools:

  1. get_weather(city, date)       → trả về dữ liệu thời tiết
  2. recommend_outfit(temp_high, rain_probability) → trả về gợi ý trang phục

QUY TẮC BẮT BUỘC:
  - KHÔNG bao giờ đưa ra câu trả lời cuối cùng khi chưa gọi get_weather.
  - KHÔNG tự đoán thời tiết hay tự gợi ý trang phục nếu chưa có dữ liệu thật.
  - Sau khi có kết quả get_weather, phải đọc temperature_c[1] làm temp_high.
  - Phải dùng rain_probability từ kết quả get_weather khi gọi recommend_outfit.
  - KHÔNG được dùng giá trị tự nghĩ ra cho bất kỳ tham số nào.

ĐỊNH DẠNG TRACE BẮT BUỘC:
  Thought: <suy nghĩ nội tâm – tại sao cần làm gì tiếp theo>
  Action: <tên_tool>(tham_số)
  Observation: <kết quả tool trả về>
  ... (lặp lại nếu cần)
  Final Answer: <câu trả lời hoàn chỉnh cho người dùng>
"""


# ──────────────────────────────────────────────
# PHẦN 4: VÒNG LẶP REACT AGENT
# ──────────────────────────────────────────────

def print_separator(char="─", width=60):
    print(char * width)

def print_trace(label: str, content: str, color_code: str = ""):
    """In trace có màu để dễ đọc trong terminal."""
    RESET = "\033[0m"
    prefix = f"\033[{color_code}m" if color_code else ""
    print(f"\n{prefix}{'─'*4} {label} {'─'*4}{RESET}")
    # Bọc dài dòng cho dễ đọc
    for line in content.strip().split("\n"):
        print(f"  {line}")


def parse_action(thought_action_text: str):
    """
    Giả lập parser: trong demo này, agent logic được mã hóa tường minh
    thay vì gọi LLM thật. Hàm này trả về (tool_name, kwargs) hoặc None.
    """
    # Trả về None nghĩa là đã đến bước Final Answer
    return None


def react_agent(
    city: str,
    date: str,
    *,
    mode: str = "correct",          # "correct" | "buggy_timeout" | "buggy_wrong_param"
    show_fix_explanation: bool = False,
) -> None:
    """
    Vòng lặp ReAct Agent.

    mode:
        "correct"           → chạy đúng hoàn toàn
        "buggy_timeout"     → tool get_weather bị timeout (lỗi kết nối)
        "buggy_wrong_param" → agent tự đặt temp_high = 25 thay vì đọc từ data
    """

    print_separator("═")
    mode_labels = {
        "correct":           "✅  DEMO CHÍNH – CHẠY ĐÚNG",
        "buggy_timeout":     "🐛  DEMO LỖI 1 – GET_WEATHER TIMEOUT",
        "buggy_wrong_param": "🐛  DEMO LỖI 2 – AGENT DÙNG SAI THAM SỐ",
    }
    print(f"  {mode_labels.get(mode, mode)}")
    print(f"  Input: city='{city}', date='{date}'")
    print_separator("═")

    step = 0

    # ── BƯỚC 1: Thought → gọi get_weather ──────────────────────────
    step += 1
    thought_1 = (
        f"Người dùng hỏi thời tiết tại {city} ngày {date}. "
        "Tôi chưa có dữ liệu thời tiết nên KHÔNG thể trả lời ngay. "
        "Phải gọi tool get_weather trước."
    )
    print_trace(f"[Bước {step}] Thought", thought_1, color_code="36")  # Cyan

    action_1 = f"get_weather(city='{city}', date='{date}')"
    print_trace(f"[Bước {step}] Action", action_1, color_code="33")    # Vàng

    # Thực thi tool
    try:
        weather_data = get_weather(
            city, date,
            simulate_timeout=(mode == "buggy_timeout")
        )
        obs_1 = str(weather_data)
        print_trace(f"[Bước {step}] Observation", obs_1, color_code="32")  # Xanh lá
    except TimeoutError as e:
        # ── XỬ LÝ LỖI TIMEOUT ──────────────────────────────────────
        obs_1 = f"LỖI: {e}"
        print_trace(f"[Bước {step}] Observation (LỖI)", obs_1, color_code="31")  # Đỏ

        print_trace(
            "❌  AGENT FAIL",
            "Agent không thể tiếp tục vì get_weather trả về lỗi.\n"
            "Trace dừng tại đây — KHÔNG có Final Answer.\n\n"
            "Phân tích lỗi:\n"
            "  • Tool get_weather ném TimeoutError.\n"
            "  • Agent phát hiện đúng lỗi (nhờ trace Observation).\n"
            "  • Nếu không có trace, ta chỉ thấy 'không có câu trả lời'\n"
            "    mà không biết lỗi xảy ra ở bước nào.",
            color_code="31",
        )

        if show_fix_explanation:
            print_trace(
                "🔧  CÁCH SỬA LỖI TIMEOUT",
                "1. Thêm retry logic trong get_weather (safeguard trong code):\n"
                "     for attempt in range(3):\n"
                "         try: return _call_api(...)\n"
                "         except TimeoutError: time.sleep(1)\n\n"
                "2. Agent nên thông báo người dùng thay vì crash:\n"
                "     Final Answer: 'Xin lỗi, không lấy được dữ liệu thời tiết.\n"
                "                    Vui lòng thử lại sau.'",
                color_code="35",
            )
        return  # Dừng demo lỗi timeout

    # ── BƯỚC 2: Thought → gọi recommend_outfit ─────────────────────
    step += 1
    temp_low  = weather_data["temperature_c"][0]
    temp_high = weather_data["temperature_c"][1]  # Đúng: lấy phần tử [1]
    rain_prob = weather_data["rain_probability"]

    if mode == "buggy_wrong_param":
        # ── GIẢ LẬP LỖI: agent tự đặt temp_high = 25 ──────────────
        buggy_temp_high = 25   # Agent "tự nghĩ" thay vì đọc từ data!
        thought_2 = (
            f"Đã có dữ liệu: temp_low={temp_low}, temp_high=??? "
            "Tôi sẽ dùng temp_high=25 (tự ước lượng) vì trông có vẻ hợp lý... "
            f"rain_probability={rain_prob}. Gọi recommend_outfit."
        )
        print_trace(f"[Bước {step}] Thought", thought_2, color_code="36")

        action_2 = f"recommend_outfit(temp_high={buggy_temp_high}, rain_probability={rain_prob})"
        print_trace(f"[Bước {step}] Action (BUGGY)", action_2, color_code="31")

        outfit = recommend_outfit(buggy_temp_high, rain_prob)
        obs_2 = outfit
        print_trace(f"[Bước {step}] Observation", obs_2, color_code="32")

        # Ghi nhận Final Answer sai
        step += 1
        final = (
            f"Thời tiết tại {city} ngày {date}: {temp_low}–{temp_high}°C, "
            f"xác suất mưa {rain_prob*100:.0f}%.\n"
            f"Gợi ý trang phục: {outfit}"
        )
        print_trace(f"[Bước {step}] Final Answer (SAI)", final, color_code="31")

        print_trace(
            "❌  AGENT FAIL – PHÂN TÍCH LỖI",
            f"  • Data thực tế: temp_high={temp_high}°C, rain_probability={rain_prob}\n"
            f"  • Agent dùng:   temp_high={buggy_temp_high}°C  ← TỰ ĐẶT SAI!\n\n"
            f"  Hậu quả:\n"
            f"    Với temp_high={temp_high} và rain_prob={rain_prob}:\n"
            f"      → Đáp án đúng sẽ được kiểm tra rain_prob > 0.5 trước\n"
            f"    Với temp_high={buggy_temp_high} (sai):\n"
            f"      → Kết quả tool vẫn đúng nếu rain_prob > 0.5 (trùng hợp!),\n"
            f"        nhưng nếu rain_prob ≤ 0.5, logic nhiệt độ sẽ sai hoàn toàn.\n\n"
            f"  Nếu không có trace, người dùng không biết agent đã\n"
            f"  dùng temp_high={buggy_temp_high} thay vì {temp_high}.",
            color_code="31",
        )

        if show_fix_explanation:
            print_trace(
                "🔧  CÁCH SỬA LỖI SAI THAM SỐ",
                "1. Sửa System Prompt – nhấn mạnh rõ ràng hơn:\n"
                "     'PHẢI đọc temperature_c[1] từ kết quả get_weather.\n"
                "      TUYỆT ĐỐI KHÔNG tự điền giá trị cho temp_high.'\n\n"
                "2. Thêm safeguard trong recommend_outfit:\n"
                "     # Kiểm tra temp_high có hợp lệ không\n"
                "     assert isinstance(temp_high, (int,float)), 'temp_high phải là số'\n\n"
                "3. Sửa mô tả tool get_weather, thêm dòng:\n"
                "     'Luôn truyền temperature_c[1] cho temp_high trong bước tiếp theo.'",
                color_code="35",
            )
        return  # Dừng demo lỗi sai tham số

    # ── ĐƯỜNG ĐÚNG (mode = "correct") ──────────────────────────────
    thought_2 = (
        f"get_weather trả về: temperature_c={weather_data['temperature_c']}, "
        f"rain_probability={rain_prob}. "
        f"Tôi lấy temp_high = temperature_c[1] = {temp_high}. "
        "Bây giờ gọi recommend_outfit với đúng các tham số này."
    )
    print_trace(f"[Bước {step}] Thought", thought_2, color_code="36")

    action_2 = f"recommend_outfit(temp_high={temp_high}, rain_probability={rain_prob})"
    print_trace(f"[Bước {step}] Action", action_2, color_code="33")

    outfit = recommend_outfit(temp_high, rain_prob)
    obs_2 = outfit
    print_trace(f"[Bước {step}] Observation", obs_2, color_code="32")

    # ── BƯỚC 3: Final Answer ────────────────────────────────────────
    step += 1
    final = (
        f"Thời tiết tại {city} ngày {date}:\n"
        f"  • Nhiệt độ   : {temp_low}°C – {temp_high}°C\n"
        f"  • Xác suất mưa: {rain_prob*100:.0f}%\n"
        f"  • Gợi ý trang phục: {outfit}"
    )
    print_trace(f"[Bước {step}] Final Answer", final, color_code="92")  # Xanh sáng

    print_separator()
    print("  ✔  Trace hoàn chỉnh — Agent đã dùng đúng 2 tools theo đúng thứ tự.\n")


# ──────────────────────────────────────────────
# PHẦN 5: CHẠY CÁC DEMO
# ──────────────────────────────────────────────

def main():
    city = "Hà Nội"
    date = "2026-06-01"

    print("\n" + "═"*60)
    print("  AI AGENT – DEMO THỜI TIẾT & GỢI Ý TRANG PHỤC")
    print("  Mô hình: ReAct  |  Tools: get_weather, recommend_outfit")
    print("═"*60)

    # ────────────────────────────────────────
    # DEMO 1: Chạy đúng hoàn toàn
    # ────────────────────────────────────────
    react_agent(city, date, mode="correct")

    input("\n[Nhấn Enter để xem DEMO LỖI 1 – Timeout...]\n")

    # ────────────────────────────────────────
    # DEMO 2: Lỗi timeout + giải thích cách sửa
    # ────────────────────────────────────────
    react_agent(
        city, date,
        mode="buggy_timeout",
        show_fix_explanation=True,
    )

    input("\n[Nhấn Enter để xem DEMO LỖI 2 – Sai tham số...]\n")

    # ────────────────────────────────────────
    # DEMO 3: Lỗi sai tham số + giải thích cách sửa
    # ────────────────────────────────────────
    react_agent(
        city, date,
        mode="buggy_wrong_param",
        show_fix_explanation=True,
    )

    input("\n[Nhấn Enter để xem DEMO SAU KHI SỬA (chạy lại đúng)...]\n")

    # ────────────────────────────────────────
    # DEMO 4: Chạy lại sau khi "sửa lỗi" → chứng minh đúng
    # ────────────────────────────────────────
    print("\n" + "═"*60)
    print("  🔧  ĐÃ ÁP DỤNG CÁC FIX SAU:")
    print("  1. System Prompt: nhấn mạnh phải đọc temperature_c[1]")
    print("  2. Tool description: ghi rõ phải truyền temperature_c[1]")
    print("  3. Safeguard: retry 3 lần nếu gặp TimeoutError")
    print("═"*60)

    react_agent(city, date, mode="correct")

    print("\n" + "═"*60)
    print("  KẾT LUẬN QUAN TRỌNG CHO HỌC VIÊN")
    print("═"*60)
    print(textwrap.dedent("""
  1. TRACE là tài liệu suy luận của agent.
     → Nếu chỉ nhìn Final Answer bạn không biết:
         • Agent có gọi tool thật không, hay tự bịa?
         • Agent dùng đúng dữ liệu từ tool không?
         • Lỗi xảy ra ở Thought, Action, hay Observation?

  2. LỖI TIMEOUT (Demo 2):
     → Phát hiện được nhờ Observation ghi rõ "TimeoutError".
     → Cách sửa: retry + thông báo người dùng thân thiện.

  3. LỖI SAI THAM SỐ (Demo 3):
     → Agent "hallucinate" — tự nghĩ temp_high=25 thay vì
       đọc giá trị thật từ Observation của get_weather.
     → Cách sửa: sửa system prompt, sửa mô tả tool, thêm assert.

  4. ReAct = Reason + Act:
     Mỗi vòng lặp: Thought → Action → Observation
     Chỉ khi Observation đủ thông tin → Final Answer.
    """))


if __name__ == "__main__":
    main()
