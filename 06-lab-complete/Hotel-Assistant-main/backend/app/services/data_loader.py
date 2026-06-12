"""Load and index the structured hotel JSON data."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any


class DataLoadError(RuntimeError):
    """Raised when local JSON data is missing or malformed."""


def _load_json(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError as exc:
        raise DataLoadError(f"Missing data file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise DataLoadError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise DataLoadError(f"Expected object at top level in {path}")
    return data


@dataclass
class HotelDataStore:
    data_dir: Path

    @cached_property
    def hotel_info(self) -> dict[str, Any]:
        return _load_json(self.data_dir / "hotel-info.json")

    @cached_property
    def rooms_data(self) -> dict[str, Any]:
        return _load_json(self.data_dir / "rooms.json")

    @cached_property
    def knowledge_base(self) -> dict[str, Any]:
        return _load_json(self.data_dir / "knowledge-base.json")

    @cached_property
    def hotel(self) -> dict[str, Any]:
        return self.hotel_info["hotel"]

    @cached_property
    def rooms(self) -> list[dict[str, Any]]:
        return list(self.rooms_data.get("room_types", []))

    @cached_property
    def room_by_id(self) -> dict[str, dict[str, Any]]:
        return {room["room_id"]: room for room in self.rooms}

    @cached_property
    def room_amenities(self) -> dict[str, dict[str, Any]]:
        return {
            item["amenity_id"]: item
            for item in self.knowledge_base.get("room_amenity_catalog", [])
        }

    @cached_property
    def hotel_amenities(self) -> list[dict[str, Any]]:
        return list(self.knowledge_base.get("hotel_amenities", []))

    @cached_property
    def nearby_places(self) -> list[dict[str, Any]]:
        return list(self.knowledge_base.get("nearby_places", []))

    @cached_property
    def faqs(self) -> list[dict[str, Any]]:
        return list(self.knowledge_base.get("policy_or_faq", []))

    @cached_property
    def fallback_vi(self) -> str:
        return self.hotel_info["answer_boundaries"]["standard_fallback_vi"]

    def summary(self) -> dict[str, Any]:
        return {
            "hotel_id": self.hotel.get("hotel_id"),
            "hotel_name": self.hotel.get("hotel_name"),
            "last_updated": max(
                self.hotel_info.get("last_updated", ""),
                self.rooms_data.get("last_updated", ""),
                self.knowledge_base.get("last_updated", ""),
            ),
            "room_count": len(self.rooms),
            "hotel_amenity_count": len(self.hotel_amenities),
            "room_amenity_count": len(self.room_amenities),
            "nearby_place_count": len(self.nearby_places),
            "faq_count": len(self.faqs),
        }
