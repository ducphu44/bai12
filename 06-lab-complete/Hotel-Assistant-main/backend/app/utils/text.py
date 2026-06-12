"""Small text helpers for Vietnamese-friendly retrieval."""

from __future__ import annotations

import re
import unicodedata
from typing import Any


VI_HINTS = {
    "phong",
    "phòng",
    "khach",
    "khách",
    "san",
    "sạn",
    "gia",
    "giá",
    "gan",
    "gần",
    "mien",
    "miễn",
    "phi",
    "phí",
    "dat",
    "đặt",
    "huy",
    "hủy",
    "doi",
    "đổi",
    "bon",
    "bồn",
    "tam",
    "tắm",
    "nguoi",
    "người",
}

FR_HINTS = {
    "est",
    "ce",
    "employe",
    "employé",
    "hotel",
    "hôtel",
    "qui",
    "chambre",
    "personnel",
    "reservation",
    "réservation",
}


def strip_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value)
    return "".join(char for char in normalized if unicodedata.category(char) != "Mn").replace("đ", "d").replace("Đ", "D")


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", strip_accents(value).lower()).strip()


def detect_language(message: str) -> str:
    lowered = message.lower()
    normalized = normalize_text(message)
    if any(char in lowered for char in "ăâđêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ"):
        return "vi"
    tokens = set(re.findall(r"[a-zA-ZÀ-ỹ]+", normalized))
    if tokens & {normalize_text(item) for item in VI_HINTS}:
        return "vi"
    if any(char in lowered for char in "çœæ") or any(word in lowered for word in [" hôtel", " employé", " réservation"]):
        return "fr"
    if tokens & {normalize_text(item) for item in FR_HINTS}:
        return "fr"
    return "en"


def language_label(code: str) -> str:
    return {"vi": "Vietnamese", "en": "English", "fr": "French"}.get(code, code)


def detect_language_preference_command(message: str) -> str | None:
    normalized = normalize_text(message)
    if any(phrase in normalized for phrase in ["tra loi tieng anh", "answer in english", "respond in english", "english from now"]):
        return "en"
    if any(phrase in normalized for phrase in ["tra loi tieng viet", "answer in vietnamese", "respond in vietnamese", "vietnamese from now"]):
        return "vi"
    if any(phrase in normalized for phrase in ["reponds en francais", "réponds en français", "answer in french", "respond in french"]):
        return "fr"
    return None


def format_vnd(amount: int | float | None, lang: str = "vi") -> str:
    if amount is None:
        return "chưa có dữ liệu" if lang == "vi" else "not available"
    formatted = f"{int(amount):,}".replace(",", ".")
    return f"{formatted}đ"


def compact_source(source: Any) -> str:
    if isinstance(source, dict):
        return str(source.get("source_note") or source.get("source_id") or source.get("source_name") or source)
    return str(source)


def contains_any(text: str, keywords: list[str]) -> bool:
    normalized = normalize_text(text)
    return any(normalize_text(keyword) in normalized for keyword in keywords)
