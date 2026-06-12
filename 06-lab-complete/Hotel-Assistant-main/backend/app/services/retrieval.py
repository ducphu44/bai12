"""Rule-based structured retrieval for the HotelInfo Assistant."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.services.data_loader import HotelDataStore
from app.utils.text import compact_source, contains_any, format_vnd, normalize_text


BOOKING_KEYWORDS = [
    "dat phong",
    "book",
    "booking",
    "reserve",
    "giu phong",
    "huy",
    "cancel",
    "doi ngay",
    "change date",
    "refund",
    "hoan tien",
    "thanh toan",
    "payment",
]
AVAILABILITY_KEYWORDS = [
    "con phong",
    "het phong",
    "available",
    "availability",
    "tonight",
    "tomorrow",
    "hom nay",
    "ngay mai",
    "toi nay",
]
REALTIME_PRICE_KEYWORDS = [
    "gia toi nay",
    "gia hom nay",
    "gia ngay",
    "bao nhieu dem nay",
    "real-time",
    "realtime",
    "tonight price",
]
CORRECTION_KEYWORDS = ["khong dung", "sai", "nham", "khong phai", "correction", "wrong", "incorrect"]
COMPARE_KEYWORDS = ["so sanh", "khac nhau", "compare", "difference", "vs", "voi"]
NEARBY_KEYWORDS = ["gan", "nearby", "xung quanh", "di bo", "walking", "atm", "nha thuoc", "pharmacy", "quan an", "restaurant", "cafe", "choi", "attraction", "san bay"]
AMENITY_KEYWORDS = ["tien ich", "amenity", "wifi", "ho boi", "pool", "gym", "spa", "bua sang", "breakfast", "bai xe", "parking", "dua don", "airport", "giat la", "laundry"]
POLICY_KEYWORDS = ["chinh sach", "policy", "tre em", "children", "giuong phu", "extra bed", "thu cung", "pet", "hut thuoc", "smoking", "checkin", "checkout"]
ROOM_KEYWORDS = ["phong", "room", "giuong", "bed", "bon tam", "bathtub", "ban cong", "balcony", "view", "m2", "nguoi", "family", "gia dinh", "bep"]
PERSON_LOOKUP_KEYWORDS = [
    " la ai",
    "who is",
    "est ce",
    "employe",
    "employé",
    "nhan vien",
    "staff",
    "personnel",
]
STOPWORDS = {
    "co",
    "khong",
    "va",
    "voi",
    "cho",
    "toi",
    "minh",
    "nao",
    "gi",
    "la",
    "the",
    "duoc",
    "khach",
    "san",
    "hotel",
    "is",
    "are",
    "and",
    "or",
    "for",
    "me",
    "please",
    "mien",
    "phi",
    "free",
    "fee",
    "gan",
    "trong",
    "phut",
    "di",
    "bo",
    "walk",
    "walking",
    "minutes",
    "minute",
    "bao",
    "nhieu",
    "quan",
}


@dataclass(slots=True)
class HotelRetriever:
    store: HotelDataStore

    def retrieve(self, message: str, language: str, session_id: str | None = None) -> dict[str, Any]:
        normalized = normalize_text(message)
        intents = self._detect_intents(normalized)
        context: dict[str, Any] = {
            "hotel": self._hotel_context(),
            "query": message,
            "normalized_query": normalized,
            "session_id": session_id,
            "intents": intents,
            "confidence": "medium",
            "sources": [],
            "cards": [],
            "sections": [],
            "warnings": [],
            "llm_allowed": True,
        }

        if any(intent.startswith("out_of_scope") for intent in intents):
            context["confidence"] = "boundary"
            context["llm_allowed"] = False
            context["sections"].append(
                {
                    "type": "boundary",
                    "title": "Ngoài phạm vi" if language == "vi" else "Out of scope",
                    "fallback": self.store.fallback_vi,
                    "booking_link": self.store.hotel.get("contact", {}).get("booking_link"),
                    "front_desk": self.store.hotel.get("contact", {}).get("phone"),
                }
            )
            context["sources"].append("hotel-info.answer_boundaries")

        if "correction" in intents:
            context["confidence"] = "needs_review"
            context["sections"].append(self._correction_section(message))
            context["sources"].append("knowledge-base.unanswered_or_correction_log_samples")

        if "unknown_person_or_staff" in intents:
            context["confidence"] = "low"
            context["llm_allowed"] = False
            context["sections"].append(self._unknown_person_section(message))
            context["sources"].append("hotel-info.json")
            return self._dedupe_context(context)

        boundary_only = any(intent.startswith("out_of_scope") for intent in intents) and not any(
            intent in intents for intent in ["room_compare", "amenity_policy", "nearby_place", "correction"]
        )
        if boundary_only:
            context["intents"] = [intent for intent in intents if intent.startswith("out_of_scope")]
            return self._dedupe_context(context)

        if "room_compare" in intents:
            section = self._compare_rooms(normalized)
            context["sections"].append(section)
            context["cards"].extend(section.get("rooms", []))
            context["sources"].append("rooms.json")

        if "room_search" in intents:
            section = self._search_rooms(normalized)
            context["sections"].append(section)
            context["cards"].extend(section.get("rooms", []))
            context["sources"].append("rooms.json")
            if section.get("confidence") == "low":
                context["confidence"] = "low"

        if "amenity_policy" in intents:
            section = self._amenities_and_policies(normalized)
            context["sections"].append(section)
            context["sources"].append("knowledge-base.hotel_amenities")
            if section.get("has_unknown_fee"):
                context["confidence"] = "low"

        if "nearby_place" in intents:
            section = self._nearby_places(normalized)
            context["sections"].append(section)
            context["cards"].extend(section.get("places", []))
            context["sources"].append("knowledge-base.nearby_places")

        if not context["sections"]:
            context["sections"].append(self._general_hotel_section())
            context["sources"].append("hotel-info.json")

        return self._dedupe_context(context)

    def render_answer(self, context: dict[str, Any], language: str) -> str:
        if language == "fr":
            return self._render_answer_fr(context)
        if language != "vi":
            return self._render_answer_en(context)
        lines: list[str] = []
        for section in context.get("sections", []):
            section_type = section.get("type")
            if section_type == "boundary":
                lines.append(self.store.fallback_vi)
            elif section_type == "unknown_person":
                lines.append(
                    f"Mình không có dữ liệu về “{section.get('subject')}” trong thông tin khách sạn được cung cấp, "
                    "nên không thể xác nhận người này là ai hoặc có phải nhân viên của Aurora Bay Hotel Đà Nẵng hay không. "
                    f"Bạn có thể liên hệ lễ tân: {section.get('front_desk')} hoặc {section.get('email')}."
                )
            elif section_type == "correction":
                lines.append(
                    "Mình đã ghi nhận phản hồi này là dữ liệu cần kiểm tra. "
                    f"Field nghi vấn: {section.get('possibly_wrong_field', 'unknown')}. "
                    "Mình sẽ không tự khẳng định lại nếu source chưa được cập nhật."
                )
            elif section_type == "room_search":
                rooms = section.get("rooms", [])
                if not rooms:
                    lines.append("Mình chưa tìm thấy hạng phòng nào khớp đầy đủ với điều kiện trong dữ liệu hiện có.")
                else:
                    lines.append("Các hạng phòng phù hợp nhất trong dữ liệu:")
                    for room in rooms[:5]:
                        lines.append(self._room_line_vi(room))
            elif section_type == "room_compare":
                rooms = section.get("rooms", [])
                if len(rooms) < 2:
                    lines.append("Mình cần ít nhất 2 hạng phòng rõ tên để so sánh chính xác.")
                else:
                    lines.append("So sánh nhanh:")
                    lines.append("| Phòng | Diện tích | Khách tối đa | Giường | View | Bồn tắm | Giá tham khảo |")
                    lines.append("|---|---:|---:|---|---|---|---:|")
                    for room in rooms:
                        bed = ", ".join(item.get("bed_type", "") for item in room.get("beds", []))
                        bathtub = "Có" if room.get("bathroom", {}).get("has_bathtub") else "Không"
                        lines.append(
                            f"| {room.get('room_name')} | {room.get('area_m2')}m2 | {room.get('max_guests')} | "
                            f"{bed} | {room.get('view')} | {bathtub} | {format_vnd(room.get('price_from_vnd'))} |"
                        )
            elif section_type == "amenity_policy":
                for item in section.get("amenities", []):
                    fee = self._fee_text_vi(item)
                    lines.append(f"- {item.get('amenity_name')}: {fee} Giờ: {item.get('hours') or 'chưa có dữ liệu'}.")
                for faq in section.get("faqs", []):
                    lines.append(f"- {faq.get('answer')}")
            elif section_type == "nearby_place":
                places = section.get("places", [])
                if not places:
                    lines.append("Mình chưa có địa điểm phù hợp trong danh sách curated.")
                else:
                    lines.append("Địa điểm gần khách sạn trong dữ liệu curated:")
                    for place in places[:6]:
                        distance = f"{place.get('distance_m')}m" if place.get("distance_m") else f"{place.get('distance_km')}km"
                        time = place.get("walk_time_min") or place.get("drive_time_min")
                        mode = "đi bộ" if place.get("walk_time_min") else "đi xe"
                        lines.append(f"- {place.get('place_name')} ({distance}, khoảng {time} phút {mode}): {place.get('short_description')}")
            elif section_type == "general":
                hotel = section.get("hotel", {})
                address = hotel.get("address", {})
                lines.append(
                    f"{hotel.get('hotel_name')} là khách sạn {hotel.get('star_rating')} sao ở {address.get('area')}, "
                    f"{address.get('city')}. Check-in {hotel.get('operation', {}).get('checkin_time')}, "
                    f"check-out {hotel.get('operation', {}).get('checkout_time')}."
                )

        if context.get("sources"):
            lines.append("Nguồn: " + ", ".join(context["sources"]))
        return "\n".join(lines).strip()

    def _render_answer_en(self, context: dict[str, Any]) -> str:
        lines: list[str] = []
        for section in context.get("sections", []):
            section_type = section.get("type")
            if section_type == "boundary":
                lines.append(
                    "I do not have live availability/pricing data and cannot book, cancel, or change reservations in this prototype. "
                    "I can only help with static hotel, room, amenity, image, and nearby-place information. Please use the official booking link or contact the front desk."
                )
            elif section_type == "unknown_person":
                lines.append(
                    f"I do not have any data about “{section.get('subject')}” in the provided hotel information, "
                    "so I cannot confirm who this person is or whether they are an employee of Aurora Bay Hotel Da Nang. "
                    f"Please contact the front desk to verify: {section.get('front_desk')} or {section.get('email')}."
                )
            elif section_type == "correction":
                lines.append("I logged this as information that needs review and will not confirm it unless the source data is updated.")
            elif section_type == "room_search":
                rooms = section.get("rooms", [])
                if not rooms:
                    lines.append("I could not find a room type that fully matches those criteria in the current data.")
                else:
                    lines.append("Best matching room types:")
                    for room in rooms[:5]:
                        lines.append(self._room_line_en(room))
            elif section_type == "room_compare":
                rooms = section.get("rooms", [])
                if len(rooms) < 2:
                    lines.append("I need at least two clear room names to compare.")
                else:
                    lines.append("| Room | Area | Max guests | Bed | View | Bathtub | Reference price |")
                    lines.append("|---|---:|---:|---|---|---|---:|")
                    for room in rooms:
                        bed = ", ".join(item.get("bed_type", "") for item in room.get("beds", []))
                        bathtub = "Yes" if room.get("bathroom", {}).get("has_bathtub") else "No"
                        lines.append(
                            f"| {room.get('room_name')} | {room.get('area_m2')}m2 | {room.get('max_guests')} | "
                            f"{bed} | {room.get('view')} | {bathtub} | {format_vnd(room.get('price_from_vnd'), 'en')} |"
                        )
            elif section_type == "amenity_policy":
                for item in section.get("amenities", []):
                    lines.append(f"- {item.get('amenity_name')}: {self._fee_text_en(item)} Hours: {item.get('hours') or 'not available'}.")
                for faq in section.get("faqs", []):
                    lines.append(f"- {faq.get('answer')}")
            elif section_type == "nearby_place":
                places = section.get("places", [])
                if not places:
                    lines.append("I do not have a matching curated nearby place in the current data.")
                else:
                    lines.append("Curated nearby places:")
                    for place in places[:6]:
                        distance = f"{place.get('distance_m')}m" if place.get("distance_m") else f"{place.get('distance_km')}km"
                        time = place.get("walk_time_min") or place.get("drive_time_min")
                        mode = "walk" if place.get("walk_time_min") else "drive"
                        lines.append(f"- {place.get('place_name')} ({distance}, about {time} min {mode}): {place.get('short_description')}")
            elif section_type == "general":
                hotel = section.get("hotel", {})
                address = hotel.get("address", {})
                lines.append(
                    f"{hotel.get('hotel_name')} is a {hotel.get('star_rating')}-star demo hotel in {address.get('area')}, "
                    f"{address.get('city')}. Check-in is {hotel.get('operation', {}).get('checkin_time')}; "
                    f"check-out is {hotel.get('operation', {}).get('checkout_time')}."
                )

        if context.get("sources"):
            lines.append("Sources: " + ", ".join(context["sources"]))
        return "\n".join(lines).strip()

    def _render_answer_fr(self, context: dict[str, Any]) -> str:
        lines: list[str] = []
        for section in context.get("sections", []):
            section_type = section.get("type")
            if section_type == "boundary":
                lines.append(
                    "Je n'ai pas accès aux disponibilités ou aux prix en temps réel, et je ne peux pas réserver, annuler ou modifier une réservation dans ce prototype. "
                    "Je peux seulement aider avec les informations statiques sur l'hôtel, les chambres, les équipements, les images et les lieux à proximité."
                )
            elif section_type == "unknown_person":
                lines.append(
                    f"Je n'ai aucune donnée sur « {section.get('subject')} » dans les informations fournies sur l'hôtel. "
                    "Je ne peux donc pas confirmer qui est cette personne ni si elle travaille pour Aurora Bay Hotel Da Nang. "
                    f"Veuillez contacter la réception : {section.get('front_desk')} ou {section.get('email')}."
                )
            else:
                return self._render_answer_en(context)
        if context.get("sources"):
            lines.append("Sources: " + ", ".join(context["sources"]))
        return "\n".join(lines).strip()

    def _detect_intents(self, normalized: str) -> list[str]:
        intents: list[str] = []
        if self._has_date_like(normalized) or contains_any(normalized, AVAILABILITY_KEYWORDS):
            if "con phong" in normalized or "available" in normalized or self._has_date_like(normalized):
                intents.append("out_of_scope_availability")
        if contains_any(normalized, BOOKING_KEYWORDS):
            intents.append("out_of_scope_booking")
        if contains_any(normalized, REALTIME_PRICE_KEYWORDS):
            intents.append("out_of_scope_realtime_price")
        if contains_any(normalized, CORRECTION_KEYWORDS):
            intents.append("correction")
        if contains_any(f" {normalized}", PERSON_LOOKUP_KEYWORDS):
            intents.append("unknown_person_or_staff")
        if contains_any(normalized, COMPARE_KEYWORDS):
            intents.append("room_compare")
        if contains_any(normalized, ROOM_KEYWORDS):
            intents.append("room_search")
        if contains_any(normalized, AMENITY_KEYWORDS) or contains_any(normalized, POLICY_KEYWORDS):
            intents.append("amenity_policy")
        if contains_any(normalized, NEARBY_KEYWORDS):
            intents.append("nearby_place")
        return list(dict.fromkeys(intents))

    def _dedupe_context(self, context: dict[str, Any]) -> dict[str, Any]:
        context["sources"] = sorted(set(context["sources"]))
        return context

    def _has_date_like(self, normalized: str) -> bool:
        return bool(re.search(r"\b\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?\b", normalized))

    def _hotel_context(self) -> dict[str, Any]:
        hotel = self.store.hotel
        return {
            "hotel_id": hotel.get("hotel_id"),
            "hotel_name": hotel.get("hotel_name"),
            "address": hotel.get("address"),
            "contact": hotel.get("contact"),
            "operation": hotel.get("operation"),
        }

    def _general_hotel_section(self) -> dict[str, Any]:
        return {"type": "general", "hotel": self.store.hotel, "images": self.store.hotel_info.get("hotel_images", [])}

    def _correction_section(self, message: str) -> dict[str, Any]:
        possible_field = "unknown"
        normalized = normalize_text(message)
        if "anh" in normalized or "image" in normalized:
            possible_field = "room_images"
        elif "bon tam" in normalized or "bathtub" in normalized:
            possible_field = "bathroom.has_bathtub"
        elif "phi" in normalized or "fee" in normalized:
            possible_field = "fee_note"
        return {
            "type": "correction",
            "user_question": message,
            "possibly_wrong_field": possible_field,
            "suggested_owner": "content_admin",
            "status": "needs_review",
        }

    def _unknown_person_section(self, message: str) -> dict[str, Any]:
        subject = message.split("?")[0].strip()
        subject = re.sub(r"\s+(là ai|la ai)\b.*$", "", subject, flags=re.IGNORECASE).strip()
        subject = re.sub(r"^who is\s+", "", subject, flags=re.IGNORECASE).strip()
        contact = self.store.hotel.get("contact", {})
        return {
            "type": "unknown_person",
            "subject": subject.strip(" ?"),
            "front_desk": contact.get("phone"),
            "email": contact.get("email"),
            "source_note": "No person/staff directory exists in the provided static hotel data.",
        }

    def _search_rooms(self, normalized: str) -> dict[str, Any]:
        criteria = self._extract_room_criteria(normalized)
        scored: list[tuple[int, dict[str, Any]]] = []
        for room in self.store.rooms:
            score = 0
            if criteria["guests"] and room.get("max_guests", 0) >= criteria["guests"]:
                score += 3
            elif criteria["guests"]:
                score -= 6

            if criteria["area_gte"] and room.get("area_m2", 0) >= criteria["area_gte"]:
                score += 3
            elif criteria["area_gte"]:
                score -= 4

            if criteria["price_lte"] and room.get("price_from_vnd", 0) <= criteria["price_lte"]:
                score += 3
            elif criteria["price_lte"]:
                score -= 5

            bathroom = room.get("bathroom", {})
            amenities = set(room.get("room_amenities", []))
            if criteria["bathtub"] is True:
                score += 4 if bathroom.get("has_bathtub") else -5
            if criteria["balcony"] is True:
                score += 3 if "amenity_room_balcony" in amenities else -3
            if criteria["kitchen"] is True:
                score += 4 if "amenity_room_kitchenette" in amenities else -3
            if criteria["family"] is True:
                score += 3 if room.get("max_guests", 0) >= 3 or "family" in room.get("room_category", "") else -2
            if criteria["sea_view"] is True:
                score += 3 if "bien" in normalize_text(room.get("view", "")) else -2

            if any(normalize_text(room.get(field, "")) in normalized for field in ["room_name", "room_code"]):
                score += 8

            if score > 0:
                scored.append((score, room))

        if not scored and not any(criteria.values()):
            scored = [(1, room) for room in self.store.rooms[:4]]

        scored.sort(key=lambda item: (item[0], item[1].get("area_m2", 0)), reverse=True)
        rooms = [self._room_card(room, criteria) for _, room in scored[:6]]
        return {
            "type": "room_search",
            "criteria": criteria,
            "rooms": rooms,
            "confidence": "high" if rooms else "low",
        }

    def _compare_rooms(self, normalized: str) -> dict[str, Any]:
        mentioned = self._mentioned_rooms(normalized)
        if len(mentioned) < 2 and "deluxe" in normalized and "premium" in normalized:
            mentioned = [
                self.store.room_by_id["room_deluxe_city"],
                self.store.room_by_id["room_premium_ocean"],
            ]
        if len(mentioned) < 2:
            mentioned = self.store.rooms[:3]
        return {
            "type": "room_compare",
            "rooms": [self._room_card(room, {}) for room in mentioned[:4]],
            "compare_fields": ["area_m2", "max_guests", "beds", "view", "bathroom.has_bathtub", "price_from_vnd"],
        }

    def _amenities_and_policies(self, normalized: str) -> dict[str, Any]:
        tokens = self._query_tokens(normalized)
        amenities = []
        for item in self.store.hotel_amenities:
            blob = normalize_text(" ".join(str(item.get(key, "")) for key in ["amenity_name", "category", "fee_note", "applies_to"]))
            if any(token in blob for token in tokens) or self._amenity_keyword_match(normalized, item):
                amenities.append(item)

        faqs = []
        for faq in self.store.faqs:
            blob = normalize_text(f"{faq.get('question', '')} {faq.get('category', '')}")
            if any(keyword in blob for keyword in tokens) or self._faq_keyword_match(normalized, faq):
                faqs.append(faq)

        has_unknown_fee = any(item.get("is_free") is None for item in amenities) or any(faq.get("confidence") == "low" for faq in faqs)
        return {
            "type": "amenity_policy",
            "amenities": amenities[:8],
            "faqs": faqs[:6],
            "has_unknown_fee": has_unknown_fee,
        }

    def _nearby_places(self, normalized: str) -> dict[str, Any]:
        tokens = self._query_tokens(normalized)
        places = []
        walking_only = "di bo" in normalized or "walk" in normalized or "10 phut" in normalized
        for place in self.store.nearby_places:
            blob = normalize_text(f"{place.get('place_name', '')} {place.get('category', '')} {place.get('short_description', '')} {' '.join(place.get('suitable_for', []))}")
            if any(token in blob for token in tokens) or self._nearby_keyword_match(normalized, blob):
                if walking_only and (place.get("walk_time_min") is None or place.get("walk_time_min", 999) > 10):
                    continue
                places.append(place)
        places.sort(key=lambda item: item.get("walk_time_min") or item.get("drive_time_min") or 999)
        return {"type": "nearby_place", "places": places[:8], "walking_only": walking_only}

    def _extract_room_criteria(self, normalized: str) -> dict[str, Any]:
        guests = None
        guest_match = re.search(r"(\d+)\s*(nguoi|ng|khach|guest|people|person)", normalized)
        if guest_match:
            guests = int(guest_match.group(1))
        elif "gdinh 4" in normalized or "gia dinh 4" in normalized:
            guests = 4

        area_gte = None
        area_match = re.search(r"(\d{2,3})\s*m2", normalized)
        if area_match:
            area_gte = int(area_match.group(1))

        price_lte = None
        price_match = re.search(r"(duoi|under|below)\s*(\d+(?:[.,]\d+)?)\s*(trieu|million|m)?", normalized)
        if price_match:
            value = float(price_match.group(2).replace(",", "."))
            price_lte = int(value * 1_000_000) if price_match.group(3) else int(value)

        return {
            "guests": guests,
            "area_gte": area_gte,
            "price_lte": price_lte,
            "bathtub": True if contains_any(normalized, ["bon tam", "bathtub"]) else None,
            "balcony": True if contains_any(normalized, ["ban cong", "balcony"]) else None,
            "kitchen": True if contains_any(normalized, ["bep", "kitchen", "kitchenette"]) else None,
            "family": True if contains_any(normalized, ["gia dinh", "family", "gdinh"]) else None,
            "sea_view": True if contains_any(normalized, ["view bien", "ocean", "sea view"]) else None,
        }

    def _mentioned_rooms(self, normalized: str) -> list[dict[str, Any]]:
        rooms = []
        for room in self.store.rooms:
            names = [room.get("room_name", ""), room.get("room_code", ""), room.get("room_category", "")]
            if any(normalize_text(name) and normalize_text(name) in normalized for name in names):
                rooms.append(room)
        unique = {room["room_id"]: room for room in rooms}
        return list(unique.values())

    def _room_card(self, room: dict[str, Any], criteria: dict[str, Any]) -> dict[str, Any]:
        return {
            "type": "room",
            "room_id": room.get("room_id"),
            "room_name": room.get("room_name"),
            "summary": room.get("summary"),
            "price_from_vnd": room.get("price_from_vnd"),
            "price_note": room.get("price_note"),
            "area_m2": room.get("area_m2"),
            "max_guests": room.get("max_guests"),
            "beds": room.get("beds", []),
            "view": room.get("view"),
            "bathroom": room.get("bathroom", {}),
            "room_amenities": [self.store.room_amenities.get(item, {"amenity_id": item}) for item in room.get("room_amenities", [])],
            "images": room.get("images", []),
            "highlight_tags": room.get("highlight_tags", []),
            "source_note": room.get("source_note"),
            "matched_criteria": criteria,
        }

    def _room_line_vi(self, room: dict[str, Any]) -> str:
        beds = ", ".join(item.get("bed_type", "") for item in room.get("beds", []))
        bathtub = "có bồn tắm" if room.get("bathroom", {}).get("has_bathtub") else "không có bồn tắm"
        image = ""
        if room.get("images"):
            image = f" Ảnh: {room['images'][0].get('url')}"
        return (
            f"- {room.get('room_name')}: {room.get('area_m2')}m2, tối đa {room.get('max_guests')} khách, "
            f"{beds}, view {room.get('view')}, {bathtub}, giá tham khảo từ {format_vnd(room.get('price_from_vnd'))}. "
            f"{room.get('price_note')}{image}"
        )

    def _room_line_en(self, room: dict[str, Any]) -> str:
        beds = ", ".join(item.get("bed_type", "") for item in room.get("beds", []))
        bathtub = "has a bathtub" if room.get("bathroom", {}).get("has_bathtub") else "no bathtub"
        image = ""
        if room.get("images"):
            image = f" Image: {room['images'][0].get('url')}"
        return (
            f"- {room.get('room_name')}: {room.get('area_m2')}m2, max {room.get('max_guests')} guests, "
            f"{beds}, {room.get('view')} view, {bathtub}, reference price from {format_vnd(room.get('price_from_vnd'), 'en')}. "
            f"{room.get('price_note')}{image}"
        )

    def _fee_text_vi(self, item: dict[str, Any]) -> str:
        if item.get("is_free") is True:
            return item.get("fee_note") or "Miễn phí."
        if item.get("is_free") is False:
            return item.get("fee_note") or "Có tính phí."
        return item.get("fee_note") or "Chưa có dữ liệu phí."

    def _fee_text_en(self, item: dict[str, Any]) -> str:
        if item.get("is_free") is True:
            return item.get("fee_note") or "Free."
        if item.get("is_free") is False:
            return item.get("fee_note") or "Paid."
        return item.get("fee_note") or "Fee data is not confirmed."

    def _amenity_keyword_match(self, normalized: str, item: dict[str, Any]) -> bool:
        name = normalize_text(item.get("amenity_name", ""))
        aliases = {
            "buffet sang": ["breakfast", "bua sang"],
            "ho boi ngoai troi": ["pool", "ho boi"],
            "phong gym": ["gym"],
            "bai do xe": ["parking", "bai xe"],
            "dua don san bay": ["airport transfer", "dua don"],
        }
        return any(alias in normalized for alias in aliases.get(name, []))

    def _faq_keyword_match(self, normalized: str, faq: dict[str, Any]) -> bool:
        category = normalize_text(faq.get("category", ""))
        if "pet" in normalized or "thu cung" in normalized:
            return "pet" in normalize_text(faq.get("question", ""))
        if "tre em" in normalized or "children" in normalized:
            return "children" in normalize_text(faq.get("question", "")) or "tre em" in normalize_text(faq.get("answer", ""))
        if "giuong phu" in normalized or "extra bed" in normalized:
            return "extra" in normalize_text(faq.get("question", "")) or "giuong phu" in normalize_text(faq.get("answer", ""))
        if "checkin" in normalized or "checkout" in normalized:
            return "checkin" in category or "policy" in category
        return False

    def _nearby_keyword_match(self, normalized: str, place_blob: str) -> bool:
        checks = {
            "quan an": ["restaurant", "hai san", "local_food"],
            "restaurant": ["restaurant"],
            "cafe": ["cafe"],
            "atm": ["atm"],
            "nha thuoc": ["pharmacy", "nha thuoc"],
            "pharmacy": ["pharmacy"],
            "bien": ["beach", "bien"],
            "beach": ["beach"],
            "san bay": ["airport", "san bay"],
            "airport": ["airport"],
            "di choi": ["attraction", "night"],
            "attraction": ["attraction"],
        }
        if re.search(r"\ban\b", normalized) and any(
            value in place_blob for value in ["restaurant", "hai san", "local_food", "shopping_food", "cho"]
        ):
            return True
        return any(key in normalized and any(value in place_blob for value in values) for key, values in checks.items())

    def _query_tokens(self, normalized: str) -> list[str]:
        return [
            token
            for token in re.findall(r"[a-z0-9_]+", normalized)
            if len(token) >= 3 and token not in STOPWORDS
        ]
