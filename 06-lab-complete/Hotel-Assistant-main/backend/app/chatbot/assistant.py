"""Grounded hotel assistant orchestration."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from app.llm.prompts import SYSTEM_PROMPT, USER_CONTEXT_TEMPLATE
from app.llm.providers import LLMClient
from app.services.retrieval import HotelRetriever
from app.utils.text import detect_language, language_label


@dataclass(slots=True)
class AgentResult:
    answer: str
    language: str
    intents: list[str]
    confidence: str
    used_llm: bool
    sources: list[str]
    cards: list[dict[str, Any]]
    retrieval: dict[str, Any]


class HotelAssistantAgent:
    """Answer hotel Q&A with retrieval-first safety.

    The retriever performs intent detection, filtering, boundary checks, and a
    deterministic fallback answer. If an LLM client is configured, the client
    receives only that grounded retrieval context.
    """

    def __init__(self, retriever: HotelRetriever, llm_client: LLMClient | None = None) -> None:
        self.retriever = retriever
        self.llm_client = llm_client

    def answer(
        self,
        message: str,
        session_id: str | None = None,
        response_language: str | None = None,
    ) -> AgentResult:
        lang = response_language or detect_language(message)
        retrieval = self.retriever.retrieve(message=message, language=lang, session_id=session_id)
        deterministic_answer = self.retriever.render_answer(retrieval, language=lang)
        used_llm = False
        answer = deterministic_answer

        if self.llm_client and retrieval.get("llm_allowed", True):
            prompt = USER_CONTEXT_TEMPLATE.format(
                user_message=message,
                language=language_label(lang),
                context_json=json.dumps(retrieval, ensure_ascii=False, indent=2),
            )
            try:
                generated = self.llm_client.generate(SYSTEM_PROMPT, prompt)
                if generated:
                    answer = generated
                    used_llm = True
            except Exception as exc:  # Keep the product usable if provider fails.
                retrieval.setdefault("warnings", []).append(f"LLM unavailable: {exc}")

        return AgentResult(
            answer=answer,
            language=lang,
            intents=retrieval.get("intents", []),
            confidence=retrieval.get("confidence", "medium"),
            used_llm=used_llm,
            sources=retrieval.get("sources", []),
            cards=retrieval.get("cards", []),
            retrieval=retrieval,
        )
