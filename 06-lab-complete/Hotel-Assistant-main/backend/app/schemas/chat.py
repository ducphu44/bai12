"""Pydantic request/response schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=3000)
    session_id: str | None = Field(default=None, max_length=100)
    provider: Literal["default", "none", "openai", "google"] = "default"
    model: str | None = Field(default=None, max_length=100)
    response_language: Literal["auto", "vi", "en", "fr"] = "auto"
    include_debug: bool = False

    @field_validator("message")
    @classmethod
    def clean_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message cannot be empty")
        return cleaned


class ChatResponse(BaseModel):
    answer: str
    language: str
    intents: list[str]
    confidence: str
    used_llm: bool
    sources: list[str] = []
    cards: list[dict[str, Any]] = []
    debug: dict[str, Any] | None = None


class ModelListResponse(BaseModel):
    selected: dict[str, str]
    configured: dict[str, list[dict[str, str]]]
    live: dict[str, Any] | None = None
    notes: list[str]


class HealthResponse(BaseModel):
    status: str
    app_name: str
    data: dict[str, Any]
